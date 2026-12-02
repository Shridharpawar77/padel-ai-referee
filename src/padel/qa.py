"""Small drawing helpers shared by the QA scripts (crops, captions, montages).

All inputs are BGR images; positions are source pixels unless a scale is given.
"""

from __future__ import annotations

import numpy as np
import cv2

from padel.io.derived import load_shots
from padel.splits import split_for_span

QA_SIZE = (1280, 720)        # QA videos and images: 720p
QA_SCALE = QA_SIZE[0] / 1920
WHITE, GREEN, RED, YELLOW, CYAN, MAGENTA, ORANGE = ((255, 255, 255), (0, 220, 0), (0, 0, 255), (0, 255, 255),
                                                    (255, 255, 0), (255, 0, 255), (0, 165, 255))


def to_qa(point_px) -> tuple[int, int]:
    """A source-pixel point in 720p QA coordinates."""
    return int(round(point_px[0] * QA_SCALE)), int(round(point_px[1] * QA_SCALE))


def caption(image: np.ndarray, text: str, origin: tuple[int, int] = (10, 24), scale: float = 0.6) -> None:
    """White text with a black outline, readable on any background."""
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(image, text, origin, cv2.FONT_HERSHEY_SIMPLEX, scale, WHITE, 1, cv2.LINE_AA)


def crop(frame: np.ndarray, centre_px, size: int) -> np.ndarray:
    """A size x size crop centred on a source pixel, padded with black at the frame edge."""
    half = size // 2
    padded = cv2.copyMakeBorder(frame, half, half, half, half, cv2.BORDER_CONSTANT)
    x, y = int(round(centre_px[0])), int(round(centre_px[1]))
    return padded[y:y + size, x:x + size].copy()


def montage(tiles: list[np.ndarray], columns: int) -> np.ndarray:
    """Tiles of one size in a grid, row by row; empty cells are black."""
    rows = -(-len(tiles) // columns)
    h, w = tiles[0].shape[:2]
    sheet = np.zeros((rows * h, columns * w, 3), dtype=np.uint8)
    for i, tile in enumerate(tiles):
        r, c = divmod(i, columns)
        sheet[r * h:(r + 1) * h, c * w:(c + 1) * w] = tile
    return sheet


def longest_dev_shots(shot_ids: list[int], count: int) -> list[int]:
    """The `count` longest of the given shots that sit inside one dev block (a fixed rule, no cherry-picking)."""
    shots = load_shots()
    dev = [s for s in shot_ids if split_for_span(shots[s]["start_frame"], shots[s]["end_frame"]) == "dev"]
    return sorted(sorted(dev, key=lambda s: shots[s]["start_frame"] - shots[s]["end_frame"])[:count])
