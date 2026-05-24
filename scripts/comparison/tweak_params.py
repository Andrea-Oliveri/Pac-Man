import pickle
import streamlit as st
import cv2
import numpy as np
import pandas as pd

img_src, img_dst = pickle.load(open("frames.pkl", "rb"))

def _make_mask(img):
    img = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    mask = ~cv2.inRange(img, (0, 0, 0), (black_thr_h, black_thr_s, black_thr_v))
    mask = cv2.medianBlur(mask, median_kernel_size)
    return mask

def _show_hist(img, colorspace):
    df = []
    for i,color in enumerate(colorspace):
        histr = cv2.calcHist([img],[i],None,[256],[0,256]).ravel()
        df.append(pd.DataFrame({"x": range(0, 256), "y": histr, "color": color}))
    df = pd.concat(df, axis = 0)
    st.line_chart(df, x = "x", y = "y", color = "color")


def _st_image_show(*img):
    stacked = np.concatenate(img, axis = 1)
    stacked = cv2.cvtColor(stacked, cv2.COLOR_BGR2RGB)
    st.image(stacked)


with st.sidebar:
    h_col, s_col, v_col = st.columns(3)
    with h_col:
        black_thr_h = st.number_input(
            label="Black Thr Hue:",
            min_value = 0,
            max_value=179,
            value=179,
            step=1,
            format="%d"
        )
    with s_col:
        black_thr_s = st.number_input(
            label="Black Thr Saturation:",
            min_value = 0,
            max_value=255,
            value=255,
            step=1,
            format="%d"
        )
    with v_col:
        black_thr_v = st.number_input(
            label="Black Thr Value:",
            min_value = 0,
            max_value=255,
            value=20,
            step=1,
            format="%d"
        )


    diff_thr = st.number_input(
        label="Diff Thr:",
        min_value = 0,
        max_value=255,
        value=50,
        step=1,
        format="%d"
    )

    median_kernel_size = st.number_input(
        label="Median Kernel Size:",
        min_value = 0,
        max_value = 30,
        value=1,
        step=2,
        format="%d"
    )

_show_hist(cv2.cvtColor(img_src, cv2.COLOR_BGR2HSV), "hsv")
_show_hist(cv2.cvtColor(img_dst, cv2.COLOR_BGR2HSV), "hsv")

_st_image_show(img_src, img_dst)

mask_src = _make_mask(img_src)
mask_dst = _make_mask(img_dst)
overlapped = np.stack((np.zeros_like(mask_src), mask_src, mask_dst), axis = -1)
mask_src = np.stack([mask_src] * 3, axis = -1)
mask_dst = np.stack([mask_dst] * 3, axis = -1)
_st_image_show(mask_src, mask_dst, overlapped)

difference = np.abs(img_src.astype(np.int32) - img_dst).mean(axis = -1).astype(np.uint8)

diff1 = difference.copy()
diff1[diff1 < diff_thr] = 0
diff1 = np.stack([diff1] * 3, axis = -1)

diff2 = difference.copy()
diff2[~overlapped.any(axis = -1)] = 0
diff2 = np.stack([diff2] * 3, axis = -1)

_st_image_show(diff1, diff2)
