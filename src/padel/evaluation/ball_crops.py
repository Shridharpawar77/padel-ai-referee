"""Small image crops for looking at a ball model's worst frames.

Each crop is CROP_PX square, centred on the hand label (or on the prediction
when the ball was labelled not visible). The label is a green circle and the
prediction a red cross. A prediction outside the crop is shown as a red
arrow at the crop's edge pointing towards it.
"""

from __future__ import annotations

import cv2
import numpy as np

CROP_PX = 160
LABEL_RADIUS_PX = 8
MARKER_PX = 12
GREEN, RED, WHITE = (0, 200, 0), (0, 0, 255), (255, 255, 255)
ARROW_LENGTH_PX = 30
MONTAGE_COLUMNS = 5


def crop_origin(centre: tuple[float, float], frame_shape: tuple[int, ...], size: int = CROP_PX) -> tuple[int, int]:
    """Top-left (x0, y0) of a size x size window around `centre`, kept inside the frame."""
    height, width = frame_shape[:2]
    x0 = int(round(centre[0])) - size // 2
    y0 = int(round(centre[1])) - size // 2
    return min(max(x0, 0), width - size), min(max(y0, 0), height - size)


def ball_crop(frame: np.ndarray, label_xy: tuple[float, float] | None,
              pred_xy: tuple[float, float] | None, caption: str) -> np.ndarray:
    """A CROP_PX crop of `frame` (BGR) with the label in green and the prediction in red.

    label_xy and pred_xy are source pixels or None. At least one must be given.
    """
    centre = label_xy if label_xy is not None else pred_xy
    x0, y0 = crop_origin(centre, frame.shape)
    crop = frame[y0:y0 + CROP_PX, x0:x0 + CROP_PX].copy()
    if label_xy is not None:
        cv2.circle(crop, (round(label_xy[0] - x0), round(label_xy[1] - y0)), LABEL_RADIUS_PX, GREEN, 1, cv2.LINE_AA)
    if pred_xy is not None:
        draw_prediction(crop, (pred_xy[0] - x0, pred_xy[1] - y0))
    cv2.putText(crop, caption, (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, WHITE, 1, cv2.LINE_AA)
    return crop


def draw_prediction(crop: np.ndarray, xy: tuple[float, float]) -> None:
    """A red cross at xy (crop pixels), or an arrow at the edge if xy is outside the crop."""
    size = crop.shape[0]
    if 0 <= xy[0] < size and 0 <= xy[1] < size:
        cv2.drawMarker(crop, (round(xy[0]), round(xy[1])), RED, cv2.MARKER_CROSS, MARKER_PX, 1)
        return
    centre = np.array([size / 2, size / 2])
    direction = np.array(xy) - centre
    direction /= np.linalg.norm(direction)
    tip = centre + direction * (size / 2 - 4)
    tail = tip - direction * ARROW_LENGTH_PX
    cv2.arrowedLine(crop, tuple(np.round(tail).astype(int)), tuple(np.round(tip).astype(int)), RED, 1, cv2.LINE_AA)


def montage(crops: list[np.ndarray], columns: int = MONTAGE_COLUMNS) -> np.ndarray:
    """Tile equal-size crops into rows of `columns`, padding the last row with black."""
    blank = np.zeros_like(crops[0])
    padded = crops + [blank] * (-len(crops) % columns)
    rows = [np.hstack(padded[i:i + columns]) for i in range(0, len(padded), columns)]
    return np.vstack(rows)
