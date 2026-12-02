"""Ball track CSVs: data/derived/events/ball_tracks/<model>/shot_NNN.csv.

One row per frame of the shot: frame, visible (0 or 1), x, y (source px,
1920x1080), score (the chosen heatmap peak; empty when interpolated or no
ball), source ("detected", "interpolated", "flight" in the flight stage's
tracks, or empty when no ball).
"""

from __future__ import annotations

import csv
import os
from pathlib import Path

import numpy as np

COLUMNS = ["frame", "visible", "x", "y", "score", "source"]


def write_track(path: Path, rows: list[dict]) -> None:
    """Write a track CSV atomically (temporary file, then rename); None becomes an empty cell."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".csv.tmp")
    with temporary.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows({k: ("" if row[k] is None else row[k]) for k in COLUMNS} for row in rows)
    os.replace(temporary, path)


def read_track(path: Path) -> dict[str, np.ndarray]:
    """Arrays over the shot's frames: frame (int), xy (N, 2; NaN = no ball), score (NaN if none),
    interpolated (bool: filled in, by C2's straight line or, in the flight stage's
    tracks, by a fitted flight; not a detection) and source (str)."""
    with Path(path).open(newline="") as f:
        rows = list(csv.DictReader(f))
    visible = [row["visible"] == "1" for row in rows]
    return {
        "frame": np.array([int(row["frame"]) for row in rows], dtype=int),
        "xy": np.array([[float(row["x"]), float(row["y"])] if v else [np.nan, np.nan]
                        for row, v in zip(rows, visible)], dtype=float).reshape(-1, 2),
        "score": np.array([float(row["score"]) if row["score"] else np.nan for row in rows]),
        "interpolated": np.array([row["source"] in ("interpolated", "flight") for row in rows], dtype=bool),
        "source": np.array([row["source"] for row in rows], dtype=object),
    }
