from pyglet.window import key

from src.activities.recording import Recording
from src.constants import RecordingsType


class Menu(Recording):
    """Display the main menu and respond to key presses."""

    def __init__(self, graphics, sounds):
        super().__init__(graphics, sounds, RecordingsType.INTRO)
        # A key still held from the previous activity must not start a game.
        self._was_confirm_held = True

    def event_update_state(self, held_keys):
        """
        Override of method from Activity class, updating the state of the activity.
        Returns True if the game should start and False otherwise.
        """
        super().event_update_state(held_keys)

        is_confirm_held = key.RETURN in held_keys or key.SPACE in held_keys
        must_switch_to_game = is_confirm_held and not self._was_confirm_held
        self._was_confirm_held = is_confirm_held

        return must_switch_to_game
