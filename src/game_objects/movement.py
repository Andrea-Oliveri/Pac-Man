from src.constants import MOVEMENT_PATTERN_BIT_INDEX


class MovementPattern:
    def __init__(self, value):
        self._pattern = value

    def step(self):
        # The bit is readbefore the movement pattern is rotated.
        move = bool(self._pattern & (1 << MOVEMENT_PATTERN_BIT_INDEX))
        self._pattern = ((self._pattern << 1) | (self._pattern >> 31)) & 0xFFFFFFFF
        return move
