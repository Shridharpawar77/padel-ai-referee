"""The whole-rally fit (version 2 preview) on the page's side view and 3D view (session K2). Display only, not scored.

Reads one clip's fit (data/demo_v2/<clip>.json, written by src/scripts/v2_demo_fit.py with session I's solver,
unchanged) and keeps, per flight, its path (m, one point per clip frame), the side view's failed physics checks
(padel.viz.side_view, stored with the fit), its reprojection RMS (px) and whether the page draws it: every check
passed and the RMS within RMS_BOUND_PX. A flight over the bound fails the check "off the detections". The knots the
fit placed itself (a sharp turn of the track, or a contact it inserted; not a logged contact) are kept as "turns".

The RMS is each detection's distance to the path projected through its frame's camera, with the solver's
quarter-frame tolerance (padel.ball.flight.path_residuals), so a stored path gives the solver's own number; dev
32's stored fit (session I) has no RMS, so it is computed here, the same way, for every clip.

Session K3: where the fit draws nothing (a failed or unfinished chain, a long gap, a flight over the bound), the
checked flights and inferred arcs fill in, cut to the frames the fit leaves empty (fill_pieces). jump_count counts
the frames where the drawn ball would move faster than the side view's speed cap from one frame to the next, a
break the per-flight checks cannot see (it happens where two separately fitted paths meet).
"""

from __future__ import annotations

import numpy as np

from padel.ball.flight import TIME_TOLERANCE_FRAMES, path_residuals
from padel.viz.side_view import MAX_SPEED_MPS

MIN_FILL_FRAMES = 2                       # a fill piece needs two points to draw a line

# A drawn flight sits within this RMS (px, source pixels) of its detections. Kept at the brief's 12 px start after
# looking at the dev clips 32, 80 and 30 (session K3): each has a gap in its flights' RMS around it (10.1 to 12.6,
# 11.1 to 16.5 and 9.9 to 14.3 px), and on the crop sheets of dev 80 and 30 every flight under it sits on its
# detections while every one from 14 px up visibly leaves them (docs/decisions.md, session K3).
RMS_BOUND_PX = 12.0
OFF_DETECTIONS = "off the detections"     # the failed-check name for a flight over RMS_BOUND_PX
TURN_SOURCES = ("turn", "inserted")       # knots the fit found itself, not logged contacts


def flight_detections(frames: np.ndarray, first: int, last: int, chain_last: bool) -> np.ndarray:
    """Indices of the detections a flight explains (padel.v2.rally_fit.make_flights): from its first frame up to,
    not including, its last, which the chain's last flight includes."""
    inside = (frames >= first) & ((frames <= last) if chain_last else (frames < last))
    return np.flatnonzero(inside)


def bracket_positions(points_m: np.ndarray, offsets: np.ndarray) -> np.ndarray:
    """(2N, 3) path positions a quarter frame before and after each detection's frame (offsets into points_m),
    by straight interpolation to the neighbouring frames (over a quarter frame the path is that straight)."""
    before = points_m[np.maximum(offsets - 1, 0)]
    after = points_m[np.minimum(offsets + 1, len(points_m) - 1)]
    here = points_m[offsets]
    a = here + TIME_TOLERANCE_FRAMES * (before - here)
    b = here + TIME_TOLERANCE_FRAMES * (after - here)
    return np.stack([a, b], axis=1).reshape(-1, 3)


def path_rms_px(points_m: list, first: int, seen: np.ndarray, frames: np.ndarray, pixels: np.ndarray,
                P: np.ndarray) -> float | None:
    """RMS (px) of the distances from detections `seen` (indices into frames, pixels and their (N, 3, 4) cameras
    P) to a path stored as one point per clip frame from `first`; None without a detection."""
    if len(seen) == 0:
        return None
    brackets = bracket_positions(np.asarray(points_m, dtype=float), frames[seen] - first)
    offsets = path_residuals(P[seen], pixels[seen], brackets[None])[0]
    misses = np.linalg.norm(offsets.reshape(-1, 2), axis=1)
    return round(float(np.sqrt(np.mean(misses ** 2))), 2)


def page_flight(flight: dict, rms_px: float | None, bound_px: float = RMS_BOUND_PX) -> dict:
    """One flight for the page: frames, path (m), failed checks (with OFF_DETECTIONS over the bound), RMS, drawn."""
    failed = list(flight["failed"]) + ([OFF_DETECTIONS] if rms_px is None or rms_px > bound_px else [])
    return {"first": flight["first"], "last": flight["last"], "points_m": flight["points_m"], "failed": failed,
            "rms_px": rms_px, "drawn": not failed}


def turn_points(chain: dict, flights: list[dict]) -> list[dict]:
    """The chain's knots the fit found itself, each at its point (m) on the path and drawn if a drawn flight
    starts or ends there. flights: the chain's page flights, in order."""
    turns = []
    for knot in chain["knots"]:
        if knot["source"] not in TURN_SOURCES:
            continue
        ending = [f for f in flights if f["last"] == knot["frame"]]
        starting = [f for f in flights if f["first"] == knot["frame"]]
        point = starting[0]["points_m"][0] if starting else ending[0]["points_m"][-1]
        turns.append({"frame": knot["frame"], "source": knot["source"], "point_m": point,
                      "drawn": any(f["drawn"] for f in ending + starting)})
    return turns


def frames_covered(flights: list[dict]) -> set[int]:
    """The clip frames on the given flights' paths."""
    return {frame for f in flights for frame in range(f["first"], f["last"] + 1)}


def fill_pieces(path: dict, covered: set[int], dashed: bool) -> list[dict]:
    """The runs of a checked path (first, points_m: one point (m) per clip frame) on the frames not in `covered`,
    each at least MIN_FILL_FRAMES long, as paths of their own (first, last, points_m, dashed). dashed: the path
    is an inferred arc (no detections), drawn dashed as on the checked view."""
    runs, run = [], []
    for k, point in enumerate(path["points_m"]):
        if path["first"] + k in covered:
            runs.append(run)
            run = []
        else:
            run.append((path["first"] + k, point))
    runs.append(run)
    return [{"first": r[0][0], "last": r[-1][0], "points_m": [p for _, p in r], "dashed": dashed}
            for r in runs if len(r) >= MIN_FILL_FRAMES]


def points_by_frame(paths: list[dict]) -> dict[int, list]:
    """One drawn point (m) per clip frame; where two paths share a frame (a knot), the later-starting one's."""
    points = {}
    for path in sorted(paths, key=lambda p: p["first"]):
        for k, point in enumerate(path["points_m"]):
            points[path["first"] + k] = point
    return points


def jump_count(points: dict[int, list], fps: float) -> int:
    """Frames whose drawn point is further from the next frame's than the ball flies in one frame at the side
    view's speed cap (MAX_SPEED_MPS / fps, 1.5 m at 29.97 fps): the dot jumps."""
    step_m = MAX_SPEED_MPS / fps
    return sum(1 for f in points if f + 1 in points and np.linalg.norm(np.subtract(points[f + 1], points[f])) > step_m)


def joins_without_jump(piece: dict, points: dict[int, list], fps: float) -> bool:
    """Whether a fill piece meets the fit's drawn path (points: one per clip frame) within MAX_SPEED_MPS / fps at
    both ends; a piece that does not contradicts the fit there (on dev 30 by 18.5 m), so the page leaves it out."""
    step_m = MAX_SPEED_MPS / fps
    ends = [(piece["first"] - 1, piece["points_m"][0]), (piece["last"] + 1, piece["points_m"][-1])]
    return all(f not in points or np.linalg.norm(np.subtract(points[f], p)) <= step_m for f, p in ends)


def rms_summary(values: list[float | None]) -> dict:
    """Median and worst of the known values (px), None when there are none."""
    known = [v for v in values if v is not None]
    return {"median": round(float(np.median(known)), 1) if known else None,
            "worst": round(float(max(known)), 1) if known else None}
