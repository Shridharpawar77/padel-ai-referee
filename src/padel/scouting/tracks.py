"""Court tracks of players from session A's player files, cut to live frames and smoothed.

data/derived/players/shot_<id>.jsonl has one line per frame:
{frame, players: [{track_id, slot, box, score, foot_px, foot_m, kpts}]}.
A Segment is one slot's foot points (court metres) over consecutive frames
of one shot, with no gap longer than max_gap_frames, inside live spans.

Identity: a slot (near_left...) is one person within a shot, but teams
change ends during a match, so the same slot in two shots can be two
people. Segments keep their shot id so a caller can map (shot, slot) to a
person; scouting.report says how identity was decided.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class Segment:
    """One slot's track over consecutive frames: frames (N,) and raw and smoothed court xy (N, 2), metres."""

    shot_id: int
    slot: str
    frames: np.ndarray
    xy: np.ndarray
    smooth: np.ndarray


def read_player_rows(path: Path) -> list[tuple[int, str, list[float]]]:
    """(frame, slot, foot_m) for every player with a slot and a court position."""
    rows = []
    for line in Path(path).read_text().splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        for player in entry["players"]:
            if player.get("slot") and player.get("foot_m") is not None:
                rows.append((entry["frame"], player["slot"], player["foot_m"]))
    return rows


def in_spans(frame: int, spans: list[tuple[int, int]] | None) -> bool:
    """True if the frame is inside one of the end-exclusive spans (or no spans were given)."""
    return spans is None or any(start <= frame < end for start, end in spans)


def moving_average(xy: np.ndarray, window: int) -> np.ndarray:
    """Centred moving average along axis 0 (window odd).

    The ends are padded by odd reflection (mirrored through the end point),
    which keeps a steady run steady: a shrinking window would pull the
    track's ends inwards and under-count distance on short segments.
    """
    pad = window // 2
    padded = np.pad(xy, ((pad, pad), (0, 0)), mode="reflect", reflect_type="odd")
    kernel = np.ones(window) / window
    return np.column_stack([np.convolve(padded[:, k], kernel, mode="valid") for k in range(xy.shape[1])])


def split_at_gaps(frames: np.ndarray, max_gap: int) -> list[slice]:
    """Slices of runs whose consecutive frames are at most max_gap apart."""
    breaks = np.nonzero(np.diff(frames) > max_gap)[0] + 1
    edges = [0, *breaks.tolist(), len(frames)]
    return [slice(a, b) for a, b in zip(edges[:-1], edges[1:])]


def segments_for_shot(shot_id: int, rows: list[tuple[int, str, list[float]]], spans: list[tuple[int, int]] | None,
                      smooth_window: int, max_gap: int) -> list[Segment]:
    """Segments of every slot in one shot, kept to live spans, split at gaps, smoothed."""
    segments = []
    for slot in sorted({slot for _, slot, _ in rows}):
        picked = sorted((frame, xy) for frame, s, xy in rows if s == slot and in_spans(frame, spans))
        if not picked:
            continue
        frames = np.array([frame for frame, _ in picked])
        xy = np.array([xy for _, xy in picked], dtype=float)
        for part in split_at_gaps(frames, max_gap):
            segments.append(Segment(shot_id, slot, frames[part], xy[part], moving_average(xy[part], smooth_window)))
    return segments


def jitter_m(segment: Segment) -> float:
    """Median distance (m) between raw and smoothed foot points: how much the foot point shakes."""
    return float(np.median(np.linalg.norm(segment.xy - segment.smooth, axis=1)))
