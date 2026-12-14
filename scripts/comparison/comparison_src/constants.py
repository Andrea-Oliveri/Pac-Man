import pathlib
from dataclasses import dataclass
from enum import IntEnum


@dataclass(slots=True, frozen=True)
class Position:
    row: int
    col: int

    def __add__(self, other):
        if not isinstance(other, Position):
            raise ValueError(
                f"argument 'other' must be of type Position. Got {type(other)}"
            )
        return Position(row=self.row + other.row, col=self.col + other.col)


@dataclass(slots=True, frozen=True)
class Region:
    start: Position
    stop: Position
    height = property(lambda self: self.stop.row - self.start.row)
    width = property(lambda self: self.stop.col - self.start.col)

    def __init__(self, start, stop=None, height=None, width=None):
        if not isinstance(start, Position):
            raise ValueError(
                f"argument 'start' must be of type Position. Got {type(start)}"
            )
        if stop is None:
            if not isinstance(height, int) or not isinstance(width, int):
                raise ValueError(
                    "when argument 'stop' is not provided, both 'width' and 'height' "
                    f"must be provided and must be integers. Got {type(width)} and "
                    f"{type(height)} respectively."
                )
            stop = Position(row=start.row + height, col=start.col + width)
        else:
            if height is not None or width is not None:
                raise ValueError(
                    "when argument 'stop' is provided, both 'width' and 'height' "
                    "must not be provided"
                )

        if start.row > stop.row or start.col > stop.col:
            raise ValueError(
                f"start must have row and col <= to stop. Got start: {start} "
                f"and stop {stop}"
            )

        object.__setattr__(self, "start", start)
        object.__setattr__(self, "stop", stop)

    def __contains__(self, other):
        if isinstance(other, Position):
            return (self.start.row <= other.row < self.stop.row) and (
                self.start.col <= other.col < self.stop.col
            )
        elif isinstance(other, Region):
            other_bottom_right_position = other.stop + Position(-1, -1)
            return other.start in self and other_bottom_right_position in self
        raise TypeError(
            f"argument 'other' must be of type Position or Region. Got {type(other)}"
        )


Commands = IntEnum("Commands", ["UP", "DOWN", "RIGHT", "LEFT"])


_ASSETS_FOLDER = pathlib.Path(__file__).resolve().parent.parent / "assets"
_IMAGES_FOLDER = _ASSETS_FOLDER / "images"
_REFERENCE_FOLDER = _ASSETS_FOLDER / "reference"
REFERENCE_VIDEO_PATH = _REFERENCE_FOLDER / "pacman_reference_game.avi"
REFERENCE_COMMAND_LOG_PATH = _REFERENCE_FOLDER / "command_log.csv"
TEMPLATE_LEVEL_START_PATH = _IMAGES_FOLDER / "level_start.png"
TEMPLATE_LEVEL_END_PATH = _IMAGES_FOLDER / "level_end.png"

PARALLEL_MAX_WORKERS = 12

VIEWPORT_SCALE_SEARCH_FRAMES_TO_SEARCH = 200
VIEWPORT_SCALE_SEARCH_FRAMES_STEP = 15

SCALE_PIXELS_TRIAL_RANGE = 20

# For a pixel-perfect video recording, we expect a perfect match in maze region with
# template at start of level.
# At end of level, however, we have Pacman somewhere random in the maze. Hence we need
# to be more tolerant.
_LEVEL_START_END_DETECTION_THR_FROM_MIN = 10
LEVEL_START_DETECTION_THR = 0 + _LEVEL_START_END_DETECTION_THR_FROM_MIN
LEVEL_END_DETECTION_THR = 20 + _LEVEL_START_END_DETECTION_THR_FROM_MIN
