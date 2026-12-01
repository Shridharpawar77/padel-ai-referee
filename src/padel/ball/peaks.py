"""Ball candidates from a heatmap: the strongest local maxima, refined to sub-pixel.

Both ball models (WASB and TrackNetV3) output one heatmap per frame at
512x288, with values from 0 to 1 after the sigmoid. Instead of each model's
own single-ball rule, we keep up to 3 candidates per frame, so the
trajectory step can choose between them with physics later (shared data
contract: data/derived/ball/<model>/shot_<id>.csv).
"""

from __future__ import annotations

import cv2
import numpy as np

PEAK_MIN_SCORE = 0.05    # contract: keep only peaks whose heatmap value is at least 0.05
MAX_PEAKS = 3            # contract: up to 3 candidates per frame
# Heatmap pixels. The ball blob is about 3 to 6 px wide at 512x288, so two
# maxima closer than this are the same blob (or a flat top of one blob).
SAME_BLOB_RADIUS_PX = 4
CENTROID_RADIUS_PX = 2   # heatmap px; half-width of the window for the weighted centroid


def local_maxima(heatmap: np.ndarray) -> list[tuple[int, int, float]]:
    """All pixels at least PEAK_MIN_SCORE that equal the max of their 3x3 neighbourhood, strongest first.

    Returns (x, y, value) in heatmap pixels. Ties keep row-major order.
    """
    dilated = cv2.dilate(heatmap, np.ones((3, 3), np.uint8))
    ys, xs = np.nonzero((heatmap >= dilated) & (heatmap >= PEAK_MIN_SCORE))
    values = heatmap[ys, xs]
    order = np.argsort(-values, kind="stable")
    return [(int(xs[i]), int(ys[i]), float(values[i])) for i in order]


def suppress_same_blob(maxima: list[tuple[int, int, float]]) -> list[tuple[int, int, float]]:
    """Keep the strongest maximum of each blob: drop any within SAME_BLOB_RADIUS_PX of a kept one."""
    kept = []
    for x, y, value in maxima:
        if all((x - kx) ** 2 + (y - ky) ** 2 > SAME_BLOB_RADIUS_PX ** 2 for kx, ky, _ in kept):
            kept.append((x, y, value))
            if len(kept) == MAX_PEAKS:
                break
    return kept


def weighted_centroid(heatmap: np.ndarray, x: int, y: int) -> tuple[float, float]:
    """Heatmap-weighted mean position in a small window around (x, y), in heatmap pixels."""
    h, w = heatmap.shape
    x0, x1 = max(0, x - CENTROID_RADIUS_PX), min(w, x + CENTROID_RADIUS_PX + 1)
    y0, y1 = max(0, y - CENTROID_RADIUS_PX), min(h, y + CENTROID_RADIUS_PX + 1)
    window = heatmap[y0:y1, x0:x1].astype(np.float64)
    grid_y, grid_x = np.mgrid[y0:y1, x0:x1]
    total = window.sum()
    return float((window * grid_x).sum() / total), float((window * grid_y).sum() / total)


def heatmap_peaks(heatmap: np.ndarray) -> list[tuple[float, float, float]]:
    """Up to MAX_PEAKS candidates (x, y, score), strongest first, x and y in heatmap pixels.

    score is the heatmap value at the peak pixel (0 to 1); x and y are the
    weighted centroid around it. Callers map x and y to source pixels with
    their model's own resize convention.
    """
    peaks = []
    for x, y, value in suppress_same_blob(local_maxima(heatmap)):
        cx, cy = weighted_centroid(heatmap, x, y)
        peaks.append((cx, cy, value))
    return peaks
