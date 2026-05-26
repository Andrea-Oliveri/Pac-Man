import multiprocessing
import signal
import itertools
from dataclasses import dataclass
from functools import partial

import cv2
import numpy as np

from .constants import Position, MatchResults, Region, VIEWPORT_SCALE_SEARCH_FRAMES_TO_SEARCH, VIEWPORT_SCALE_SEARCH_FRAMES_STEP, PARALLEL_MAX_WORKERS, SCALE_PIXELS_TRIAL_RANGE, LEVEL_START_DETECTION_THR, LEVEL_END_DETECTION_THR, TEMPLATE_LEVEL_START_PATH, TEMPLATE_LEVEL_END_PATH
from . import utils


@dataclass(frozen = True, kw_only = True)
class _ViewportScalesResults:
    viewport: Region
    maze_region: Region
    scale_factors: dict[str: int | float]


def find_viewport_and_scales(frame_generator_constructor, frames_to_search = VIEWPORT_SCALE_SEARCH_FRAMES_TO_SEARCH, frames_step = VIEWPORT_SCALE_SEARCH_FRAMES_STEP, progress_bar = False):
    frame_generator_constructor = partial(
        frame_generator_constructor,
        frames_step = frames_step,
        frames_number = frames_to_search,
        progress_bar = progress_bar
    )

    viewport = _find_viewport(
        frame_generator_constructor()
    )

    scale_height, scale_width, maze_region = _find_scale_and_maze_region(
        frame_generator_constructor(
            viewport = viewport
        )
    )

    return _ViewportScalesResults(
        viewport = viewport,
        maze_region = maze_region,
        scale_factors = {"scale_height": scale_height, "scale_width": scale_width}
    )


def find_start_end_levels(frames_generator, scale_factors, template_level_start_path = TEMPLATE_LEVEL_START_PATH, template_level_end_path = TEMPLATE_LEVEL_END_PATH, level_start_detection_thr = LEVEL_START_DETECTION_THR, level_end_detection_thr = LEVEL_END_DETECTION_THR):
    # Load templates for level start and level end. Must not have any alpha channel because if it does template match considers transparency in match.
    template_level_start = utils.load_image(template_level_start_path, transparency = False, resize_kwargs = scale_factors)
    template_level_end   = utils.load_image(template_level_end_path  , transparency = False, resize_kwargs = scale_factors)

    # Confirm frames_generator has an active viewport and scaling since otherwise the below algorithm will be wrong.
    if frames_generator.viewport is None:
        raise RuntimeError(f"Provided frames_generator does not have an active viewport.")

    # Search level start and end in each frame of the video.
    results = _match_template_whole_video(frames_generator, [template_level_start, template_level_end])

    # Find detection edges to identify when level starts and ends.
    level_frame_ranges = []
    current_start = None

    for idx, (res_level_start, res_level_end) in enumerate(results):
        start_detected = res_level_start.score <= level_start_detection_thr
        end_detected   = res_level_end  .score <= level_end_detection_thr

        if current_start is None and start_detected:
            current_start = idx
        elif current_start is not None and (end_detected or idx == len(results) - 1):
            level_frame_ranges.append({"start": current_start, "end": idx})
            current_start = None

    return level_frame_ranges


def _find_viewport(frames_generator, black_value_thr = 5):
    # Estimate the drawable screen portion from the frames.
    viewport_start = Position(row = +float("inf"), col = +float("inf"))
    viewport_stop  = Position(row = -float("inf"), col = -float("inf"))

    for frame in frames_generator:
        # Get the non-black pixels and use them to calculate drawable height and width.
        mask = ~cv2.inRange(frame, (0, 0, 0), (black_value_thr, black_value_thr, black_value_thr))
        rows, cols = mask.nonzero()
        if rows.size == 0:
            continue

        viewport_start = Position(row = min(viewport_start.row, min(rows)),
                                  col = min(viewport_start.col, min(cols)))
        viewport_stop  = Position(row = max(viewport_stop.row , max(rows) + 1),
                                  col = max(viewport_stop.col , max(cols) + 1))

    return Region(start = viewport_start, stop = viewport_stop)


def _find_scale_and_maze_region(frames_generator, scale_pixels_trial_range = SCALE_PIXELS_TRIAL_RANGE):
    # Load template_level_start. Must not have any alpha channel because if it does template match considers transparency in match.
    template_level_start = utils.load_image(TEMPLATE_LEVEL_START_PATH, transparency = False)
    template_height, template_width, _ = template_level_start.shape

    # Confirm frames_generator has an active viewport, since otherwise we can't easily know the approximate size of the template in the frames.
    viewport = frames_generator.viewport
    if viewport is None:
        raise RuntimeError(f"Provided frames_generator does not have an active viewport.")

    # In theory, the image in template_level_start should span the whole width of the drawable screen.
    theoretical_template_width  = viewport.width
    theoretical_template_height = int((theoretical_template_width / template_width) * template_height)

    # Due to video compression artefacts, our estimate may not be precise enough. Hence we instead try a few values around it.
    scaled_templates = []
    for width in range(max(theoretical_template_width - scale_pixels_trial_range, 1),
                       min(theoretical_template_width + scale_pixels_trial_range, viewport.width + 1)):
        for height in range(max(theoretical_template_height - scale_pixels_trial_range, 1),
                            min(theoretical_template_height + scale_pixels_trial_range, viewport.height + 1)):
            scaled_templates.append(utils.resize_image(template_level_start, width = width, height = height))
    results = _match_template_whole_video(frames_generator, scaled_templates)
    del theoretical_template_width, theoretical_template_height, width, height

    # Find the best results and calculate the scaling along each axis to achieve it.
    results = [{"score": res.score, "scale_idx": scale_idx, "position": res.pos} for frame_results in results for scale_idx, res in enumerate(frame_results)]
    best_result = min(results, key = lambda e: e["score"])
    best_scaled_height, best_scaled_width, _ = scaled_templates[best_result["scale_idx"]].shape
    scale_height = best_scaled_height / template_height
    scale_width  = best_scaled_width  / template_width

    # As a bonus, we also get the position of the maze inside our viewport. Convert it into frame position and store it for later.
    maze_region = Region(start  = best_result["position"] + viewport.start,
                         height = best_scaled_height,
                         width  = best_scaled_width)

    # Sanity check.
    if best_result["score"] > LEVEL_START_DETECTION_THR:
        raise RuntimeError(f"Could not find scale of frames_generator using template provided. Best score was {best_result["score"]} which is worse than required {LEVEL_START_DETECTION_THR}.")

    return scale_height, scale_width, maze_region


def _match_template_whole_video(frames_generator, sprites, batch_max_bytes = 1024**3):
    def _get_batch_size(frame, sprites, masks, batch_max_bytes):
        arrays_iter = [frame, *sprites, *masks]
        bytes_per_iter = sum(e.nbytes for e in arrays_iter if e is not None)
        return max(batch_max_bytes // bytes_per_iter, 1)

    def _check_all_args(frame, sprites, masks):
        _check_image_shape(frame, n_channels = 3)

        if not isinstance(sprites, (list, tuple)) or not isinstance(masks, (list, tuple)):
            raise RuntimeError(f"Arguments sprites and masks should both be either list or tuple. Got {type(sprites)} and {type(masks)} respectively.")
        if len(sprites) != len(masks):
            raise RuntimeError(f"The number of sprites and masks do not match. Got {len(sprites)} and {len(masks)} respectively.")

        frame_height, frame_width, _ = frame.shape
        for sprite, mask in zip(sprites, masks):
            _check_image_shape(sprite, n_channels = 3)
            sprite_height, sprite_width, _ = sprite.shape
            if frame_height < sprite_height or frame_width < sprite_width:
                raise RuntimeError(
                    "Expected sprites to be smaller or equal to frame in all dimentions. "
                    f"Got frame (height={frame_height}, width={frame_width}) "
                    f"and sprite (height={sprite_height}, width={sprite_width})."
                )

            if mask is not None:
                _check_image_shape(mask, n_channels = 1)
                mask_height, mask_width = mask.shape
                if mask_height != sprite_height or mask_width != sprite_width:
                    raise RuntimeError(
                        "Expected mask and sprite to have same heigth and width. "
                        f"Got sprite (height={sprite_height}, width={sprite_width}) "
                        f"and mask (height={mask_height}, width={mask_width})."
                    )

    if not isinstance(sprites, (tuple, list)):
        raise RuntimeError(f"Expected sprites argument to be a list or tuple of images. Got {type(sprites)}")

    sprites = [s    for s in sprites]
    masks   = [None for _ in sprites]
    for idx, s in enumerate(sprites):
        _check_image_shape(s, n_channels = (3, 4))
        if s.shape[-1] == 4:
            sprites[idx] = s[:, :, :-1]
            masks  [idx] = s[:, :, -1]
    del idx, s

    iterator = zip(frames_generator, itertools.repeat(sprites), itertools.repeat(masks))
    first_iter_args = next(iterator)
    batch_size = _get_batch_size(*first_iter_args, batch_max_bytes)
    iterator = itertools.chain([first_iter_args], iterator)

    _check_all_args(*first_iter_args)

    del first_iter_args

    results = []
    with multiprocessing.Pool(PARALLEL_MAX_WORKERS, _init_worker) as pool:
        for batch in itertools.batched(iterator, batch_size):
            results.extend(pool.map(_analyse_frame, batch))

    return results


def _init_worker():
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _check_image_shape(image, n_channels):
    if not isinstance(n_channels, (tuple, list)):
        n_channels = [n_channels]

    success = False
    for n in n_channels:
        if (image.ndim == 2 and n == 1) or (image.ndim == 3 and n == image.shape[-1]):
            success = True
            break

    if not success:
        raise RuntimeError(f"Expected image with number of channels in {n_channels}. Instead got shape: {image.shape}")


def _analyse_frame(args):
    frame, sprites, masks = args

    results = []
    for sprite, mask in zip(sprites, masks):
        values = cv2.matchTemplate(frame, sprite, method = cv2.TM_SQDIFF, mask = mask)

        if np.isnan(values).any():
            raise RuntimeError("Some values resulting from cv2.matchTemplate are null...")

        min_val, _, (col, row), _ = cv2.minMaxLoc(values)

        denominator = np.sum(mask != 0, axis = None) if mask is not None else sprite.shape[0] * sprite.shape[1]
        min_val = np.sqrt(min_val / denominator)

        results.append(MatchResults(Position(row, col), min_val))

    return results
