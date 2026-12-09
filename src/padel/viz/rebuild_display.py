"""The whole rally rebuilt (session L, item 3; version 2 preview, display only, not scored): the page's block.

From one clip's rebuild (src/scripts/v2_rebuild.py: chains solved on the detections, bridges solved on the anchors):
- one ball position per clip frame from the rally's first event to its last: a chain's flight where there is one,
  else a bridge's; frames neither covers stay empty (counted);
- each frame solid where a detection within SOLID_WINDOW_FRAMES sits within SOLID_BOUND_PX of the path's
  projection at the detection's frame (session K3's bound), else dashed (physics and the anchors filled it in);
- the serve's own bounce, where session L's serve check saw it, as a vertical path at the bounce point: x and y
  fixed, the ball dropped from DROP_HEIGHT_M to the floor and rising to the hit's height;
- per shot (a hit to the next), the speed off the racket (km/h, over SPEED_FRAMES frames) and the peak height (m).
ASSUMPTION (LIMITATIONS.md): one camera, no spin; heights are uncertain by about half a metre, and a high ball's
position along the court by up to a few metres.
"""

from __future__ import annotations

import numpy as np

from padel.ball.flight import GRAVITY_MPS2
from padel.viz.side_view import BALL_RADIUS_M, arc_between

SOLID_WINDOW_FRAMES = 2         # the brief's "a detection within 2 frames"
SOLID_BOUND_PX = 12.0           # and within 12 px of the path's projection: session K3's bound, from the dev gap
DROP_HEIGHT_M = 1.0             # a server drops the ball from about hip height
# A bridge's flight longer than this is not drawn: no padel shot flies longer (a high lob takes about 2 to 2.5 s);
# a longer gap between two anchored moments is the ball out of play or lost, and physics would fly a 12 m lob.
MAX_BRIDGE_FLIGHT_FRAMES = 75
SPEED_FRAMES = 3                # speed off the racket: the path's mean speed over its first 3 frames after the hit
MPS_TO_KMH = 3.6
G_MPS2 = float(np.linalg.norm(GRAVITY_MPS2))     # padel.ball.flight's gravity, as a magnitude


def bridge_flights(fit: dict, serve_spans: list[tuple[int, int]] = ()) -> list[dict]:
    """The bridges' flights the page draws: those that can be one flight (at most MAX_BRIDGE_FLIGHT_FRAMES) and do
    not run into a serve's own bounce (serve_spans: (drop start, hit) clip frames). Before a serve the ball is not in
    play: on dev 30 the bridge from the first serve's fault to the second serve (3 s) flew a 12 m lob, and the one
    into the second serve's drop made the ball jump 2.3 m there."""
    return [f for b in fit["bridges"] for f in b["flights"] if f["last"] - f["first"] <= MAX_BRIDGE_FLIGHT_FRAMES
            and not any(f["first"] < hit and f["last"] >= first for first, hit in serve_spans)]


def points_by_frame(fit: dict, bridges: list[dict] | None = None) -> dict[int, list[float]]:
    """{clip frame: [x, y, z] m}: the given bridge flights' paths (default: every bridge flight), then the chains'
    over them (a chain's flight is fitted to detections, a bridge only to the anchors and the few detections
    between chains)."""
    points = {}
    chains = [f for c in fit["chains"] for f in c["flights"]]
    every = [f for b in fit["bridges"] for f in b["flights"]]
    for flight in (every if bridges is None else bridges) + chains:
        for k, point in enumerate(flight["points_m"]):
            points[flight["first"] + k] = point
    return points


def solid_frames(px: dict[int, np.ndarray], detections: dict[int, np.ndarray]) -> set[int]:
    """Frames of the path detections support: a detection within SOLID_BOUND_PX of the path's projection at its
    own frame, and the frames between two such detections at most SOLID_WINDOW_FRAMES away on each side.

    Not every frame within SOLID_WINDOW_FRAMES of one supported detection (the first rule tried): at a turn the
    path meets a detection and leaves the ball within a frame or two, and on the dev 80 crop sheet those frames
    drew solid lines off the ball."""
    near = sorted(d for d, pixel in detections.items() if d in px and np.linalg.norm(px[d] - pixel) <= SOLID_BOUND_PX)
    solid = set(near)
    for a, b in zip(near, near[1:]):
        if b - a <= 2 * SOLID_WINDOW_FRAMES:
            solid.update(range(a, b))
    return solid & set(px)


def drop_frames(fps: float) -> int:
    """Frames a ball dropped from DROP_HEIGHT_M takes to reach the floor (its centre one radius up)."""
    return int(round(np.sqrt(2 * (DROP_HEIGHT_M - BALL_RADIUS_M) / G_MPS2) * fps))


def serve_bounce_path(bounce: int, hit: int, point_xy, hit_height_m: float, fps: float,
                      hit_xy=None) -> dict[int, list[float]]:
    """The serve's own bounce as a vertical path: the ball dropped from DROP_HEIGHT_M, falling under gravity to
    the floor (its centre one radius up) at `bounce`, then rising to hit_height_m at `hit`; x and y fixed until the
    bounce, then moving in a straight line to hit_xy (the fitted path's point at the hit, so the path does not jump
    there: on dev 80 the fit puts the serve's hit 1.6 m further along the court than its bounce, the camera's
    depth error) or staying put without one."""
    fall_s = np.sqrt(2 * (DROP_HEIGHT_M - BALL_RADIUS_M) / G_MPS2)
    start = bounce - int(round(fall_s * fps))
    rise_s = (hit - bounce) / fps
    rise_v = (hit_height_m - BALL_RADIUS_M + 0.5 * G_MPS2 * rise_s ** 2) / rise_s
    path = {}
    for frame in range(start, hit + 1):
        t = (frame - bounce) / fps
        z = DROP_HEIGHT_M - 0.5 * G_MPS2 * (t + fall_s) ** 2 if frame < bounce else \
            BALL_RADIUS_M + rise_v * t - 0.5 * G_MPS2 * t ** 2
        share = 0.0 if hit_xy is None or frame <= bounce else (frame - bounce) / (hit - bounce)
        x, y = (point_xy[i] + share * ((hit_xy[i] if hit_xy is not None else point_xy[i]) - point_xy[i]) for i in (0, 1))
        path[frame] = [round(float(x), 3), round(float(y), 3), round(float(max(z, 0.0)), 3)]
    return path


def repaired_chains(fit: dict, check, fps: float) -> tuple[dict, dict]:
    """The fit with each chain flight that fails a side-view physics check (check(points, first, fps) -> failed
    names) replaced by a ball under gravity and drag between its two knots (padel.viz.side_view.arc_between), or
    left out if that arc fails too; and the counts. Such flights are session K3's hidden ones (too fast, under the
    net): drawn, they made the ball jump 1.4 m a frame on dev 80."""
    counts = {"replaced_by_arc": 0, "left_out": 0}
    chains = []
    for chain in fit["chains"]:
        flights = []
        for f in chain["flights"]:
            if not f["failed"]:
                flights.append(f)
                continue
            arc = arc_between(f["points_m"][0], f["points_m"][-1], f["last"] - f["first"], fps)
            if check(arc, f["first"], fps):
                counts["left_out"] += 1
                continue
            counts["replaced_by_arc"] += 1
            flights.append({**f, "points_m": np.round(arc, 3).tolist(), "failed": [], "arc": True})
        chains.append({**chain, "flights": flights})
    return {**fit, "chains": chains}, counts


def shot_numbers(hits: list[int], points: dict[int, list[float]], last: int, fps: float) -> list[dict]:
    """Per shot (a hit's frame to the next hit's, or to `last`): the speed off the racket (km/h) over
    SPEED_FRAMES frames after the hit, and the peak height (m) with its frame; None where the path is missing."""
    shots = []
    for hit, after in zip(hits, hits[1:] + [last + 1]):
        frames = [f for f in range(hit, after) if f in points]
        speed = None
        if hit in points and hit + SPEED_FRAMES in points:
            step = np.subtract(points[hit + SPEED_FRAMES], points[hit])
            speed = round(float(np.linalg.norm(step)) * fps / SPEED_FRAMES * MPS_TO_KMH)
        apex = max(frames, key=lambda f: points[f][2]) if frames else None
        shots.append({"frame": hit, "speed_kmh": speed, "apex_frame": apex,
                      "peak_m": round(float(points[apex][2]), 1) if apex is not None else None})
    return shots


def misses_px(px: dict[int, np.ndarray], detections: dict[int, np.ndarray], frames: list[int]) -> list[float]:
    """Distance (px) from each given detection to the path's projection at its frame (frames the path covers)."""
    return [float(np.linalg.norm(px[f] - detections[f])) for f in frames if f in px and f in detections]


def summary_px(values: list[float]) -> dict:
    """Count, median and 90th percentile (px)."""
    if not values:
        return {"n": 0, "median": None, "p90": None}
    return {"n": len(values), "median": round(float(np.median(values)), 1),
            "p90": round(float(np.percentile(values, 90)), 1)}
