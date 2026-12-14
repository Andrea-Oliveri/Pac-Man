# ruff: noqa: E402

# -----------------------------------------------------------------
# Import standard library and installed packages.
# -----------------------------------------------------------------

import inspect
import os
import sys
from contextlib import contextmanager
from copy import deepcopy as _deepcopy

import pyglet

pyglet.options.shadow_window = False  # See explaination in pacman.py at repo root.

import cv2
import numpy as np

from .abstract_frame_generator import AbstractFrameGenerator
from .constants import Commands

# -----------------------------------------------------------------


# -----------------------------------------------------------------
# Import game objects.
# -----------------------------------------------------------------

_GAME_ROOT_DIR = os.path.realpath(os.path.join(os.path.dirname(__file__), "../../.."))
sys.path.insert(0, _GAME_ROOT_DIR)

from src.activities.game import Game as _Game
from src.constants import (
    BACKGROUND_COLOR,
    GAME_ORIGINAL_FPS,
    LAYOUT_N_COLS_TILES,
    LAYOUT_N_ROWS_TILES,
    LAYOUT_PX_PER_UNIT_LENGHT,
    LEVEL_STATES_DURATION,
    LevelStates,
)
from src.game_objects.score import _ScoreValues
from src.graphics import Graphics as _Graphics
from src.graphics.painter import Painter as _Painter
from src.sounds import Sounds as _Sounds

sys.path.pop(0)
del _GAME_ROOT_DIR

# -----------------------------------------------------------------


# -----------------------------------------------------------------
# Patch game objects.
# -----------------------------------------------------------------

# Patch _Sounds class with all methods replaced by no-op.
for name, _ in inspect.getmembers(_Sounds, predicate=inspect.isfunction):
    setattr(_Sounds, name, lambda *args, **kwargs: None)

# Patch Painter class so that deepcopy actually returns a shallow copy.
# This is needed because textures and other OpenGL context can't be safely deepcopied.
_Painter.__deepcopy__ = lambda self, memo: self

# Patch _ScoreValues to not load high-score at start of simulation and not
# store it at its end.
_ScoreValues._high_score_load = lambda self: 0
_ScoreValues._high_score_save = lambda self: None


# Create minimal-implementation Window class to replace the one used in the real game.
class _Window(pyglet.window.Window):
    def __init__(self, width, height, background):
        super().__init__(
            width=width,
            height=height,
            fullscreen=False,
            resizable=False,
            visible=False,
        )
        pyglet.gl.glClearColor(*background, 1)
        self._buffer = (pyglet.gl.GLubyte * (width * height * 3))()

    def draw_frame(self, game):
        if not isinstance(game, _GameWrapper):
            raise RuntimeError(
                "Parameter 'game' must be an instance of class 'Game'. "
                f"Got {type(game)}"
            )

        self.switch_to()
        self.clear()
        game.event_draw_screen()
        return self._grab_frame()

    def _grab_frame(self):
        pyglet.gl.glPixelStorei(pyglet.gl.GL_PACK_ALIGNMENT, 1)

        pyglet.gl.glReadPixels(
            0,
            0,
            self.width,
            self.height,
            pyglet.gl.GL_RGB,
            pyglet.gl.GL_UNSIGNED_BYTE,
            self._buffer,
        )

        # Convert to numpy without copying.
        frame = np.frombuffer(self._buffer, dtype=np.uint8)
        frame = frame.reshape((self.height, self.width, 3))

        # Flip vertically (OpenGL origin is bottom-left).
        frame = np.flipud(frame)

        # Convert colorspaces.
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

        return frame


# Create game wrapper with convenience methods.
class _GameWrapper(_Game):
    def __init__(self):
        super().__init__(_Graphics(), _Sounds())

        # Add an attribute storing if a new game update can be done.
        self._can_be_updated = True
        self._recorded_key = None

    # Add a deepcopy method to Game class for convenience.
    def deepcopy(self):
        return _deepcopy(self)

    # Override to raise if an update can't be done.
    def event_update_state(self):
        if not self._can_be_updated:
            raise RuntimeError("Game object can no longer be updated.")

        retval = super().event_update_state()
        self._can_be_updated = retval is False

    def reset_to_level_start(self):
        self._reset_level(new=False)

    level = property(lambda self: self._level)


# -----------------------------------------------------------------


# -----------------------------------------------------------------
# Module's private attributes.
# -----------------------------------------------------------------

_WINDOW = _Window(
    LAYOUT_N_COLS_TILES * LAYOUT_PX_PER_UNIT_LENGHT,
    LAYOUT_N_ROWS_TILES * LAYOUT_PX_PER_UNIT_LENGHT,
    BACKGROUND_COLOR,
)

# -----------------------------------------------------------------


# -----------------------------------------------------------------
# Module's public interface.
# -----------------------------------------------------------------


class GameFrames(AbstractFrameGenerator):
    def __init__(self, game=None, **kwargs):
        super().__init__(**kwargs)
        self._game = None
        self._set_game(game if game is not None else _GameWrapper())

    @contextmanager
    def _make_stream(self):
        yield

    def _get_original_frame_height_width(self):
        return _WINDOW.height, _WINDOW.width

    @staticmethod
    def _get_fps():
        return GAME_ORIGINAL_FPS

    @staticmethod
    def _get_frames_count():
        return None

    def _read_frame(self):
        success = self._grab_frame()
        return success, _WINDOW.draw_frame(self.game)

    def _grab_frame(self):
        if not self.game._can_be_updated:
            return False

        self.game.event_update_state()
        return True

    def _set_game(self, game):
        if not isinstance(game, _GameWrapper):
            raise TypeError(
                f"game must be of type {_GameWrapper.__name__}. "
                f"Got: {self.game.__class__.__name__}."
            )
        self._game = game

    def move_and_read_frame(self, move):
        control_map = {
            Commands.UP: pyglet.window.key.UP,
            Commands.DOWN: pyglet.window.key.DOWN,
            Commands.LEFT: pyglet.window.key.LEFT,
            Commands.RIGHT: pyglet.window.key.RIGHT,
        }
        symbol = control_map[move] if move is not None else None
        if symbol != self._game._recorded_key:
            if self._game._recorded_key is not None:
                self._game.event_key_released(self._game._recorded_key, modifiers=None)
            if symbol is not None:
                self._game.event_key_pressed(symbol, modifiers=None)
            self._game._recorded_key = symbol
        return self._read_frame_and_apply_viewport()

    @staticmethod
    def get_background_color():
        return BACKGROUND_COLOR

    @staticmethod
    def get_first_welcome_frames_duration():
        return LEVEL_STATES_DURATION[LevelStates.FIRST_WELCOME]

    game = property(lambda self: self._game, _set_game)


__all__ = ["GameFrames"]

# -----------------------------------------------------------------
