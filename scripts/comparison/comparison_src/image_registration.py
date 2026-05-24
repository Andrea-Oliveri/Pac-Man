import cv2
import numpy as np

from .utils import choose_best_interpolation


class ImageRegistration:
    def __init__(self):
        self._matrix = None
        self._interpolation = None

    def setup(self, rec_src, rec_dst):
        self._matrix = cv2.getAffineTransform(
            self._get_vertices_x_y(rec_src),
            self._get_vertices_x_y(rec_dst)
        )
        shrinking_width, shrinking_height, _ = np.sqrt(np.sum(np.pow(self._matrix, 2), axis = 0)) <= 1
        self._interpolation = choose_best_interpolation(shrinking_width, shrinking_height)
        return self

    def registration(self, img_src, img_dst, pad_color):
        dst_height, dst_width, _ = img_dst.shape
        registered = cv2.warpAffine(
            img_src,
            self._matrix,
            dsize = (dst_width, dst_height),
            flags = self._interpolation,
            borderMode = cv2.BORDER_CONSTANT,
            borderValue = pad_color
        )
        return registered, img_dst

    @staticmethod
    def _get_vertices_x_y(rec):
        return np.float32([
            (rec.start.col, rec.start.row),
            (rec.start.col, rec.stop.row),
            (rec.stop.col, rec.start.row),
        ])
