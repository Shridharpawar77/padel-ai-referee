"""Movement: distance, sprints, accelerations and lateral vs forward load, from smoothed court tracks.

Speeds use the real frame gaps inside a segment (a segment may skip up to
max_gap_frames), and nothing is computed across segments, so a camera cut
never counts as a run.
"""

from __future__ import annotations

import numpy as np

from padel.scouting.tracks import Segment


def velocities(segment: Segment, fps: float) -> np.ndarray:
    """(N - 1, 2) velocity in m/s between consecutive samples of the smoothed track."""
    seconds = np.diff(segment.frames)[:, None] / fps
    return np.diff(segment.smooth, axis=0) / seconds


def count_episodes(above: np.ndarray, min_length: int) -> int:
    """Runs of True at least min_length long."""
    count, run = 0, 0
    for flag in above:
        run = run + 1 if flag else 0
        if run == min_length:
            count += 1
    return count


def movement_totals(segments: list[Segment], fps: float, cfg: dict) -> dict:
    """Distance (m), tracked and elapsed seconds, sprints, accelerations, and distance along x and y.

    `seconds` counts frames seen (N / fps); `elapsed_s` is the time the
    distance was covered in ((last - first frame) / fps), the right divisor for rates.
    """
    totals = {"distance_m": 0.0, "seconds": 0.0, "elapsed_s": 0.0, "sprints": 0, "accelerations": 0,
              "x_m": 0.0, "y_m": 0.0}
    for segment in segments:
        totals["seconds"] += len(segment.frames) / fps
        totals["elapsed_s"] += (segment.frames[-1] - segment.frames[0]) / fps
        if len(segment.frames) < 2:
            continue
        steps = np.diff(segment.smooth, axis=0)
        totals["distance_m"] += float(np.linalg.norm(steps, axis=1).sum())
        totals["x_m"] += float(np.abs(steps[:, 0]).sum())
        totals["y_m"] += float(np.abs(steps[:, 1]).sum())
        velocity = velocities(segment, fps)
        speed = np.linalg.norm(velocity, axis=1)
        totals["sprints"] += count_episodes(speed > cfg["sprint_speed_mps"], cfg["sprint_min_frames"])
        if len(speed) >= 2:
            acceleration = np.abs(np.diff(speed)) / (np.diff(segment.frames[1:]) / fps)
            totals["accelerations"] += count_episodes(acceleration > cfg["accel_threshold_mps2"], cfg["accel_min_frames"])
    return totals


def movement_metrics(segments: list[Segment], fps: float, cfg: dict) -> dict:
    """Per minute of tracked live play: distance, sprints, accelerations; and the lateral (x) share of distance."""
    totals = movement_totals(segments, fps, cfg)
    minutes = totals["elapsed_s"] / 60
    along = totals["x_m"] + totals["y_m"]
    return {
        "tracked_seconds": totals["seconds"],
        "distance_m_per_min": totals["distance_m"] / minutes if minutes else None,
        "sprints_per_min": totals["sprints"] / minutes if minutes else None,
        "accelerations_per_min": totals["accelerations"] / minutes if minutes else None,
        "lateral_share": totals["x_m"] / along if along else None,
    }
