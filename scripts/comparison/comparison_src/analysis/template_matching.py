import itertools
import multiprocessing
import signal
from dataclasses import dataclass

import cv2
import numpy as np

from ..constants import PARALLEL_MAX_WORKERS, Position


@dataclass(slots=True, frozen=True)
class MatchResults:
    pos: Position
    score: float


def match_template_whole_video(frames_generator, sprites, batch_max_gigabytes=2):
    def _get_batch_size(frame, sprites, masks, batch_max_gigabytes):
        arrays_iter = [frame, *sprites, *masks]
        bytes_per_iter = sum(e.nbytes for e in arrays_iter if e is not None)
        batch_max_bytes = batch_max_gigabytes * 1024**3
        return max(batch_max_bytes // bytes_per_iter, 1)

    def _check_all_args(frame, sprites, masks):
        _check_image_shape(frame, n_channels=3)

        if not isinstance(sprites, (list, tuple)) or not isinstance(
            masks, (list, tuple)
        ):
            raise RuntimeError(
                "Arguments sprites and masks should both be either list or tuple. "
                f"Got {type(sprites)} and {type(masks)} respectively."
            )
        if len(sprites) != len(masks):
            raise RuntimeError(
                "The number of sprites and masks do not match. "
                f"Got {len(sprites)} and {len(masks)} respectively."
            )

        frame_height, frame_width, _ = frame.shape
        for sprite, mask in zip(sprites, masks, strict=True):
            _check_image_shape(sprite, n_channels=3)
            sprite_height, sprite_width, _ = sprite.shape
            if frame_height < sprite_height or frame_width < sprite_width:
                raise RuntimeError(
                    "Expected sprites to be smaller or equal to frame in all "
                    "dimentions. "
                    f"Got frame (height={frame_height}, width={frame_width}) "
                    f"and sprite (height={sprite_height}, width={sprite_width})."
                )

            if mask is not None:
                _check_image_shape(mask, n_channels=1)
                mask_height, mask_width = mask.shape
                if mask_height != sprite_height or mask_width != sprite_width:
                    raise RuntimeError(
                        "Expected mask and sprite to have same heigth and width. "
                        f"Got sprite (height={sprite_height}, width={sprite_width}) "
                        f"and mask (height={mask_height}, width={mask_width})."
                    )

    if not isinstance(sprites, (tuple, list)):
        raise RuntimeError(
            "Expected sprites argument to be a list or tuple of images. "
            f"Got {type(sprites)}"
        )

    sprites = [s for s in sprites]
    masks = [None for _ in sprites]
    for idx, s in enumerate(sprites):
        _check_image_shape(s, n_channels=(3, 4))
        if s.shape[-1] == 4:
            sprites[idx] = s[:, :, :-1]
            masks[idx] = s[:, :, -1]
    del idx, s

    iterator = zip(frames_generator, itertools.repeat(sprites), itertools.repeat(masks))
    first_iter_args = next(iterator)
    batch_size = _get_batch_size(*first_iter_args, batch_max_gigabytes)
    iterator = itertools.chain([first_iter_args], iterator)

    _check_all_args(*first_iter_args)

    del first_iter_args

    results = []
    with multiprocessing.Pool(PARALLEL_MAX_WORKERS, _init_worker) as pool:
        for batch in itertools.batched(iterator, batch_size, strict=False):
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
        raise RuntimeError(
            f"Expected image with number of channels in {n_channels}. "
            f"Instead got shape: {image.shape}"
        )


def _analyse_frame(args):
    frame, sprites, masks = args

    results = []
    for sprite, mask in zip(sprites, masks, strict=True):
        values = cv2.matchTemplate(frame, sprite, method=cv2.TM_SQDIFF, mask=mask)

        if np.isnan(values).any():
            raise RuntimeError(
                "Some values resulting from cv2.matchTemplate are null..."
            )

        min_val, _, (col, row), _ = cv2.minMaxLoc(values)

        denominator = (
            np.sum(mask != 0, axis=None)
            if mask is not None
            else sprite.shape[0] * sprite.shape[1]
        )
        min_val = np.sqrt(min_val / denominator)

        results.append(MatchResults(Position(row, col), min_val))

    return results
