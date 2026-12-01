"""Read ball prediction CSVs, the one format every ball model's output is scored in.

Columns: Frame (0-based source frame index), Visibility (1 = a ball was
predicted), X, Y (ball centre in source pixels; ignored when Visibility is 0).
Other columns are ignored. TrackNetV3's predict.py writes these columns, but
counts Frame from the start of the clip it was given.
"""

from __future__ import annotations

import csv
from pathlib import Path


def read_ball_predictions(path: Path) -> dict[int, dict]:
    """Read a prediction CSV into {frame: {"visible", "x", "y"}}; frames must be unique."""
    predictions: dict[int, dict] = {}
    with Path(path).open(newline="") as f:
        for row in csv.DictReader(f):
            frame = int(row["Frame"])
            if frame in predictions:
                raise ValueError(f"{path}: frame {frame} appears twice")
            predictions[frame] = {"visible": int(row["Visibility"]) == 1,
                                  "x": float(row["X"]), "y": float(row["Y"])}
    return predictions
