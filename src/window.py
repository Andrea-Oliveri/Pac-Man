import pyglet

from src.activities.game import Game
from src.activities.game_completed import GameCompleted
from src.activities.intermission import Intermission
from src.activities.menu import Menu
from src.constants import (
    BACKGROUND_COLOR,
    GAME_COMPLETED_LEVEL,
    GAME_ORIGINAL_UPDATES_INTERVAL,
    GAME_TENTATIVE_UPDATES_INTERVAL,
    LAYOUT_N_COLS_TILES,
    LAYOUT_N_ROWS_TILES,
    LAYOUT_PX_PER_UNIT_LENGHT,
    WINDOW_ICON_PATH,
    WINDOW_INIT_KWARGS,
    WINDOW_MINIMUM_SIZE,
)
from src.graphics import Graphics
from src.sounds import Sounds


class Window(pyglet.window.Window):
    def __init__(self):
        super().__init__(**WINDOW_INIT_KWARGS, visible=False)

        self.set_minimum_size(*WINDOW_MINIMUM_SIZE)

        icon = pyglet.image.load(WINDOW_ICON_PATH)
        self.set_icon(icon)

        # Set background color.
        pyglet.gl.glClearColor(*BACKGROUND_COLOR, 1)
        self._first_time_drawing = True

        self._graphics = Graphics()
        self._sounds = Sounds()
        self._held_keys = set()

        self._current_activity = Menu(self._graphics, self._sounds)
        self._backup_activity = (
            None  # Used only to store Game activity during intermissions.
        )

        # FPS locked to screen refresh rate (vsync enabled).
        # Number of updates per second can be freely chosen though.
        pyglet.clock.schedule_interval(
            self.on_state_update, GAME_TENTATIVE_UPDATES_INTERVAL
        )
        self._residual_update_interval = 0

    def on_resize(self, width, height):
        desired_width = LAYOUT_N_COLS_TILES * LAYOUT_PX_PER_UNIT_LENGHT
        desired_height = LAYOUT_N_ROWS_TILES * LAYOUT_PX_PER_UNIT_LENGHT

        scale = min(width // desired_width, height // desired_height)
        viewport_width = desired_width * scale
        viewport_height = desired_height * scale

        pad_x = (width - viewport_width) / 2
        pad_y = (height - viewport_height) / 2

        self.viewport = (pad_x, pad_y, viewport_width, viewport_height)

        return pyglet.event.EVENT_HANDLED  # Don't call the default handler

    def on_key_press(self, symbol, modifiers):
        self._held_keys.add(symbol)

    def on_key_release(self, symbol, modifiers):
        self._held_keys.discard(symbol)

    def on_deactivate(self):
        # Keys released while the window is not focused are never notified.
        self._held_keys.clear()

    def on_state_update(self, dt):
        # Force updates to happen with the same frame-rate as in the original game.
        self._residual_update_interval += dt
        while self._residual_update_interval >= GAME_ORIGINAL_UPDATES_INTERVAL:
            self._residual_update_interval -= GAME_ORIGINAL_UPDATES_INTERVAL
            self.on_state_update_step()

    def on_state_update_step(self):
        retval = self._current_activity.event_update_state(self._held_keys)

        if retval is False:
            return

        retval_destruction = self._current_activity.notify_destruction()

        if isinstance(self._current_activity, Menu):
            # retval is True if we need to change from Menu to Game.
            self._current_activity = Game(self._graphics, self._sounds)

        elif isinstance(self._current_activity, Game):
            if retval is True:
                # retval is True if we need to change from Game to Menu.
                self._current_activity = Menu(self._graphics, self._sounds)
            # retval is an integer representing the game level.
            elif retval == GAME_COMPLETED_LEVEL:
                self._current_activity = GameCompleted(
                    self._graphics, self._sounds, **retval_destruction
                )
            # It must be time for an intermission.
            else:
                self._backup_activity = self._current_activity
                self._current_activity = Intermission(
                    self._graphics, self._sounds, retval
                )

        elif isinstance(self._current_activity, Intermission):
            self._current_activity = self._backup_activity
            self._backup_activity = None

        elif isinstance(self._current_activity, GameCompleted):
            self._current_activity = Menu(self._graphics, self._sounds)

    def on_draw(self):
        if self._first_time_drawing:
            self.set_visible(True)
            self._first_time_drawing = False

        self.clear()
        self._current_activity.event_draw_screen()
