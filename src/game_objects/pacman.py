# -*- coding: utf-8 -*-

from src.directions import Vector2
from src.game_objects.character import Character
from src.game_objects.movement import MovementPattern

from src.constants import (MOVEMENT_PATTERNS,
                           PIXEL_SIZE,
                           PACMAN_START_POSITION,
                           PACMAN_SPAWN_PENALTY,
                           PacManStates,
                           PACMAN_PELLET_PENALTIES)





class PacMan(Character):

    def __init__(self, level):
        super().__init__(position  = PACMAN_START_POSITION,
                         direction = Vector2.LEFT)

        self._old_position = self._position
        self._state = PacManStates.SPAWNING
        self._penalty = PACMAN_SPAWN_PENALTY
        
        patterns = MOVEMENT_PATTERNS(level)
        self._normal_movement_pattern = MovementPattern(patterns.pacman_normal)
        self._powered_movement_pattern = MovementPattern(patterns.pacman_powered)

        self._direction_input = None
        self._turn_center = None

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
        pattern = self._powered_movement_pattern if fright else self._normal_movement_pattern
        if not pattern.step():
            return

        # Pac-Man is not allowed to change direction if he is already turning.
        if self._state != PacManStates.TURNING:
            # Try to change direction.
            turning = self._update_direction(maze)

            # Update state based on if Pac-Man turns or not.
            if turning:
                self._state = PacManStates.TURNING

        # Try to move.
        is_stuck, turning = self._update_position(maze)
        if not turning:
            self._state = PacManStates.STUCK if is_stuck else PacManStates.MOVING

    def _update_direction(self, maze):
        # Note that reversing direction is allowed in Pac-Man.

        # If nothing to do, reset and return.
        if self._direction_input is None or self._direction_input == self._direction:
            self._direction_input = None
            return False

        # If turn allowed in that direction, do it.
        tile_position = self.tile_position()
        if not maze.tile_is_not_walkable(tile_position + self._direction_input):
            self._turn_center     = maze.get_tile_center(tile_position)
            self._direction       = self._direction_input
            self._direction_input = None
            return True

        # If turn will be allowed soon (one-cell forwards), allow anticipating it.
        if maze.tile_is_not_walkable(tile_position + self._direction + self._direction_input):
            self._direction_input = None

        return False

    def add_penalty(self, pellet_type):
        self._penalty = PACMAN_PELLET_PENALTIES[pellet_type]

    def state_become_round(self):
        self._state = PacManStates.SPAWNING

    def state_set_moving(self):
        self._state = PacManStates.MOVING

    def state_set_death(self):
        self._state = PacManStates.DEAD

    def _update_position(self, maze):
        distance = PIXEL_SIZE

        # When turning, specific movement logic needed to bring Pac-Man back to center of corridor.
        # No collision detection because this was already checked by PacMan._update_direction method.
        if self._state == PacManStates.TURNING:
            self._position += self._direction * distance

            match self._direction:
                case Vector2.LEFT | Vector2.RIGHT:
                    coord_to_move = 'y'
                case Vector2.UP   | Vector2.DOWN:
                    coord_to_move = 'x'

            desired_value_coord = getattr(self._turn_center, coord_to_move)
            offset = desired_value_coord - getattr(self._position, coord_to_move)

            if abs(offset) <= distance:
                setattr(self._position, coord_to_move, desired_value_coord)
                self._turn_center = None
                return False, False # Not stuck, not turning anymore.

            if offset >= 0:
                new_value_coord = getattr(self._position, coord_to_move) + distance
            else:
                new_value_coord = getattr(self._position, coord_to_move) - distance

            setattr(self._position, coord_to_move, new_value_coord)
            return False, True # Not stuck, still turning.

        is_stuck, _, _ = super()._update_position_one_pixel(maze)
        return is_stuck, False # If he wasn't turning, he is not turning due to this function.



    # Defining properties for some private attributes.
    def _set_direction(self, direction):
        if direction not in (Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN):
            raise ValueError('Invalid direction provided to Pacman._set_direction')

        # Setting a temporary variable holding the requested direction.
        # True direction will be set during next game tick only if appropriate.
        self._direction_input = direction


    position      = property(lambda self: self._position)
    old_position  = property(lambda self: self._old_position)
    direction     = property(lambda self: self._direction, _set_direction)
    state         = property(lambda self: self._state)
