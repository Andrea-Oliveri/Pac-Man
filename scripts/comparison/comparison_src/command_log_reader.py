import csv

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
}


class CommandLogReader:
    def __init__(self, path):
        self._presses = self._csv_to_presses(path)

    def get_command(self, frame):
        return self._presses.get(frame, None)

    @staticmethod
    def _csv_to_presses(path):
        presses = {}
        not_released = {}
        last_frame = -1

        with path.open(newline = "") as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # Parse frame number.
                frame = int(row["Frame Number"])
                if last_frame > frame:
                    raise RuntimeError(
                        f"Invalid CSV ordering: frame numbers must be strictly increasing. "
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

                # Add presses to a dict, performing sanity checks during parsing.
                if row["Action"] == _PRESSED_ACTION_CSV_STR:
                    if command in not_released:
                        raise RuntimeError(
                            f"Invalid state: command '{command}' was pressed while already pressed "
                            f"(missing release before frame {frame})."
                        )
                    elif frame in presses:
                        raise RuntimeError(
                            f"Invalid CSV: multiple actions recorded at the same frame {frame}."
                        )
                    not_released[command] = frame
                    presses[frame] = command
                elif row["Action"] == _RELEASED_ACTION_CSV_STR:
                    if command not in not_released:
                        raise RuntimeError(
                            f"Invalid release: command '{command}' was released without being pressed "
                            f"(frame {frame})."
                        )
                    elif not_released[command] == frame:
                        raise RuntimeError(
                            f"Invalid CSV: command '{command}' was released pressed and released in "
                            f"the same frame {frame}."
                        )
                    not_released.pop(command)
                else:
                    raise RuntimeError(
                        f"Invalid Action value: '{row['Action']}'. "
                        f"Expected '{_PRESSED_ACTION_CSV_STR}' or '{_RELEASED_ACTION_CSV_STR}'."
                    )

        return presses
