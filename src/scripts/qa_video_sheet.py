"""QA: tile evenly spaced frames of a QA video into one image, to look at it as a still.

Writes data/qa/<video name>_sheet.jpg with 6 frames at 640x360 in 2 rows.

Usage:
    python src/scripts/qa_video_sheet.py data/qa/ball_s1.mp4
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

TILE = (640, 360)
N_FRAMES = 6
COLUMNS = 3


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    args = parser.parse_args()
    capture = cv2.VideoCapture(str(args.video))
    count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    tiles = []
    for index in np.linspace(0, count - 1, N_FRAMES).round().astype(int):
        capture.set(cv2.CAP_PROP_POS_FRAMES, int(index))
        ok, frame = capture.read()
        tiles.append(cv2.resize(frame, TILE, interpolation=cv2.INTER_AREA))
    rows = [np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)]
    cv2.imwrite(str(args.video.with_name(args.video.stem + "_sheet.jpg")), np.vstack(rows))


if __name__ == "__main__":
    main()
