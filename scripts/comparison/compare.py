from functools import partial
from math import isclose

from comparison_src import analysis
from comparison_src.command_log_reader import CommandLogReader
from comparison_src.constants import (
    REFERENCE_COMMAND_LOG_PATH,
    REFERENCE_VIDEO_PATH,
)
from comparison_src.image_registration import ImageRegistration
from comparison_src.wrap_game_engine import GameFrames
from comparison_src.wrap_videos import Video


def _draw_frame(frame):
    import cv2

    frame = cv2.resize(frame, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
    cv2.imshow("", frame)
    key = cv2.waitKey(0)
    if key == ord("q"):
        quit()


CACHE_NAME = "persistent_cache.pkl"


def _persistant_cache_dump(*varnames):
    import pickle

    to_dump = {k: globals().get(k) for k in varnames}
    with open(CACHE_NAME, "wb") as file:
        pickle.dump(to_dump, file)


def _persistant_cache_load():
    import os
    import pickle

    if not os.path.isfile(CACHE_NAME):
        return False
    with open(CACHE_NAME, "rb") as file:
        loaded = pickle.load(file)
    globals().update(loaded)
    return True


def _compare_level(
    video_generator_constructor,
    game_frames_generator,
    level,
    level_frame_ranges,
    image_registration,
    command_log,
):
    # Sanity checks.
    if level not in level_frame_ranges:
        raise RuntimeError(f"level {level} is missing from detected frame ranges.")
    if game_frames_generator.game.level != level:
        raise RuntimeError(
            f"{type(game_frames_generator).__name__} contains "
            f"{type(game_frames_generator.game).__name__} "
            f"with incorrect level: {game_frames_generator.game.level}. "
            f"Expected {level}."
        )
    game_frames_generator.game.reset_to_level_start()

    # If first level, we want to start a bit before because we want to include the first
    # welcome screen in comparison.
    frame_range = dict(level_frame_ranges[level])
    if level == 1:
        frame_range["start"] -= GameFrames.get_first_welcome_frames_duration()
        if frame_range["start"] < 0:
            raise RuntimeError(
                "Reference video does not include full first welcome section."
            )

    # Build video generator.
    frame_range = range(frame_range["start"], frame_range["end"])
    video = video_generator_constructor(
        frames_start=frame_range.start, frames_number=len(frame_range)
    )

    # Compare frame-by-frame.
    for frame_idx, video_frame in zip(frame_range, video, strict=False):
        success, game_frame = game_frames_generator.move_and_read_frame(
            command_log.get_command(frame_idx)
        )
        if not success:
            raise RuntimeError("Game terminated before video recording was over.")

        video_frame = image_registration.registration(video_frame)

        import cv2
        import numpy as np

        avg_diff = np.abs(game_frame.astype(np.int16) - video_frame).max(axis=-1)
        avg_diff = np.stack([avg_diff] * 3, axis=-1).astype(np.uint8)

        merged = [(game_frame > 5).any(axis=-1), (video_frame > 5).any(axis=-1)]
        merged.insert(0, np.zeros_like(merged[0]))
        merged = np.stack(merged, axis=-1)
        merged = (merged * 255).astype(np.uint8)

        all = np.concatenate([game_frame, video_frame, avg_diff, merged], axis=1)

        all = cv2.copyMakeBorder(
            all,
            top=30,
            bottom=0,
            left=0,
            right=0,
            borderType=cv2.BORDER_CONSTANT,
            value=[0, 0, 0],
        )

        all = cv2.putText(
            all,
            str(frame_idx),
            (10, 15),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.4,
            (255, 255, 0),
            1,
        )

        _draw_frame(all)


if __name__ == "__main__":
    if not _persistant_cache_load():
        video_results = analysis.find_viewport_and_scales(
            partial(
                Video,
                video_path=REFERENCE_VIDEO_PATH,
                progress_bar="Finding viewport and scale of video",
            )
        )

        game_results = analysis.find_viewport_and_scales(
            partial(
                GameFrames, progress_bar="Finding viewport and scale of game engine"
            )
        )

        level_frame_ranges = analysis.find_start_end_levels(
            partial(
                Video,
                video_path=REFERENCE_VIDEO_PATH,
                viewport=video_results.maze_region,
                progress_bar="Finding start and end of levels in video",
            ),
            video_results.scale_factors,
        )

        _persistant_cache_dump("video_results", "game_results", "level_frame_ranges")

    # Sanity checks for the rest of the script.
    if (
        video_results.scale_factors["scale_width"] != 1
        or video_results.scale_factors["scale_height"] != 1
    ):
        raise RuntimeError(
            "The video scaling factors are not exactly 1. Are you sure you are using "
            "a pixel-perfect recording?"
        )
    if (
        game_results.scale_factors["scale_width"] != 1
        or game_results.scale_factors["scale_height"] != 1
    ):
        raise RuntimeError("The game scaling factors are not exactly 1.")
    if not isclose(
        Video(video_path=REFERENCE_VIDEO_PATH)._get_fps(),
        GameFrames._get_fps(),
        rel_tol=1e-6,
    ):
        raise RuntimeError("Mis-matched FPS between video and game engine.")

    image_registration = ImageRegistration(
        video_results.maze_region,
        game_results.maze_region,
        game_results.viewport.width,
        game_results.viewport.height,
        GameFrames.get_background_color(),
    )

    command_log = CommandLogReader(REFERENCE_COMMAND_LOG_PATH)

    _compare_level(
        partial(Video, video_path=REFERENCE_VIDEO_PATH),
        GameFrames(viewport=game_results.viewport),
        1,
        level_frame_ranges,
        image_registration,
        command_log,
    )

    quit()
    # ---------------------------------------
    # LEGACY, DEBUG
    # ---------------------------------------
    import cv2

    tol = 10
    for level in level_frame_ranges.values():
        iter_start = level["start"] - tol
        iter_count = level["end"] - level["start"] + 2 * tol
        iter_step = 1

        frame_idx = iter_start - iter_step
        for frame in Video(
            video_path=REFERENCE_VIDEO_PATH,
            frames_start=iter_start,
            frames_number=iter_count,
            frames_step=iter_step,
        ):
            frame_idx += iter_step

            frame = cv2.copyMakeBorder(
                frame,
                top=30,
                bottom=0,
                left=0,
                right=0,
                borderType=cv2.BORDER_CONSTANT,
                value=[0, 0, 0],
            )

            frame = cv2.putText(
                frame,
                str(frame_idx),
                (10, 15),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (255, 255, 0),
                1,
            )

            if frame_idx == level["start"]:
                frame = cv2.putText(
                    frame,
                    "Level Start",
                    (100, 15),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 0, 255),
                    1,
                )
            if frame_idx == level["end"]:
                frame = cv2.putText(
                    frame,
                    "Level End",
                    (100, 15),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 0, 255),
                    1,
                )

            command = command_log.get_command(frame_idx)
            if command is not None:
                frame = cv2.putText(
                    frame,
                    command.name,
                    (180, 15),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (0, 255, 0),
                    1,
                )

            _draw_frame(frame)
    # ---------------------------------------

    # TODO: Find a way to align detected level start with game start (frame perfect)
