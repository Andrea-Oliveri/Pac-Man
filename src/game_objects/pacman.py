from math import copysign

from src.constants import (
    MOVEMENT_PATTERNS,
    PACMAN_PELLET_PENALTIES,
    PACMAN_SPAWN_PENALTY,
    PACMAN_START_POSITION,
    PIXEL_SIZE,
    PacManStates,
)
from src.directions import Vector2
from src.game_objects.character import Character
from src.game_objects.movement import MovementPattern


class PacMan(Character):
    def __init__(self, level):
        super().__init__(position=PACMAN_START_POSITION, direction=Vector2.LEFT)

        self._old_position = self._position
        self._state = PacManStates.SPAWNING
        self._penalty = PACMAN_SPAWN_PENALTY

        patterns = MOVEMENT_PATTERNS(level)
        self._normal_movement_pattern = MovementPattern(patterns.pacman_normal)
        self._powered_movement_pattern = MovementPattern(patterns.pacman_powered)

        # The original game tracks separately the last direction requested, the one
        # Pac-Man faces (Character._direction) and the one he actually moves along.
        self._direction_input = None
        self._last_requested_direction = self._direction
        self._movement_direction = self._direction

    def update_begin(self):
        if self._state not in (PacManStates.SPAWNING, PacManStates.DEAD):
            self._old_position = self._position

    def update_movement(self, fright, maze):
        # Ignore any request to change direction.
        if self._state in (PacManStates.SPAWNING, PacManStates.DEAD):
            self._direction_input = None
            return

        # Apply penalty if any.
        if self._penalty:
            self._penalty -= 1
            return

        # Check if pattern allows movement.
        pattern = (
            self._powered_movement_pattern if fright else self._normal_movement_pattern
        )
        if not pattern.step():
            return

        # Try to change direction.
        if not self._update_direction(maze):
            self._state = PacManStates.STUCK
            return

        # Move.
        self._update_position(maze)
        self._state = PacManStates.MOVING

    def _update_direction(self, maze):
        """
        Chooses the directions Pac-Man faces and moves along. Returns False if he can
        not move at all.
        """
        # Note that reversing direction is allowed in Pac-Man.
        tile_position = self.tile_position()
        tile_center = maze.get_tile_center(tile_position)
        requested = self._direction_input

        if requested is not None:
            # The original game does not remember requests made at the tunnel's ends.
            if not maze.tile_is_out_of_bounds(
                tile_position, treat_outer_columns_as_out_of_bounds=True
            ):
                self._last_requested_direction = requested

            # If turn will be allowed soon (one-cell forward), allow anticipating it.
            if not maze.tile_is_not_walkable(tile_center + requested):
                self._direction = self._movement_direction = requested
                return True

        if maze.tile_is_not_walkable(tile_center + self._movement_direction):
            # The original game checks for the tile center along the axis Pac-Man faces,
            # not the one he moves along. While cornering these can differ, and he may
            # stop slightly off-center.
            coord_facing = "x" if self._direction.x else "y"
            if getattr(self._position, coord_facing) % 1 == 0.5:
                return False

            # Without input, Pac-Man turns to face the last requested direction while
            # still moving towards the wall.
            if requested is None:
                self._direction = self._last_requested_direction

        return True

    def add_penalty(self, pellet_type):
        self._penalty = PACMAN_PELLET_PENALTIES[pellet_type]

    def state_become_round(self):
        self._state = PacManStates.SPAWNING

    def state_set_moving(self):
        self._state = PacManStates.MOVING

    def state_set_death(self):
        self._state = PacManStates.DEAD

    def _update_position(self, maze):
        self._position += self._movement_direction * PIXEL_SIZE

        # Pac-Man cuts corners: at every step he also drifts one pixel towards the
        # center of the corridor he is facing.
        coord_to_center = "y" if self._direction.x else "x"
        tile_center = maze.get_tile_center(self.tile_position())
        current_value = getattr(self._position, coord_to_center)
        offset = getattr(tile_center, coord_to_center) - current_value
        if offset:
            new_value = current_value + copysign(PIXEL_SIZE, offset)
            setattr(self._position, coord_to_center, new_value)

        self._warp_if_needed(maze)

    # Defining properties for some private attributes.
    def _set_direction(self, direction):
        if direction not in (
            None,
            Vector2.LEFT,
            Vector2.RIGHT,
            Vector2.UP,
            Vector2.DOWN,
        ):
            raise ValueError("Invalid direction provided to Pacman._set_direction")

        # Setting a temporary variable holding the requested direction.
        # True direction will be set during next game tick only if appropriate.
        self._direction_input = direction

    position = property(lambda self: self._position)
    old_position = property(lambda self: self._old_position)
    direction = property(lambda self: self._direction, _set_direction)
    state = property(lambda self: self._state)
