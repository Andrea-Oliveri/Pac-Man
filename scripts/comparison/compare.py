from functools import partial
from dataclasses import dataclass

from comparison_src import analyse
from comparison_src.command_log_reader import CommandLogReader
from comparison_src.constants import Region, REFERENCE_VIDEO_PATH, REFERENCE_COMMAND_LOG_PATH
from comparison_src.image_registration import ImageRegistration
from comparison_src.wrap_game_engine import GameFrames
from comparison_src.wrap_videos import Video


@dataclass(frozen = True, kw_only = True)
class Results:
    viewport: Region
    maze_region: Region
    scale_factors: dict[str: int | float]



def _draw_frame(frame):
    import cv2

    frame = cv2.resize(
        frame,
        None,
        fx=2,
        fy=2,
        interpolation=cv2.INTER_NEAREST
    )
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
    import pickle
    import os
    if not os.path.isfile(CACHE_NAME):
        return False
    with open(CACHE_NAME, "rb") as file:
        loaded = pickle.load(file)
    globals().update(loaded)
    return True



def _find_viewport_and_scales(frame_generator_constructor, frames_to_search = 200, frames_step = 15, progress_bar = False):
    frame_generator_constructor = partial(
        frame_generator_constructor,
        frames_step = frames_step,
        frames_number = frames_to_search,
        progress_bar = progress_bar
    )

    viewport = analyse.find_viewport(
        frame_generator_constructor()
    )

    scale_height, scale_width, maze_region = analyse.find_scale_and_maze_region(
        frame_generator_constructor(
            viewport = viewport
        )
    )

    return Results(
        viewport = viewport,
        maze_region = maze_region,
        scale_factors = {"scale_height": scale_height, "scale_width": scale_width}
    )


if __name__ == "__main__":

    if not _persistant_cache_load():
        video_results = _find_viewport_and_scales(
            partial(Video, video_path = REFERENCE_VIDEO_PATH),
            progress_bar = "Finding viewport and scale of video"
        )
        game_results = _find_viewport_and_scales(
            GameFrames,
            progress_bar = "Finding viewport and scale of game engine"
        )

        level_frame_ranges = analyse.find_start_end_levels(
            Video(
                video_path = REFERENCE_VIDEO_PATH,
                viewport = video_results.maze_region,
                progress_bar = "Finding start and end of levels in video",
            ),
            video_results.scale_factors
        )

        _persistant_cache_dump("video_results", "game_results", "level_frame_ranges")

    # The rest of the script was created assuming a reference video which is a perfect lossless
    # recording of a Pacman game: no video-encoding artefacts, no horizontal or vertical scaling.
    # This choice was done for simplicity to handle the frames and identify parameters of algorithms.
    if video_results.scale_factors["scale_width"] != 1 or video_results.scale_factors["scale_height"] != 1:
        raise RuntimeError(
            "The video scaling factors are not exactly 1. Are you sure you are using a pixel-perfect recording?"
        )
    if game_results.scale_factors["scale_width"] != 1 or game_results.scale_factors["scale_height"] != 1:
        raise RuntimeError(
            "The game scaling factors are not exactly 1."
        )
    if Video(video_path = REFERENCE_VIDEO_PATH)._get_fps() != GameFrames()._get_fps():
        raise RuntimeError(
            "Mis-matched FPS between video and game engine."
        )

    image_registration = ImageRegistration().setup(video_results.maze_region, game_results.maze_region)

    command_log = CommandLogReader(REFERENCE_COMMAND_LOG_PATH)

    # ---------------------------------------
    # DEBUG
    # ---------------------------------------
    import cv2

    tol = 10
    for level in level_frame_ranges:
        iter_start = level["start"] - tol
        iter_count = level["end"] - level["start"] + 2 * tol
        iter_step = 1

        frame_idx = iter_start - iter_step
        for frame in Video(video_path = REFERENCE_VIDEO_PATH, frames_start = iter_start, frames_number = iter_count, frames_step = iter_step):
            frame_idx += iter_step

            frame = cv2.copyMakeBorder(
                frame,
                top=30,
                bottom=0,
                left=0,
                right=0,
                borderType=cv2.BORDER_CONSTANT,
                value=[0, 0, 0]
            )

            frame = cv2.putText(frame, str(frame_idx), (10, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 0), 1)

            if frame_idx == level["start"]:
                frame = cv2.putText(frame, "Level Start", (100, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
            if frame_idx == level["end"]:
                frame = cv2.putText(frame, "Level End", (100, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)

            command = command_log.get_command(frame_idx)
            if command is not None:
                frame = cv2.putText(frame, command.name, (180, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)

            _draw_frame(frame)
    # ---------------------------------------

    # TODO: Find a way to align detected level start with game start (frame perfect)

