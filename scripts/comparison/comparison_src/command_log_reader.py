import csv
from collections import namedtuple

from .constants import Commands

_PRESSED_ACTION_CSV_STR = "pressed"
_RELEASED_ACTION_CSV_STR = "released"
_ACTION_TO_COMMAND = {
    "P1 Up": Commands.UP,
    "P1 Down": Commands.DOWN,
    "P1 Left": Commands.LEFT,
    "P1 Right": Commands.RIGHT,
    "Coin 1": None,
    "1 Player Start": None,
    "2 Players Start": None,
    "Service 1": None,
}

_PressRange = namedtuple("_PressRange", ["command", "start", "end"])


class CommandLogReader:
    def __init__(self, path):
        self._presses = self._csv_to_presses(path)

    def get_command(self, frame_idx):
        for e in self._presses:
            if e.start <= frame_idx < e.end:
                return e.command
        return None

    @staticmethod
    def _csv_to_presses(path):
        presses = []
        active = {}
        last_frame = -1

        with path.open(newline="") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # Parse frame number.
                frame = int(row["Frame Number"])
                if last_frame > frame:
                    raise RuntimeError(
                        "Invalid CSV ordering: frame numbers must be strictly "
                        "increasing. "
                        f"Got frame {frame} after {last_frame}."
                    )
                last_frame = frame

                # Parse command.
                command = row["Command"]
                try:
                    command = _ACTION_TO_COMMAND[command]
                except KeyError as e:
                    raise KeyError(
                        f"Unrecognized command: '{command}'. "
                        f"Expected one of {list(_ACTION_TO_COMMAND.keys())}."
                    ) from e

                # Ignore if useless command.
                if command is None:
                    continue

                # Add presses to list, performing sanity checks during parsing.
                if row["Action"] == _PRESSED_ACTION_CSV_STR:
                    if command in active:
                        raise RuntimeError(
                            f"Invalid state: command '{command}' was pressed while "
                            "already pressed "
                            f"(missing release before frame {frame})."
                        )
                    active[command] = frame
                elif row["Action"] == _RELEASED_ACTION_CSV_STR:
                    if command not in active:
                        raise RuntimeError(
                            f"Invalid release: command '{command}' was released "
                            "without being pressed "
                            f"(frame {frame})."
                        )

                    start = active.pop(command)

                    if start == frame:
                        raise RuntimeError(
                            f"Invalid CSV: command '{command}' was released pressed "
                            "and released in "
                            f"the same frame {frame}."
                        )

                    presses.append(_PressRange(command=command, start=start, end=frame))
                else:
                    raise RuntimeError(
                        f"Invalid Action value: '{row['Action']}'. "
                        f"Expected '{_PRESSED_ACTION_CSV_STR}' or "
                        f"'{_RELEASED_ACTION_CSV_STR}'."
                    )

        # Sanity checks: no unclosed presses.
        if active:
            raise RuntimeError(
                f"Unreleased commands at end of file: {list(active.items())}"
            )

        # Sanity check: no overlaps.
        presses = sorted(presses, key=lambda e: (e.start, e.end))

        last_end = -1
        last_cmd = None

        for e in presses:
            if e.start < last_end:
                raise RuntimeError(
                    "Overlapping ranges detected: "
                    f"'{last_cmd.name}' and '{e.command.name}' overlap "
                    f"(prev_end={last_end}, next_start={e.start})."
                )

            last_end = e.end
            last_cmd = e.command

        return presses
