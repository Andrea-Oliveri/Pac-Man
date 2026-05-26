from .template_matching import match_template_whole_video

from .. import utils
from ..constants import (
    LEVEL_START_DETECTION_THR,
    LEVEL_END_DETECTION_THR,
    TEMPLATE_LEVEL_START_PATH,
    TEMPLATE_LEVEL_END_PATH
)


def find_start_end_levels(
        frame_generator_constructor,
        scale_factors,
        template_level_start_path = TEMPLATE_LEVEL_START_PATH,
        template_level_end_path = TEMPLATE_LEVEL_END_PATH,
        level_start_detection_thr = LEVEL_START_DETECTION_THR,
        level_end_detection_thr = LEVEL_END_DETECTION_THR
    ):
    # Load templates for level start and level end. Must not have any alpha channel
    # because if it does template match considers transparency in match.
    template_level_start = utils.load_image(
        template_level_start_path,
        transparency = False,
        resize_kwargs = scale_factors
    )
    template_level_end = utils.load_image(
        template_level_end_path,
        transparency = False,
        resize_kwargs = scale_factors
    )

    # Search level start and end in each frame of the video.
    results = match_template_whole_video(
        frame_generator_constructor(),
        [template_level_start, template_level_end]
    )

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

    return {level: range for level, range in enumerate(level_frame_ranges, start = 1)}
