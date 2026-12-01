"""Read and write hand-labelled ball positions (labels/dev/*.json, labels/eval/*.json).

One JSON file holds the labels for one video:

    {
      "video": "data/raw/MO6ZyevAtdU.mp4",
      "frame_size": [1920, 1080],          # width, height in pixels
      "fps": "30000/1001",
      "stretches": [{"name": "...", "first_frame": 0, "last_frame": 119, "step": 3}],
      "labels": [
        {"frame": 0, "visible": true, "x": 812.5, "y": 403.0},
        {"frame": 3, "visible": false}
      ]
    }

Frames are 0-based source frame indices. x and y are the ball centre in
source pixels and are present only when the ball is visible.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def load_ball_labels(path: Path) -> dict:
    """Read a ball-label JSON file and return it as a dict."""
    with Path(path).open() as f:
        return json.load(f)


def save_ball_labels(path: Path, data: dict) -> None:
    """Write a ball-label JSON file, sorted by frame.

    Writes to a temporary file first and then renames it, so a crash while
    labelling never leaves a half-written file behind.
    """
    data["labels"] = sorted(data["labels"], key=lambda label: label["frame"])
    path = Path(path)
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    os.replace(temporary, path)
