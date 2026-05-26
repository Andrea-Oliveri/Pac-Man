from dataclasses import dataclass
from functools import partial

import cv2

from .template_matching import match_template_whole_video
from .. import utils
from ..constants import (
    Position,
    Region,
    VIEWPORT_SCALE_SEARCH_FRAMES_TO_SEARCH,
    VIEWPORT_SCALE_SEARCH_FRAMES_STEP,
    TEMPLATE_LEVEL_START_PATH,
    SCALE_PIXELS_TRIAL_RANGE,
    LEVEL_START_DETECTION_THR
)


@dataclass(frozen = True, kw_only = True)
class ViewportScalesResults:
    viewport: Region
    maze_region: Region
    scale_factors: dict[str: int | float]


def find_viewport_and_scales(
        frame_generator_constructor,
        frames_to_search = VIEWPORT_SCALE_SEARCH_FRAMES_TO_SEARCH,
        frames_step = VIEWPORT_SCALE_SEARCH_FRAMES_STEP,
        progress_bar = False
    ):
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

    return ViewportScalesResults(
        viewport = viewport,
        maze_region = maze_region,
        scale_factors = {"scale_height": scale_height, "scale_width": scale_width}
    )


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


def _find_scale_and_maze_region(
        frames_generator,
        scale_pixels_trial_range = SCALE_PIXELS_TRIAL_RANGE
    ):
    # Load template_level_start. Must not have any alpha channel because if it does
    # template match considers transparency in match.
    template_level_start = utils.load_image(TEMPLATE_LEVEL_START_PATH, transparency = False)
    template_height, template_width, _ = template_level_start.shape

    # Confirm frames_generator has an active viewport, since otherwise we can't easily
    # know the approximate size of the template in the frames.
    viewport = frames_generator.viewport
    if viewport is None:
        raise RuntimeError(f"Provided frames_generator does not have an active viewport.")

    # In theory, the image in template_level_start should span the whole width of the
    # drawable screen.
    theoretical_template_width  = viewport.width
    theoretical_template_height = int((theoretical_template_width / template_width) * template_height)

    # Due to video compression artefacts, our estimate may not be precise enough.
    # Hence we instead try a few values around it.
    scaled_templates = []
    for width in range(max(theoretical_template_width - scale_pixels_trial_range, 1),
                       min(theoretical_template_width + scale_pixels_trial_range, viewport.width + 1)):
        for height in range(max(theoretical_template_height - scale_pixels_trial_range, 1),
                            min(theoretical_template_height + scale_pixels_trial_range, viewport.height + 1)):
            scaled_templates.append(utils.resize_image(template_level_start, width = width, height = height))
    results = match_template_whole_video(frames_generator, scaled_templates)
    del theoretical_template_width, theoretical_template_height, width, height

    # Find the best results and calculate the scaling along each axis to achieve it.
    results = [
        {"score": res.score, "scale_idx": scale_idx, "position": res.pos}
        for frame_results in results
        for scale_idx, res in enumerate(frame_results)
    ]
    best_result = min(results, key = lambda e: e["score"])
    best_scaled_height, best_scaled_width, _ = scaled_templates[best_result["scale_idx"]].shape
    scale_height = best_scaled_height / template_height
    scale_width  = best_scaled_width  / template_width

    # As a bonus, we also get the position of the maze inside our viewport.
    # Convert it into frame position and store it for later.
    maze_region = Region(start  = best_result["position"] + viewport.start,
                         height = best_scaled_height,
                         width  = best_scaled_width)

    # Sanity check.
    if best_result["score"] > LEVEL_START_DETECTION_THR:
        raise RuntimeError(
            "Could not find scale of frames_generator using template provided. "
            f"Best score was {best_result["score"]} which is worse than "
            f"required {LEVEL_START_DETECTION_THR}."
        )

    return scale_height, scale_width, maze_region
