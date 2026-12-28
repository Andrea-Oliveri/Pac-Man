from src.constants import (
    DOT_COUNTER_LIMIT,
    DOT_GLOBAL_COUNTER_LIMIT,
    DOTS_NOT_EATEN_TIMER_THR,
    GHOSTS_POWERED_COLLISION_DISTANCE_PIXELS,
    PIXEL_COORDINATES_RANGE,
    PIXEL_SIZE,
    SCATTER_CHASE_ALTERNATIONS,
    Ghost,
    GhostBehaviour,
)
from src.game_objects.ghosts.ghost_personalities import Blinky, Clyde, Inky, Pinky
from src.game_objects.prng import PRNG


# New instance is created at each level.
class GhostsCoordinator:
    def __init__(self, level):
        self._died_this_level = False
        self._reset_level(level, level_start=True)

        # Variables needed to decide when ghosts leave house.
        self._dot_counter_ghosts = [0 for _ in Ghost]
        self._dot_counter_global = 0
        self._dot_counter_global_enable = False

    def _reset_level(self, level, level_start):
        if not level_start:
            self._died_this_level = True

        self._mode_timer = 0
        self._prng = PRNG()

        self._time_since_dot_eaten = 0
        self._house_move = False

        # Instanciate ghosts.
        blinky = Blinky(level, self._prng)
        self._ghosts = (
            blinky,
            Pinky(level, self._prng),
            Inky(level, self._prng, blinky),
            Clyde(level, self._prng),
        )

    def __iter__(self):
        return iter(self._ghosts)

    def _update_movement_mode(self, level, fright):
        # If fright is on, we can't change mode and must not update timer.
        if fright:
            return

        # If fright is off, remove it from all ghosts.
        self._clear_fright_from_all()

        # Update timer.
        self._mode_timer += 1

        # Calculate current mode based on timer value.
        mode_durations = SCATTER_CHASE_ALTERNATIONS(level)

        cumtime = 0
        for mode, duration in mode_durations:
            cumtime += duration

            if self._mode_timer < cumtime:
                self._request_behaviour_to_all(mode)
                return

        raise RuntimeError(
            "Reached end of GhostCoordinator._update_mode without finding a behaviour "
            "for current timer"
        )

    def update_begin(self, level):
        self._time_since_dot_eaten += 1
        self._check_leave_house(level)

    def update_movement(self, level, maze, pacman, update_only_transparent=False):
        """
        Moves either the eyes returning home or all the other ghosts. The original game
        moves the former separately, also on steps interrupted by a collision.
        """
        clyde_in_house = self._ghosts[Ghost.CLYDE].is_in_house
        for ghost in self._ghosts:
            if ghost.was_just_eaten or ghost.transparent != update_only_transparent:
                continue
            ghost.update(
                level,
                maze,
                pacman,
                clyde_in_house,
                self._died_this_level,
                house_only=False,
            )

    def update_end(self, level, fright, maze, pacman):
        if self._house_move:
            clyde_in_house = self._ghosts[Ghost.CLYDE].is_in_house
            for ghost in self._ghosts:
                ghost.update(
                    level,
                    maze,
                    pacman,
                    clyde_in_house,
                    self._died_this_level,
                    house_only=True,
                )
        self._house_move = not self._house_move
        self._update_movement_mode(level, fright)

    def notify_pellet_eaten(self, level):
        self._time_since_dot_eaten = 0

        if self._dot_counter_global_enable:
            self._dot_counter_global += 1
        else:
            for name in Ghost.PINKY, Ghost.INKY, Ghost.CLYDE:
                ghost = self._ghosts[name]
                if ghost.is_in_house:
                    self._dot_counter_ghosts[name] += 1
                    break
        self._check_leave_house(level)

    def find_collision(self, maze, pacman, fright):
        """Returns the ghost Pac-Man collides with, or None if there is none."""
        # The original game checks ghosts from Clyde to Blinky and stops at the first
        # collision. Returning eyes can not collide.
        ghosts = [ghost for ghost in reversed(self._ghosts) if not ghost.transparent]

        pacman_tile = maze.get_tile_center(pacman.tile_position())
        for ghost in ghosts:
            if maze.get_tile_center(ghost.tile_position()) == pacman_tile:
                return ghost

        if fright:
            for ghost in ghosts:
                if self._is_within_powered_reach(pacman, ghost):
                    return ghost

        return None

    @staticmethod
    def _is_within_powered_reach(pacman, ghost):
        # The original game compares wrapped differences: only ghosts slightly to the
        # left of or below Pac-Man are within reach, also across the tunnel's wrap.
        offsets = (
            pacman.position.x - ghost.position.x,
            ghost.position.y - pacman.position.y,
        )
        return all(
            offset / PIXEL_SIZE % PIXEL_COORDINATES_RANGE
            < GHOSTS_POWERED_COLLISION_DISTANCE_PIXELS
            for offset in offsets
        )

    def notify_fright_on(self, fright_duration):
        self._request_behaviour_to_all(GhostBehaviour.FRIGHTENED)

        if fright_duration <= 0:
            self._clear_fright_from_all()

    def notify_fright_off(self):
        self._clear_fright_from_all()

    def notify_life_lost(self, level):
        self._reset_level(level, level_start=False)

        self._dot_counter_global = 0
        self._dot_counter_global_enable = True

    def notify_clear_was_just_eaten(self):
        for ghost in self._ghosts:
            ghost.clear_was_just_eaten()

    def _request_behaviour_to_all(self, behaviour):
        for ghost in self._ghosts:
            ghost.request_behaviour(behaviour)

    def _clear_fright_from_all(self):
        for ghost in self._ghosts:
            ghost.clear_fright()

    def _check_leave_house(self, level):
        for name in Ghost:
            ghost = self._ghosts[name]

            if not ghost.is_in_house:
                continue

            if self._time_since_dot_eaten >= DOTS_NOT_EATEN_TIMER_THR(level):
                self._time_since_dot_eaten = 0
                ghost.request_behaviour(GhostBehaviour.EXITING_HOUSE)
                continue

            if self._dot_counter_global_enable:
                if self._dot_counter_global == DOT_GLOBAL_COUNTER_LIMIT[name]:
                    ghost.request_behaviour(GhostBehaviour.EXITING_HOUSE)
                    self._dot_counter_global_enable = name != Ghost.CLYDE

                # If global dot counter enabled, don't perform the check with regular
                # dot counters.
                continue

            if self._dot_counter_ghosts[name] >= DOT_COUNTER_LIMIT(name, level):
                ghost.request_behaviour(GhostBehaviour.EXITING_HOUSE)

    any_ghost_retreating = property(
        lambda self: any(g.transparent for g in self._ghosts)
    )
