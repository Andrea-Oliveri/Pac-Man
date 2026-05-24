import abc

from tqdm import tqdm

from .constants import Region, Position
from .utils import resize_image


class AbstractFrameGenerator(abc.ABC):

    def __init__(self, frames_start = 0, frames_step = 1, frames_number = None, viewport = None, scale_factors = None, progress_bar = False):
        self._frame_to_grab = _FramesToGrab(frames_start, frames_step, frames_number, self._get_frames_count())
        self._progress_bar_kwargs = dict(
            ascii = True,
            leave = False,
            smoothing = 0,
            disable = not (progress_bar is True or isinstance(progress_bar, str)),
            desc = progress_bar if isinstance(progress_bar, str) else None
        )
        self._viewport = None
        self._scale_factors = None
        self._set_viewport(viewport)
        self._set_scale_factors(scale_factors)

    def __iter__(self):
        with self._make_stream():
            current_frame = -1

            with tqdm(total = self._frame_to_grab.len(), **self._progress_bar_kwargs) as pbar:
                while True:
                    current_frame += 1
                    to_grab = current_frame in self._frame_to_grab

                    if to_grab:
                        grabbed, frame = self._read_frame()
                    else:
                        grabbed = self._grab_frame()

                    if not grabbed:
                        break
                    elif self._frame_to_grab.after_last(current_frame):
                        break
                    elif not to_grab:
                        continue

                    pbar.update()
                    if self._viewport is not None:
                        frame = frame[self._viewport.start.row:self._viewport.stop.row, self._viewport.start.col:self._viewport.stop.col]
                    if self._scale_factors is not None:
                        frame = resize_image(frame, **self._scale_factors)

                    yield frame

    def _set_viewport(self, viewport):
        height, width = self._get_original_frame_height_width()
        frame_region = Region(start = Position(row = 0, col = 0), height = height, width = width)

        if viewport is None:
            self._viewport = frame_region
            return
        if not isinstance(viewport, Region):
            raise TypeError(f"viewport argument must be of type Region. Got {type(viewport)} instead.")
        if viewport not in frame_region:
            raise RuntimeError(f"viewport falls outside of frame: viewport={viewport} and frame={frame_region}")
        self._viewport = viewport

    def _set_scale_factors(self, scale_factors):
        dict_keys = {"scale_width", "scale_height"}
        if scale_factors is None:
            self._scale_factors = None
            return
        elif not isinstance(scale_factors, dict) or scale_factors.keys() != dict_keys or any(not isinstance(e, (int, float)) for e in scale_factors.values()):
            raise ValueError("scale_factors is expected to be a dictionary of form dict({}=number, {}=number). Instead got {}.".format(*dict_keys, scale_factors))
        self._scale_factors = scale_factors

    @abc.abstractmethod
    def _make_stream(self):
        raise NotImplementedError

    @abc.abstractmethod
    def _get_original_frame_height_width(self):
        raise NotImplementedError

    @abc.abstractmethod
    def _get_fps(self):
        raise NotImplementedError

    @abc.abstractmethod
    def _get_frames_count(self):
        raise NotImplementedError

    @abc.abstractmethod
    def _read_frame(self):
        raise NotImplementedError

    @abc.abstractmethod
    def _grab_frame(self):
        raise NotImplementedError

    viewport = property(lambda self: self._viewport, _set_viewport)
    scale_factors = property(lambda self: self._scale_factors, _set_scale_factors)


class _FramesToGrab:
    def __init__(self, start, step, number, stop):
        self._check_int_with_range(start, "start", "non-negative")
        self._check_int_with_range(step, "step", "strictly positive")
        self._check_int_with_range(number, "number", "non-negative", none_allowed = True)
        self._check_int_with_range(stop, "stop", "non-negative", none_allowed = True)

        self._start = start
        self._step = step
        self._last, self._len = self._calculate_last_and_len(start, step, number, stop)

    @staticmethod
    def _check_int_with_range(val, name, range, none_allowed = False):
        def _check_range(val, range):
            if range == "non-negative":
                return val >= 0
            elif range == "strictly positive":
                return val > 0
            else:
                raise ValueError(f"unsupported range: {range}")

        if none_allowed and val is None:
            return

        if isinstance(val, bool) or not isinstance(val, int) or not _check_range(val, range):
            raise ValueError(f"parameter '{name}' must be a {range} integer. Got: {val}.")

    @staticmethod
    def _calculate_last_and_len(start, step, number, stop):

        # Unbounded sequence.
        if number is None and stop is None:
            return None, None

        # Empty sequence.
        if number == 0:
            return None, 0

        # End before start.
        if stop is not None and stop <= start:
            return None, 0

        # Normal path from now on.
        max_count = (
            None if stop is None else
            (stop - 1 - start) // step + 1
        )

        count = (
            max_count if number is None else
            number if max_count is None else
            min(number, max_count)
        )

        return (
            start + (count - 1) * step,
            count,
        )

    def len(self):
        return self._len

    def after_last(self, n):
        self._check_int_with_range(n, "n", "non-negative")
        return self._last is not None and n > self._last

    def __contains__(self, n):
        self._check_int_with_range(n, "n", "non-negative")

        if self._len == 0 or n < self._start or self.after_last(n):
            return False

        return (n - self._start) % self._step == 0
