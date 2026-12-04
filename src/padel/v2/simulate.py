"""A simulated rally for testing the version 2 solver (session I): a known 3D path through known contacts, seen
through a camera with pixel noise and a stretch the tracker lost. Not used by the pipeline.

The path between two contacts is padel.viz.side_view.arc_between: gravity and drag (padel.ball.flight's model),
launched so it meets the next contact on time. Court metres, clip frames, source pixels.
"""

from __future__ import annotations

import numpy as np

from padel.ball.flight import project
from padel.v2.rally_fit import Knot, Observations
from padel.viz.side_view import BALL_RADIUS_M, arc_between

# A plausible padel rally: a serve from the near right to the far left box, the far player's return as a lob to
# the near court, a drive to the far court that comes off the far back glass, and the far player's last hit.
# (clip frame, kind, position m); the ball's centre is one radius up at the floor and in from the glass.
DEMO_RALLY = [
    (0, "free", (6.5, 1.0, 0.9)),
    (30, "floor", (3.0, 14.5, BALL_RADIUS_M)),
    (50, "free", (2.5, 18.5, 1.1)),
    (95, "floor", (7.0, 4.0, BALL_RADIUS_M)),
    (115, "free", (6.5, 1.5, 0.8)),
    (140, "floor", (5.0, 15.0, BALL_RADIUS_M)),
    (160, "far_back", (5.8, 20.0 - BALL_RADIUS_M, 1.4)),
    (180, "free", (4.0, 17.0, 1.0)),
    (205, "free", (5.0, 9.0, 1.6)),
]


def rally_path(rally: list[tuple], fps: float) -> tuple[list[Knot], np.ndarray, np.ndarray]:
    """The knots, and (F,) frames with (F, 3) positions (m) of the whole simulated path, one per frame."""
    knots = [Knot(frame, kind) for frame, kind, _ in rally]
    pieces = [np.asarray(rally[0][2], dtype=float)[None]]
    for (f0, _, p0), (f1, _, p1) in zip(rally, rally[1:]):
        pieces.append(arc_between(p0, p1, f1 - f0, fps)[1:])
    frames = np.arange(rally[0][0], rally[-1][0] + 1)
    return knots, frames, np.vstack(pieces)


def observe(frames: np.ndarray, positions: np.ndarray, P: np.ndarray, fps: float, noise_px: float,
            lost: tuple[int, int], seed: int = 0) -> Observations:
    """What a tracker would see: each frame's projection through camera P (3x4) with Gaussian noise (px), except
    the frames in `lost` [first, last] (a stretch the track lost)."""
    rng = np.random.default_rng(seed)
    keep = (frames < lost[0]) | (frames > lost[1])
    cams = np.repeat(P[None], keep.sum(), axis=0)
    pixels = project(cams, positions[keep]) + rng.normal(0.0, noise_px, (keep.sum(), 2))
    return Observations(frames[keep], pixels, cams, fps)


def look_at_camera(eye_m, target_m, f_px: float, size_px=(1920, 1080)) -> np.ndarray:
    """A 3x4 pinhole camera (square pixels, principal point at the centre) at eye_m looking at target_m, z up."""
    eye, target = np.asarray(eye_m, dtype=float), np.asarray(target_m, dtype=float)
    forward = (target - eye) / np.linalg.norm(target - eye)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    R = np.vstack([right, down, forward])
    K = np.array([[f_px, 0.0, size_px[0] / 2], [0.0, f_px, size_px[1] / 2], [0.0, 0.0, 1.0]])
    return K @ np.hstack([R, (-R @ eye)[:, None]])
