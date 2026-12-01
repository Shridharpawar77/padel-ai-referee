"""QA: show the frames just before and after given frame indices, to judge suspected cuts by eye.

For each index t, frames t-1 and t+1 side by side at 480x270, one row per
index, written to data/qa/<name>.jpg.

Usage:
    python scripts/qa_frame_pairs.py NAME FRAME [FRAME ...]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from padel.io.video import read_frame

REPO_ROOT = Path(__file__).resolve().parents[1]
VIDEO = REPO_ROOT / "data" / "raw" / "MO6ZyevAtdU.mp4"
TILE = (480, 270)   # width, height in pixels


def pair_row(frame: int) -> np.ndarray:
    """Frames frame-1 and frame+1 side by side, each captioned with its index."""
    tiles = []
    for index in (frame - 1, frame + 1):
        tile = cv2.resize(read_frame(VIDEO, index), TILE, interpolation=cv2.INTER_AREA)
        cv2.putText(tile, str(index), (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        tiles.append(tile)
    return np.hstack(tiles)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("name")
    parser.add_argument("frames", type=int, nargs="+")
    args = parser.parse_args()
    out = REPO_ROOT / "data" / "qa" / f"{args.name}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack([pair_row(f) for f in args.frames]))


if __name__ == "__main__":
    main()
