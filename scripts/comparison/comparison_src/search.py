from dataclasses import dataclass

import numpy as np

from .image_registration import ImageRegistration
from .wrap_game_engine import Moves
from .constants import SEARCH_ROLLING_DEPTH


@dataclass(frozen = True, slots = True)
class _Node:
    move: Moves | None
    game_state: object
    score: int | float
    children: list[_Node]


class Tree:
    def __init__(self, rolling_depth):
        self._moves = list[Moves | None] = []
        self._max_depth: int = rolling_depth
        self._current_depth: int = 0
        self._roots: list[_Node] = []
        self._leaves = list[_Node] = []

    def _make_new_leaves(self, node, video_frame, game_frames_gen, image_registration):
        game_state_copy = node.game_state.deepcopy()

        leaves = []
        invalid_move_found = False

        for move in Moves:
            game_frames_gen.game = game_state_copy.deepcopy()
            move_is_valid, game_frame = game_frames_gen.move_and_read_frame(move)
            new_game_state = game_frames_gen.game

            if not move_is_valid and invalid_move_found:
                continue
            elif not move_is_valid:
                move = None

            score = Tree._get_score(video_frame, game_frame, image_registration)
            leaves.append(_Node(move = move, game_state = new_game_state, score = score, children = []))

        node.children.extend(leaves)
        return leaves

    def _select_best_root(self):

        # -------------------------------
        # Debug.
        # -------------------------------
        all_leaves = []
        for root in self._roots:
            all_leaves.extend(self._iter_leaves_of_root(root))
        assert set(id(e) for e in self._leaves) == set(id(e) for e in all_leaves)
        # -------------------------------

        best_root = None
        best_leaf_score = None
        for root in self._roots:
            pass





    @staticmethod
    def _get_score(video_frame, game_frame, image_registration):
        video_frame, game_frame = image_registration.registration(video_frame, game_frame)
        score = np.count_nonzero(np.all(video_frame == game_frame, axis = -1))
        return score

    @staticmethod
    def _iter_leaves_of_root(node):
        if not node.children:
            yield node
            return

        for child in node.children:
            yield from Tree._iter_leaves_of_root(child)






def search(video, game_frames_gen, video_maze_region, game_maze_region, rolling_depth = SEARCH_ROLLING_DEPTH):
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

