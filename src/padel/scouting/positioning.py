"""Positioning: where a player stands (heatmap, net vs back of the court) and how far from the partner.

All inputs are smoothed court tracks (padel.scouting.tracks.Segment) in
metres; times are seconds of tracked live play.
"""

from __future__ import annotations

import numpy as np

from padel.events.in_out import COURT_LENGTH_M, COURT_WIDTH_M, NET_Y_M
from padel.scouting.tracks import Segment


def heatmap_seconds(segments: list[Segment], cell_m: float, fps: float) -> np.ndarray:
    """Seconds spent in each cell of a grid over the court: shape (length / cell, width / cell), row 0 at y = 0."""
    x_edges = np.arange(0.0, COURT_WIDTH_M + cell_m / 2, cell_m)
    y_edges = np.arange(0.0, COURT_LENGTH_M + cell_m / 2, cell_m)
    grid = np.zeros((len(y_edges) - 1, len(x_edges) - 1))
    for segment in segments:
        counts, _, _ = np.histogram2d(segment.smooth[:, 1], segment.smooth[:, 0], bins=(y_edges, x_edges))
        grid += counts
    return grid / fps


def zone_seconds(segments: list[Segment], net_zone_max_m: float, back_zone_min_m: float, fps: float) -> dict:
    """Seconds in the net zone, the transition zone and the back zone (distance from the net)."""
    distance = np.concatenate([np.abs(s.smooth[:, 1] - NET_Y_M) for s in segments]) if segments else np.zeros(0)
    net = int((distance <= net_zone_max_m).sum())
    back = int((distance >= back_zone_min_m).sum())
    return {"net": net / fps, "transition": (len(distance) - net - back) / fps, "back": back / fps}


def partner_distance_m(segments_a: list[Segment], segments_b: list[Segment]) -> tuple[float | None, int]:
    """Mean distance between two partners over frames where both are tracked in the same shot, and how many frames."""
    distances = []
    for a in segments_a:
        for b in (s for s in segments_b if s.shot_id == a.shot_id):
            shared, index_a, index_b = np.intersect1d(a.frames, b.frames, return_indices=True)
            if len(shared):
                distances.append(np.linalg.norm(a.smooth[index_a] - b.smooth[index_b], axis=1))
    if not distances:
        return None, 0
    all_distances = np.concatenate(distances)
    return float(all_distances.mean()), len(all_distances)
