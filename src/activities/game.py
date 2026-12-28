from pyglet.window import key

from src.activities.activity import Activity
from src.constants import (
    EXTRA_LIFE_POINTS_REQUIREMENT,
    FRIGHT_TIME_AND_FLASHES,
    FRUIT_LIFETIME_CLOCK_TICKS,
    FRUIT_SPAWN_POSITION,
    FRUIT_SPAWN_THRESHOLDS,
    GAME_COMPLETED_LEVEL,
    LEVEL_STATES_DURATION,
    LEVEL_WITH_INTERMISSIONS,
    MOVEMENT_CALLS_PER_FRAME,
    PIXEL_SIZE,
    SECOND_CLOCK_FRAMES,
    STARTING_LIVES_PACMAN,
    SUBSECOND_CLOCK_FRAMES,
    DynamicUIElements,
    LevelStates,
    MazeTiles,
    ScoreActions,
    UpdatableUIElements,
)
from src.directions import Vector2
from src.game_objects.ghosts.ghost_coordinator import GhostsCoordinator
from src.game_objects.maze import Maze
from src.game_objects.pacman import PacMan
from src.game_objects.score import Score


class Game(Activity):
    """
    Runs the game by implementing game state updates, reaction to keys and screen
    updates.
    """

    def __init__(self, graphics, sounds):
        """Override of method from Activity class, instancing all game objects."""
        super().__init__(graphics, sounds)

        self._score = Score()

        self._lives = STARTING_LIVES_PACMAN
        self._extra_life_awarded = False

        # Create private attributes to hold level state and duration of the state.
        self._level_state = None
        self._level_state_counter = 0

        # Create attributes that will be initialized in _reset_level.
        self._level = 0
        self._maze = None
        self._pacman = None
        self._ghosts = None
        self._fright_ticks = None
        self._fruit_visible_ticks = 0
        self._clock_phase = 0
        self._movement_attempts = None
        # Collisions are flagged when detected and only take effect at the next
        # movement step, as in the original game.
        self._eaten_ghost_and_awarded_score = None
        self._pacman_caught = False

        self._set_level_state(LevelStates.FIRST_WELCOME)
        self._sounds.notify_first_welcome()
        self._reset_level(new=True)

    def notify_destruction(self):
        """
        Override of method from Activity class, returning the values needed by
        GameCompleted to function.
        """
        return {"score": self._score, "lives": self._lives, "level": self._level}

    def _reset_level(self, new):
        if new:
            self._level += 1
            self._maze = Maze()
            self._ghosts = GhostsCoordinator(self._level)

        self._pacman = PacMan(self._level)
        self._fright_ticks = 0
        self._fruit_visible_ticks = 0
        self._movement_attempts = MOVEMENT_CALLS_PER_FRAME
        self._eaten_ghost_and_awarded_score = None
        self._pacman_caught = False
        self._graphics.reset_level()

    def event_draw_screen(self):
        """
        Override of method from Activity class, drawing the game state on the screen.
        """

        match self._level_state:
            case LevelStates.FIRST_WELCOME:
                ui_elements = (
                    DynamicUIElements.READY_TEXT | DynamicUIElements.PLAYER_ONE_TEXT
                )
            case LevelStates.READY:
                ui_elements = (
                    DynamicUIElements.READY_TEXT
                    | DynamicUIElements.PACMAN
                    | DynamicUIElements.GHOSTS
                )
            case LevelStates.DEATH:
                ui_elements = DynamicUIElements.PACMAN | DynamicUIElements.FRUIT
            case LevelStates.COMPLETED | LevelStates.INTERMISSION:
                ui_elements = DynamicUIElements.PACMAN
            case LevelStates.GAME_OVER:
                ui_elements = DynamicUIElements.GAME_OVER_TEXT
            case LevelStates.PAUSE_AFTER_EATING:
                ui_elements = (
                    DynamicUIElements.GHOSTS
                    | DynamicUIElements.FRUIT
                    | DynamicUIElements.ACTION_SCORES
                )
            case (
                LevelStates.PLAYING
                | LevelStates.PAUSE_BEFORE_DEATH
                | LevelStates.PAUSE_BEFORE_COMPLETED
            ):
                ui_elements = (
                    DynamicUIElements.PACMAN
                    | DynamicUIElements.GHOSTS
                    | DynamicUIElements.FRUIT
                    | DynamicUIElements.ACTION_SCORES
                )

        if self._fruit_visible_ticks <= 0:
            ui_elements &= ~DynamicUIElements.FRUIT

        self._graphics.draw_game(
            self._maze,
            self._pacman,
            self._ghosts,
            self._score,
            self._lives,
            self._level,
            ui_elements,
        )

    def event_update_state(self, held_keys):
        """
        Override of method from Activity class, updating the state of the activity.
        """
        self._advance_clock()

        # Update Pac-Man's direction based on the keys held down. The order matches the
        # priority the original game gives to directions held together.
        if key.LEFT in held_keys:
            self._pacman.direction = Vector2.LEFT
        elif key.RIGHT in held_keys:
            self._pacman.direction = Vector2.RIGHT
        elif key.UP in held_keys:
            self._pacman.direction = Vector2.UP
        elif key.DOWN in held_keys:
            self._pacman.direction = Vector2.DOWN
        else:
            self._pacman.direction = None

        # Update level state, without updating graphics.
        match self._level_state:
            case LevelStates.PLAYING:
                self._update_game_not_graphics()

            case LevelStates.PAUSE_AFTER_EATING:
                if self._level_state_counter <= 1:
                    # Returning eyes get one last step of the pause before play resumes.
                    self._update_eyes_movement()
                    self._set_level_state(LevelStates.PLAYING)
                    self._ghosts.notify_clear_was_just_eaten()
                    self._movement_attempts = 1
                    self._update_game_not_graphics()
                else:
                    for _ in range(MOVEMENT_CALLS_PER_FRAME):
                        self._update_eyes_movement()

        # Update graphics states.
        match self._level_state:
            case LevelStates.FIRST_WELCOME | LevelStates.READY:
                ui_elements = UpdatableUIElements.UI | UpdatableUIElements.SCORE
            case LevelStates.PLAYING:
                ui_elements = (
                    UpdatableUIElements.PACMAN
                    | UpdatableUIElements.GHOSTS
                    | UpdatableUIElements.MAZE
                    | UpdatableUIElements.UI
                    | UpdatableUIElements.SCORE
                )
            case (
                LevelStates.DEATH
                | LevelStates.COMPLETED
                | LevelStates.PAUSE_BEFORE_COMPLETED
            ):
                ui_elements = (
                    UpdatableUIElements.PACMAN
                    | UpdatableUIElements.MAZE
                    | UpdatableUIElements.UI
                    | UpdatableUIElements.SCORE
                )
            case LevelStates.PAUSE_AFTER_EATING:
                ui_elements = (
                    UpdatableUIElements.MAZE
                    | UpdatableUIElements.UI
                    | UpdatableUIElements.SCORE
                )
            case LevelStates.PAUSE_BEFORE_DEATH:
                ui_elements = (
                    UpdatableUIElements.GHOSTS
                    | UpdatableUIElements.MAZE
                    | UpdatableUIElements.UI
                    | UpdatableUIElements.SCORE
                )
            case LevelStates.GAME_OVER:
                ui_elements = UpdatableUIElements.UI | UpdatableUIElements.SCORE
            case LevelStates.INTERMISSION:
                ui_elements = None
        self._graphics.update(self._pacman, ui_elements)

        # Transition to new level state if needed.
        change_state = self._level_state_counter <= 0
        self._level_state_counter -= 1

        match self._level_state:
            case LevelStates.PLAYING:
                self._calculate_new_game_state()

            case LevelStates.FIRST_WELCOME:
                if change_state:
                    self._set_level_state(LevelStates.READY)
                    self._lives -= 1

            case LevelStates.READY:
                if change_state:
                    self._set_level_state(LevelStates.PLAYING)
                    self._pacman.state_set_moving()

            case LevelStates.DEATH:
                if change_state:
                    self._lives -= 1
                    if self._lives >= 0:
                        self._set_level_state(LevelStates.READY)
                        self._reset_level(new=False)
                    else:
                        self._set_level_state(LevelStates.GAME_OVER)

            case LevelStates.COMPLETED:
                if change_state:
                    if self._level in LEVEL_WITH_INTERMISSIONS:
                        self._set_level_state(LevelStates.INTERMISSION)
                    else:
                        self._set_level_state(LevelStates.READY)
                        self._reset_level(new=True)
                        if self._level == GAME_COMPLETED_LEVEL:
                            return self._level

            case LevelStates.INTERMISSION:
                old_level = self._level
                self._set_level_state(LevelStates.READY)
                self._reset_level(new=True)
                return old_level

            case LevelStates.GAME_OVER:
                if change_state:
                    return True  # Tell Window class we need to change activity.

            case LevelStates.PAUSE_BEFORE_DEATH:
                if change_state:
                    self._set_level_state(LevelStates.DEATH)
                    self._pacman.state_set_death()
                    self._ghosts.notify_life_lost(self._level)
                    self._sounds.notify_life_lost()

            case LevelStates.PAUSE_BEFORE_COMPLETED:
                if change_state:
                    self._set_level_state(LevelStates.COMPLETED)
                    self._graphics.notify_level_end()

        return False

    def _advance_clock(self):
        self._clock_phase = (self._clock_phase + 1) % SECOND_CLOCK_FRAMES
        if self._clock_phase == 0 and self._fruit_visible_ticks > 0:
            self._fruit_visible_ticks -= 1

    def _update_game_not_graphics(self):
        self._ghosts.update_begin(self._level)
        self._pacman.update_begin()
        for _ in range(self._movement_attempts):
            self._update_movement_step()

        # A collision also holds back ghosts in the house and the movement mode timer.
        interrupted = (
            self._level_state != LevelStates.PLAYING
            or self._eaten_ghost_and_awarded_score is not None
            or self._pacman_caught
        )
        if not interrupted:
            self._ghosts.update_end(
                self._level, self._is_fright_on, self._maze, self._pacman
            )
        if self._level_state == LevelStates.PLAYING:
            self._sounds.queue_correct_siren(
                self._maze.n_pellets_remaining,
                self._is_fright_on,
                self._ghosts.any_ghost_retreating,
            )
        self._movement_attempts = MOVEMENT_CALLS_PER_FRAME

    def _update_movement_step(self):
        if self._pacman_caught:
            # Nothing moves anymore.
            if self._level_state == LevelStates.PLAYING:
                self._start_death_pause()
            return

        self._update_eyes_movement()
        if self._eaten_ghost_and_awarded_score is not None:
            self._start_eating_pause()
        if self._level_state != LevelStates.PLAYING:
            return

        if self._check_ghost_collision():
            return

        self._pacman.update_movement(self._is_fright_on, self._maze)
        self._check_pellet(self._pacman.position)
        self._ghosts.update_movement(self._level, self._maze, self._pacman)
        if self._is_fright_on:
            self._fright_ticks -= 1
            if not self._is_fright_on:
                self._ghosts.notify_fright_off()

    def _update_eyes_movement(self):
        self._ghosts.update_movement(
            self._level, self._maze, self._pacman, update_only_transparent=True
        )

    def _calculate_new_game_state(self):
        pacman_new_position = self._pacman.position

        # Check if eaten a fruit.
        if self._fruit_visible_ticks:
            pacman_old_position = self._pacman.old_position

            was_on_fruit = (
                pacman_old_position.y == pacman_new_position.y == FRUIT_SPAWN_POSITION.y
            ) and (
                (
                    pacman_old_position.x
                    <= FRUIT_SPAWN_POSITION.x
                    <= pacman_new_position.x
                )
                or (
                    pacman_new_position.x
                    <= FRUIT_SPAWN_POSITION.x
                    <= pacman_old_position.x
                )
            )
            if was_on_fruit:
                self._fruit_eaten()

        # End level if completed.
        if self._maze.completed:
            self._set_level_state(LevelStates.PAUSE_BEFORE_COMPLETED)
            self._pacman.state_become_round()
            self._sounds.stop()

        # Update lives if score high enough.
        if (
            not self._extra_life_awarded
            and self._score.score >= EXTRA_LIFE_POINTS_REQUIREMENT
        ):
            self._lives += 1
            self._extra_life_awarded = True
            self._sounds.notify_extra_life()

    def _check_ghost_collision(self):
        """Flags the collision with a ghost, if any. Returns True if there was one."""
        ghost = self._ghosts.find_collision(
            self._maze, self._pacman, self._is_fright_on
        )
        if ghost is None:
            return False

        if ghost.frightened:
            score = self._score.add_to_score(ScoreActions.EAT_GHOST)
            self._sounds.notify_ghost_eaten()
            self._eaten_ghost_and_awarded_score = ghost, score
        else:
            self._pacman_caught = True
        return True

    def _start_eating_pause(self):
        ghost, score = self._eaten_ghost_and_awarded_score
        self._eaten_ghost_and_awarded_score = None

        ghost.notify_was_just_eaten()
        self._set_level_state(LevelStates.PAUSE_AFTER_EATING)
        # The original game counts ten overflows of a shared six-frame clock.
        # The first overflow may arrive in fewer than six frames.
        self._level_state_counter += 1 - self._clock_phase % SUBSECOND_CLOCK_FRAMES
        self._graphics.notify_ghost_eaten(score, ghost.position)

    def _start_death_pause(self):
        self._set_level_state(LevelStates.PAUSE_BEFORE_DEATH)
        self._sounds.stop()

    def _check_pellet(self, position):
        pellet_type = self._maze.eat_check_pellet(position + Vector2.LEFT * PIXEL_SIZE)
        if pellet_type is not None:
            self._pellet_eaten(pellet_type)

    def _pellet_eaten(self, pellet_type):
        self._pacman.add_penalty(pellet_type)
        self._ghosts.notify_pellet_eaten(self._level)
        self._score.add_to_score(
            ScoreActions.EAT_PELLET
            if pellet_type == MazeTiles.PELLET
            else ScoreActions.EAT_POWER_PELLET
        )
        self._sounds.notify_pellet_eaten()

        if pellet_type == MazeTiles.POWER_PELLET:
            fright_duration, fright_flashes = FRIGHT_TIME_AND_FLASHES(self._level)

            self._fright_ticks = fright_duration * MOVEMENT_CALLS_PER_FRAME
            self._score.notify_fright_on()
            self._ghosts.notify_fright_on(fright_duration)
            self._graphics.notify_fright_on(fright_duration, fright_flashes)

        if self._maze.n_pellets_remaining in FRUIT_SPAWN_THRESHOLDS:
            self._fruit_visible_ticks = FRUIT_LIFETIME_CLOCK_TICKS

    def _fruit_eaten(self):
        self._fruit_visible_ticks = 0
        score = self._score.add_to_score(ScoreActions.EAT_FRUIT, self._level)
        self._graphics.notify_fruit_eaten(score)
        self._sounds.notify_fruit_eaten()

    def _set_level_state(self, new_state):
        if new_state not in LevelStates:
            raise ValueError("Invalid state provided to Game._set_level_state")

        self._level_state = new_state
        self._level_state_counter = LEVEL_STATES_DURATION[new_state]

    # Defining properties for some private attributes.
    _is_fright_on = property(lambda self: self._fright_ticks > 0)
