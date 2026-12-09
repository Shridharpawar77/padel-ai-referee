"""A camera for every frame of a shot, interpolated between the 10-frame camera samples.

src/scripts/build_cameras.py stores one pinhole camera per court sample (every
10 frames) and flags the samples it does not trust (padel.io.derived.load_cameras
returns only the trusted ones). A flight fit needs a camera at every frame,
so here:
- between two trusted samples that are neighbours (at most SAMPLE_STEP_FRAMES
  apart), f and the camera centre are interpolated linearly and the rotation
  along the shortest arc between the two rotations;
- within HOLD_FRAMES of a trusted sample with no trusted neighbour on that
  side (the shot's ends, or next to a flagged sample), the sample is held;
- anywhere else the frame has no camera. A flagged sample therefore leaves
  its frames without a camera rather than being bridged: the view may have
  changed there (docs/day2_report.md, shot 30).

Each camera is returned as its 3x4 projection matrix P = K [R | t] (court
metres -> homogeneous image pixels at 1920x1080).
"""

from __future__ import annotations

import cv2
import numpy as np

from padel.court.camera import Camera

SAMPLE_STEP_FRAMES = 10      # build_cameras.py samples every 10 frames (session A's court sampling)
# Hold a sample for up to half a step on a side with no trusted neighbour: the
# main camera moves little in 5 frames (0.17 s), and no frame is more than 5
# frames from its nearest sample anyway.
HOLD_FRAMES = 5


def projection_matrix(camera: Camera) -> np.ndarray:
    """P = K [R | t], 3x4."""
    return camera.K @ np.column_stack([camera.R, camera.t])


def blend(a: Camera, b: Camera, s: float) -> Camera:
    """The camera a fraction s (0 to 1) of the way from a to b: linear f and centre, shortest-arc rotation."""
    relative = cv2.Rodrigues(b.R @ a.R.T)[0].ravel()
    R = cv2.Rodrigues(relative * s)[0] @ a.R
    centre = (1 - s) * a.centre_m + s * b.centre_m
    return Camera((1 - s) * a.f_px + s * b.f_px, R, -R @ centre)


def camera_at(frame: int, sample_frames: np.ndarray, cameras: list[Camera]) -> Camera | None:
    """The interpolated or held camera at one frame, or None (see the module docstring)."""
    if len(sample_frames) == 0:
        return None
    after = int(np.searchsorted(sample_frames, frame))
    if after < len(sample_frames) and sample_frames[after] == frame:
        return cameras[after]
    before = after - 1
    if 0 <= before and after < len(sample_frames) and sample_frames[after] - sample_frames[before] <= SAMPLE_STEP_FRAMES:
        s = (frame - sample_frames[before]) / (sample_frames[after] - sample_frames[before])
        return blend(cameras[before], cameras[after], float(s))
    near = [k for k in (before, after) if 0 <= k < len(sample_frames) and abs(sample_frames[k] - frame) <= HOLD_FRAMES]
    return cameras[near[0]] if near else None


def projection_matrices(frames: list[int], sample_frames: np.ndarray, cameras: list[Camera]) -> dict[int, np.ndarray]:
    """{frame: P (3x4)} for every frame that has a camera."""
    result = {}
    for frame in frames:
        camera = camera_at(frame, sample_frames, cameras)
        if camera is not None:
            result[frame] = projection_matrix(camera)
    return result
