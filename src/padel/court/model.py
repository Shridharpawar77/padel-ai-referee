"""The 2D court model from configs/court.yaml and homography helpers.

Court coordinates are metres in the CLAUDE.md frame: x across the width
(0 to 10), y along the length (0 to 20), origin at the near-left corner as
seen from the main camera, net at y = 10. A homography H here always maps
image pixels (1920x1080 source frame) to court metres; its inverse maps the
court into the image.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml

COURT_CONFIG = Path(__file__).resolve().parents[3] / "configs" / "court.yaml"


@lru_cache(maxsize=1)
def load_court() -> dict:
    """Read configs/court.yaml once."""
    return yaml.safe_load(COURT_CONFIG.read_text())


def landmarks() -> dict[str, np.ndarray]:
    """Named landmarks as {name: array([x, y])} in metres."""
    return {name: np.array(xy, dtype=np.float64) for name, xy in load_court()["landmarks"].items()}


def model_lines(painted_only: bool = False) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Model lines as {name: (start, end)} in metres; optionally only the painted white lines."""
    points = landmarks()
    return {name: (points[line["from"]], points[line["to"]])
            for name, line in load_court()["lines"].items()
            if line["painted"] or not painted_only}


def apply_homography(H: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Map (N, 2) points through a 3x3 homography; returns (N, 2)."""
    points = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    mapped = np.hstack([points, np.ones((len(points), 1))]) @ H.T
    return mapped[:, :2] / mapped[:, 2:3]


def sample_segment(start: np.ndarray, end: np.ndarray, step: float) -> np.ndarray:
    """Points from start to end (inclusive) about `step` apart, shape (N, 2); same units as the inputs."""
    n = max(2, int(np.ceil(np.linalg.norm(end - start) / step)) + 1)
    t = np.linspace(0.0, 1.0, n)[:, None]
    return start + t * (end - start)


def normalise_homography(H: np.ndarray) -> np.ndarray:
    """Scale H so its bottom-right entry is 1 (a homography is only defined up to scale)."""
    return H / H[2, 2]
