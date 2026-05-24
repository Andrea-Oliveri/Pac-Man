from dataclasses import dataclass

import numpy as np

from .image_registration import ImageRegistration
from .wrap_game_engine import Moves
from .constants import SEARCH_ROLLING_DEPTH


@dataclass(frozen = True, slots = True)
class _Node:
    move: Moves | None
    score: int | float
    parent: _Node
    children: list[_Node]


class Tree:
    def __init__(self, rolling_depth):
        self._moves = list[Moves | None] = []
        self._rolling_depth: int = rolling_depth
        self._root: _Node = None
        self._leaves = list[_Node] = []


def search(video, game_frames, video_maze_region, game_maze_region, rolling_depth = SEARCH_ROLLING_DEPTH):
    image_registration = ImageRegistration().setup(video_maze_region, game_maze_region)

    for video_frame in video:
        game_state_copy = game_frames.game.deepcopy()

        valid_moves_nodes = []
        invalid_move_node = None

        for move in Moves:
            game_frames.game = game_state_copy
            move_is_valid, game_frame = game_frames.move_and_read_frame(move)

            if move_is_valid:
                score = _get_score(video_frame, game_frame, image_registration)
                valid_moves_nodes.append(_Node(move = move, score = score, parent = None, children = []))
            elif invalid_move_node is None:
                score = _get_score(video_frame, game_frame, image_registration)
                invalid_move_node = _Node(move = None, score = score, parent = None, children = [])


def _get_score(video_frame, game_frame, image_registration):
    video_frame, game_frame = image_registration.registration(video_frame, game_frame)
    score = np.count_nonzero(np.all(video_frame == game_frame, axis = -1))
    return score
