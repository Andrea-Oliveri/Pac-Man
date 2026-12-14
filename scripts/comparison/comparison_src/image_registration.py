import cv2
import numpy as np

from .utils import choose_best_interpolation


class ImageRegistration:
    def __init__(self, rec_src, rec_dst, width_dst, height_dst, pad_color):
        self._matrix = cv2.getAffineTransform(
            self._get_vertices_x_y(rec_src), self._get_vertices_x_y(rec_dst)
        )
        shrinking_width, shrinking_height, _ = (
            np.sqrt(np.sum(np.pow(self._matrix, 2), axis=0)) <= 1
        )
        self._interpolation = choose_best_interpolation(
            shrinking_width, shrinking_height
        )
        self._dsize = (width_dst, height_dst)
        self._pad_color = pad_color

    def registration(self, img_src):
        return cv2.warpAffine(
            img_src,
            self._matrix,
            dsize=self._dsize,
            flags=self._interpolation,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=self._pad_color,
        )

    @staticmethod
    def _get_vertices_x_y(rec):
        return np.float32(
            [
                (rec.start.col, rec.start.row),
                (rec.start.col, rec.stop.row),
                (rec.stop.col, rec.start.row),
            ]
        )
