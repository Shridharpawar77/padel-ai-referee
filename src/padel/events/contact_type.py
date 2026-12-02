"""What a contact candidate touched: features from players, the floor homography and the 3D camera, then rules.

Each feature is one sentence:
- wrist_reach: distance from the ball to the nearest confident wrist keypoint,
  divided by that player's box height (a racket is about a third of a body long).
- box_reach: distance from the ball to the nearest far player's box, divided by
  the box height (0 inside), and whether the ball is in the box's upper half.
- inside_box / at_feet: the ball pixel lies inside a player's box / in its
  bottom 15% (in front of the feet).
- ground_m: the ball pixel through the floor homography. Only a floor
  contact is really there; a ball in the air maps to the floor behind it.
- wall_distance_m: signed distance from ground_m to the nearest wall line
  (negative outside the court).
- wall / wall_point_m / material: the wall the trajectory points to (an x
  reversal means a side wall, otherwise a back wall), where the image ray
  meets that wall's plane, and the panel there (glass or mesh).
- net_hit: the image ray meets the net's vertical plane below the net top.

Type rules, in order: racket (near a wrist, or near the upper half of a far
player's box), player (inside a box, away from
the wrists), net (on the net with a speed drop), wall (near a wall with a
reversal along its axis; glass or mesh by the panel), floor (down-to-up
flip or upward kick, ground point in the court, no player there), else other.
A ball in the bottom 15% of a player's box (at_feet) is never a racket or
body contact: it is a bounce in front of the player.
"""

from __future__ import annotations

import math

import numpy as np

from padel.court import walls
from padel.court.camera import Camera, intersect_plane
from padel.court.model import apply_homography, load_court
from padel.events.contacts import SPEED_RATIO_MIN

COCO_LEFT_WRIST, COCO_RIGHT_WRIST = 9, 10
MIN_KEYPOINT_SCORE = 0.3     # same bar as the ankles (session A) and the serve's hips
# A padel racket is at most 45.5 cm (FIP) and is held at the end, so the ball
# meets it 0.2-0.5 m from the wrist: up to about 0.3 of a 1.7 m body. 0.35
# leaves a little room for blur. 0.45 called floor bounces beside a standing
# player "racket" on dev shot 30 (frames 8554, 8807).
RACKET_REACH = 0.35
# A ball whose ground point is within 1 m of a wall line (or beyond it) can be
# at that wall: an airborne ball near a side or far wall maps outwards.
WALL_NEAR_M = 1.0
# Floor bounces are only called inside the court plus this margin (lines and
# the ball's own size); further out, the ground point belongs to a ball in the air.
FLOOR_MARGIN_M = 0.5
# The net is 0.88-0.92 m high; allow 10 cm for the ball's radius and blur.
NET_MARGIN_M = 0.10
# A near-back-glass contact up to 2 m high maps to a ground point within about
# 6 m of the near back wall (camera 8.2 m up, 17.5 m behind it), exactly where
# floor bounces also happen. Floor calls there are flagged as ambiguous.
NEAR_GLASS_AMBIGUOUS_Y_M = 6.0
# Far players are about 120 px tall and their wrist keypoints are often
# wrong (on dev shot 32 a smashing player's "wrists" sat at hip height), so a
# ball within half a box height of a far player's box, and not below the
# box's middle, is also a racket contact (overheads and volleys: the arm and
# racket reach about half a body beyond the box). Near players only use the
# wrist test: with the box test, balls off the side glass beside a waiting
# near player were called racket (dev shot 80, frames 24641 and 24646).
RACKET_BOX_REACH = 0.5
# A ball inside a player's box but in its bottom 15% is at the feet: a bounce
# in front of the player, not a body hit.
FEET_BAND = 0.15

COURT = load_court()
WIDTH_M, LENGTH_M, NET_Y_M = COURT["width_m"], COURT["length_m"], COURT["net_y_m"]
WALL_NORMALS = {"near_back": (np.array([0.0, 1.0, 0.0]), 0.0), "far_back": (np.array([0.0, 1.0, 0.0]), LENGTH_M),
                "left": (np.array([1.0, 0.0, 0.0]), 0.0), "right": (np.array([1.0, 0.0, 0.0]), WIDTH_M)}


def wrist_reach(ball_px, players: list[dict]) -> tuple[float | None, dict | None]:
    """(min wrist distance / box height over players, that player) or (None, None) without wrists."""
    best = (None, None)
    for player in players:
        kpts, (x1, y1, x2, y2) = player.get("kpts"), player["box"]
        if not kpts:
            continue
        for k in (COCO_LEFT_WRIST, COCO_RIGHT_WRIST):
            if kpts[k][2] >= MIN_KEYPOINT_SCORE:
                reach = math.hypot(ball_px[0] - kpts[k][0], ball_px[1] - kpts[k][1]) / max(y2 - y1, 1.0)
                if best[0] is None or reach < best[0]:
                    best = (reach, player)
    return best


def box_reach(ball_px, players: list[dict]) -> tuple[float | None, dict | None]:
    """(distance from the ball to the nearest far player's box / its height, that player), 0 inside a box."""
    best = (None, None)
    for player in players:
        if not (player.get("slot") or "").startswith("far"):
            continue
        x1, y1, x2, y2 = player["box"]
        gap = math.hypot(max(x1 - ball_px[0], 0.0, ball_px[0] - x2), max(y1 - ball_px[1], 0.0, ball_px[1] - y2))
        reach = gap / max(y2 - y1, 1.0)
        if best[0] is None or reach < best[0]:
            best = (reach, player)
    return best


def box_holding(ball_px, players: list[dict]) -> dict | None:
    """The player whose box contains the ball pixel (the smallest box if several), or None."""
    inside = [p for p in players if p["box"][0] <= ball_px[0] <= p["box"][2] and p["box"][1] <= ball_px[1] <= p["box"][3]]
    return min(inside, key=lambda p: (p["box"][2] - p["box"][0]) * (p["box"][3] - p["box"][1])) if inside else None


def wall_distance(ground_m) -> tuple[str, float]:
    """(nearest wall, signed distance in m from the ground point to its line; negative = outside the court)."""
    x, y = ground_m
    distances = {"left": x, "right": WIDTH_M - x, "near_back": y, "far_back": LENGTH_M - y}
    wall = min(distances, key=lambda w: distances[w])
    return wall, distances[wall]


def chosen_wall(m: dict, ground_m) -> str | None:
    """The wall the trajectory points to: an x reversal means a side wall, a y turn a back wall; None if no reversal."""
    x, y = ground_m
    if m["x_flip"]:
        return "left" if x < WIDTH_M / 2 else "right"
    # Off the far back wall the ball comes back towards the camera, so it gets a
    # downward kick in the image; off the near back wall, an upward one.
    if y >= NET_Y_M and (m["downward_kick"] or m["up_down_flip"] or m["turn_deg"] >= 90):
        return "far_back"
    if y < NET_Y_M and (m["upward_kick"] or m["down_up_flip"] or m["turn_deg"] >= 90):
        return "near_back"
    return None


def near_chosen_wall(wall: str, ground_m) -> bool:
    """Is the ground point within WALL_NEAR_M of the chosen wall's line (or beyond it)?

    The near back wall is never 'near' by this test: a ball in the air in
    front of it maps into the court (see NEAR_GLASS_AMBIGUOUS_Y_M).
    """
    x, y = ground_m
    return {"left": x <= WALL_NEAR_M, "right": x >= WIDTH_M - WALL_NEAR_M,
            "far_back": y >= LENGTH_M - WALL_NEAR_M, "near_back": y <= 0.0}[wall]


def wall_contact_point(camera: Camera, ball_px, wall: str) -> dict:
    """Where the image ray meets a wall's plane, the panel there, and how far it is from the panel's edge."""
    origin, direction = camera.ray(ball_px)
    normal, offset = WALL_NORMALS[wall]
    point = intersect_plane(origin, direction, normal, offset)
    if point is None:
        return {"wall_point_m": None, "material": None, "panel_edge_m": None}
    along = point[walls.WALL_PLANES[wall][2]]
    panel = walls.panel_at(wall, along, point[2])
    return {"wall_point_m": [round(float(v), 3) for v in point],
            "material": panel.material if panel else None,
            "panel_edge_m": round(walls.distance_to_panel_edge(panel, along, point[2]), 3) if panel else None}


def net_hit(camera: Camera, ball_px) -> bool:
    """Does the image ray meet the net's plane (y = 10 m) inside the net (0-10 m across, below the top)?"""
    origin, direction = camera.ray(ball_px)
    point = intersect_plane(origin, direction, np.array([0.0, 1.0, 0.0]), NET_Y_M)
    if point is None:
        return False
    top = float(np.interp(point[0], walls.net_top_points()[:, 0], walls.net_top_points()[:, 2]))
    return 0.0 <= point[0] <= WIDTH_M and -NET_MARGIN_M <= point[2] <= top + NET_MARGIN_M


def geometry_features(candidate: dict, H: np.ndarray, camera: Camera | None, players: list[dict]) -> dict:
    """All per-candidate features beyond the motion ones (see the module docstring)."""
    ball = candidate["ball_px"]
    ground = tuple(float(v) for v in apply_homography(H, np.array([ball]))[0])
    reach, reaching = wrist_reach(ball, players)
    holder = box_holding(ball, players)
    reach_box, boxed = box_reach(ball, players)
    upper = bool(boxed and ball[1] <= (boxed["box"][1] + boxed["box"][3]) / 2)
    at_feet = bool(holder and ball[1] >= holder["box"][3] - FEET_BAND * (holder["box"][3] - holder["box"][1]))
    nearest_wall, distance = wall_distance(ground)
    wall = chosen_wall(candidate, ground)
    features = {"ground_m": [round(ground[0], 3), round(ground[1], 3)], "wall_distance_m": round(distance, 3),
                "nearest_wall": nearest_wall, "wrist_reach": None if reach is None else round(reach, 3),
                "reach_slot": reaching.get("slot") if reaching else None,
                "inside_box_slot": holder.get("slot") if holder else None, "inside_box": holder is not None,
                "at_feet": at_feet,
                "box_reach": None if reach_box is None else round(reach_box, 3),
                "box_reach_slot": boxed.get("slot") if boxed else None, "box_reach_upper": upper,
                "wall": wall, "near_wall": bool(wall and near_chosen_wall(wall, ground)),
                "net_hit": bool(camera is not None and net_hit(camera, ball)), "camera_ok": camera is not None}
    features.update(wall_contact_point(camera, ball, wall) if (camera is not None and wall) else
                    {"wall_point_m": None, "material": None, "panel_edge_m": None})
    return features


def ground_inside(ground_m, margin: float = FLOOR_MARGIN_M) -> bool:
    """Ground point inside the 10 x 20 m court plus a margin."""
    return -margin <= ground_m[0] <= WIDTH_M + margin and -margin <= ground_m[1] <= LENGTH_M + margin


def side_of_y(y: float) -> str:
    """near or far half by court y."""
    return "near" if y < NET_Y_M else "far"


def classify(c: dict) -> dict:
    """Rule-based type, side and player slot for a candidate with motion and geometry features."""
    speed_drop = c["speed_ratio"] <= 1 / SPEED_RATIO_MIN
    if c["wrist_reach"] is not None and c["wrist_reach"] <= RACKET_REACH and not c["at_feet"]:
        return {"type": "racket", "player_slot": c["reach_slot"], "side": slot_side(c["reach_slot"], c)}
    if c["box_reach"] is not None and c["box_reach"] <= RACKET_BOX_REACH and c["box_reach_upper"]:
        return {"type": "racket", "player_slot": c["box_reach_slot"], "side": slot_side(c["box_reach_slot"], c)}
    if c["inside_box"] and not c["at_feet"]:
        return {"type": "player", "player_slot": c["inside_box_slot"], "side": slot_side(c["inside_box_slot"], c)}
    if c["net_hit"] and (speed_drop or c["turn_deg"] >= 90):
        return {"type": "net", "player_slot": None, "side": None}
    if c["wall"] and c["near_wall"]:
        kind = c["material"] or "other"          # off the wall's top or no camera: not glass or mesh
        point = c["wall_point_m"]
        side = side_of_y(point[1]) if point else side_of_y(c["ground_m"][1])
        return {"type": kind, "player_slot": None, "side": side}
    if (c["down_up_flip"] or c["upward_kick"]) and ground_inside(c["ground_m"]):
        return {"type": "floor", "player_slot": None, "side": side_of_y(c["ground_m"][1])}
    return {"type": "other", "player_slot": None, "side": side_of_y(c["ground_m"][1])}


def slot_side(slot: str | None, c: dict) -> str:
    """The court half of a player's slot, or of the ground point when the slot is unknown."""
    return slot.split("_")[0] if slot else side_of_y(c["ground_m"][1])


def ambiguity_notes(c: dict) -> list[str]:
    """Known ways this call can be wrong, from its features (shown in QA and the review)."""
    notes = []
    if c["type"] == "floor" and c["ground_m"][1] <= NEAR_GLASS_AMBIGUOUS_Y_M:
        notes.append("could be the near back glass")
    if c["type"] in ("glass", "mesh") and c["panel_edge_m"] is not None and c["panel_edge_m"] < 0.3:
        notes.append("near a panel edge")
    if c["type"] in ("glass", "mesh") and c["wall"] in ("left", "right") and c["wall_point_m"] and \
            min(c["wall_point_m"][1], LENGTH_M - c["wall_point_m"][1]) < 0.5:
        notes.append("at a corner")
    if c["interpolated"]:
        notes.append("ball position interpolated")
    if not c["camera_ok"]:
        notes.append("no trusted camera here")
    return notes
