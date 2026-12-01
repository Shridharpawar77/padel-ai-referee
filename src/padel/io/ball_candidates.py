"""Ball candidate CSVs: data/derived/ball/<model>/shot_<id>.csv (shared data contract).

Columns frame,rank,x,y,score: up to 3 heatmap peaks per frame, rank 1 the
strongest, only peaks with score >= 0.05. frame is the 0-based source frame,
x and y are source pixels (1920x1080). A frame with no peak has no rows.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path

COLUMNS = ["frame", "rank", "x", "y", "score"]


def candidate_rows(frame: int, peaks: list[tuple[float, float, float]]) -> list[dict]:
    """Rows for one frame from (x, y, score) peaks already sorted strongest first."""
    return [{"frame": frame, "rank": rank, "x": round(x, 2), "y": round(y, 2), "score": round(score, 4)}
            for rank, (x, y, score) in enumerate(peaks, start=1)]


def write_candidates(path: Path, rows: list[dict]) -> None:
    """Write a candidate CSV atomically (temporary file, then rename).

    A shot's CSV exists only once the whole shot is done, which is what lets
    the run scripts skip finished shots when they are restarted.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".csv.tmp")
    with temporary.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(temporary, path)


def read_candidates(path: Path) -> dict[int, list[tuple[float, float, float]]]:
    """Read a candidate CSV into {frame: [(x, y, score), ...]} ordered by rank."""
    by_frame: dict[int, list[tuple[int, float, float, float]]] = {}
    with Path(path).open(newline="") as f:
        for row in csv.DictReader(f):
            by_frame.setdefault(int(row["frame"]), []).append(
                (int(row["rank"]), float(row["x"]), float(row["y"]), float(row["score"])))
    return {frame: [(x, y, s) for _, x, y, s in sorted(rows)] for frame, rows in by_frame.items()}
