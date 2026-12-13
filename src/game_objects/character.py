# -*- coding: utf-8 -*-

from abc import ABC
from math import floor

from src.directions import Vector2
from src.constants import (MAZE_TILES_COLS,
                           PIXEL_SIZE,
                           WARP_TUNNEL_TELEPORT_MARGIN)


class Character(ABC):

    def __init__(self, position, direction):
        self._position  = position
        self._direction = direction

    def tile_position(self):
        # The original game's reversed X axis assigns boundary pixels to the left tile.
        return self._position + Vector2.LEFT * PIXEL_SIZE


    def _update_position_one_pixel(self, maze, collide_with_door = True):
        
        # Find coordinate along which we are travelling.
        match self._direction:
            case Vector2.LEFT | Vector2.RIGHT:
                coord_changing = 'x'
            case Vector2.UP   | Vector2.DOWN:
                coord_changing = 'y'

        # Calculate new position and check if movement will cause a collision. If so, clip instead of moving into wall.
        new_position = self._position + self._direction * PIXEL_SIZE
        is_stuck = True

        collision_point = new_position + (self._direction * 0.500000000001)
        
        if maze.tile_is_not_walkable(new_position, collide_with_door):
            new_position += self._direction * (-0.5)
        elif maze.tile_is_not_walkable(collision_point, collide_with_door):
            setattr(new_position, coord_changing, floor(getattr(new_position, coord_changing)) + 0.5)
        else:
            is_stuck = False

        # Perform warping if needed.
        if maze.tile_is_warp_tunnel(new_position):
            right_warp_edge = MAZE_TILES_COLS + WARP_TUNNEL_TELEPORT_MARGIN
            left_warp_edge  = -WARP_TUNNEL_TELEPORT_MARGIN

            if new_position.x > right_warp_edge:
                offset = new_position.x - right_warp_edge
                new_position.x = left_warp_edge + offset
            elif new_position.x <= left_warp_edge:
                offset = left_warp_edge - new_position.x
                new_position.x = right_warp_edge - offset

        # Calculate if at new position we are at a tile center or edge.
        offset_in_tile = getattr(new_position, coord_changing) % 1
        is_at_tile_center = offset_in_tile == 0.5
        is_at_tile_edge   = offset_in_tile == 0.0
        
        # Set new position.
        self._position = new_position

        return is_stuck, is_at_tile_center, is_at_tile_edge
