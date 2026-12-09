"""Put the flight evidence beside C2's contact candidates, and choose which answer each candidate uses.

C2's candidates and rule types stay the baseline: every candidate keeps
`rule_type`, its C2 frame and pixel. Where the flight stage (src/scripts/fit_flights.py)
has a good joint fit at the candidate (padel.ball.flight_shot: the frames are
well explained and the type is clear) and it names the same surface family
as C2's rules (or the rules said "other"), the candidate uses the flight's
answers instead, and `type_source` says so:
- the type by fit (floor, glass, mesh, net, racket; racket becomes player
  when C2's rules saw a body hit);
- the refined contact frame (the fitted time, rounded) and the 3D point;
- for a floor bounce, the landing point (x, y) with its covariance, used by
  the in/out call instead of the homography point;
- for a wall contact, the point on the wall;
- for a racket hit, the hitter: the player whose wrist, lifted into 3D, is
  nearest the hit point.
Every candidate also gets `wrist_swing`, the swing speed of the nearest
player's wrist, as a feature for the learned contact step.

Units: frames, metres, pixels (1920x1080).
"""

from __future__ import annotations

import json
import math

import numpy as np

from padel.court.camera import Camera, intersect_plane
from padel.events.contact_type import COCO_LEFT_WRIST, COCO_RIGHT_WRIST, MIN_KEYPOINT_SCORE, side_of_y
from padel.io.derived import events_dir, shot_name

MATCH_FRAMES = 3             # a flight contact belongs to the C2 candidate within the NMS window (+-3 frames)
# Surface families: the fit and C2's rules agree when they name the same family
# (the fit's 3D point then decides glass against mesh, and C2's rules racket
# against body). Where they disagree, C2's answer stays and the candidate gets
# a note: on the 13 dev disagreements checked by eye the fit looked right about
# 3 times, the rules about 4 times, and 6 were unclear, so neither is the
# better guess there. Where C2's rules said "other", the fit's answer is used.
FAMILY = {"floor": "floor", "glass": "wall", "mesh": "wall", "racket": "hit", "player": "hit", "net": "net"}
SWING_FRAMES = 3             # the brief: wrist speed over +-3 frames
FLIGHT, RULES = "flight", "rules"


def flights_file(shot_id: int) -> dict | None:
    """data/derived/events/flights/shot_NNN.json, or None if the flight stage has not run."""
    path = events_dir() / "flights" / shot_name(shot_id, ".json")
    return json.loads(path.read_text()) if path.exists() else None


def match(candidates: list[dict], flight_contacts: list[dict]) -> dict[int, dict]:
    """{candidate index: flight contact}, one to one, nearest first, within MATCH_FRAMES."""
    pairs = sorted((abs(c["frame"] - f["candidate_frame"]), i, j)
                   for i, c in enumerate(candidates) for j, f in enumerate(flight_contacts))
    used_i, used_j, matched = set(), set(), {}
    for gap, i, j in pairs:
        if gap <= MATCH_FRAMES and i not in used_i and j not in used_j:
            matched[i] = flight_contacts[j]
            used_i.add(i)
            used_j.add(j)
    return matched


def lifted_point(camera: Camera, pixel, foot_y: float) -> np.ndarray | None:
    """A body keypoint in 3D: where its viewing ray meets the vertical plane y = the player's foot y.

    ASSUMPTION (LIMITATIONS.md): the keypoint is level with the feet along the
    court's length. Arms reach forwards or back by up to about 0.7 m, which
    moves a lifted wrist's height by about 0.15 m on this camera.
    """
    origin, direction = camera.ray(pixel)
    return intersect_plane(origin, direction, np.array([0.0, 1.0, 0.0]), foot_y)


def wrist_points(player: dict, camera: Camera) -> list[np.ndarray]:
    """The player's confident wrists lifted into 3D (padel court metres)."""
    kpts, foot = player.get("kpts"), player.get("foot_m")
    if not kpts or foot is None:
        return []
    lifted = [lifted_point(camera, kpts[k][:2], float(foot[1])) for k in (COCO_LEFT_WRIST, COCO_RIGHT_WRIST)
              if kpts[k][2] >= MIN_KEYPOINT_SCORE]
    return [p for p in lifted if p is not None]


def hitter(point_m, players: list[dict], camera: Camera | None) -> tuple[str | None, float | None, str]:
    """(slot, distance m, how) of the player whose lifted wrist is nearest the hit point.

    Without a camera or confident wrists, the nearest foot point on the
    floor (horizontal distance) decides instead.
    """
    best = (None, None, "wrist")
    for player in players:
        for wrist in (wrist_points(player, camera) if camera is not None else []):
            distance = float(np.linalg.norm(wrist - np.asarray(point_m)))
            if best[1] is None or distance < best[1]:
                best = (player.get("slot"), distance, "wrist")
    if best[0] is not None:
        return best
    for player in players:
        if player.get("foot_m") is not None:
            distance = math.hypot(point_m[0] - player["foot_m"][0], point_m[1] - player["foot_m"][1])
            if best[1] is None or distance < best[1]:
                best = (player.get("slot"), distance, "foot")
    return best


def wrist_swing(slot: str | None, frame: int, players_by_frame: dict) -> float | None:
    """Fastest wrist speed of the player in `slot` over +-SWING_FRAMES, in box heights per frame; None if unseen."""
    if slot is None:
        return None
    ends = [next((p for p in players_by_frame.get(frame + d, []) if p.get("slot") == slot), None)
            for d in (-SWING_FRAMES, SWING_FRAMES)]
    if None in ends or not all(e.get("kpts") for e in ends):
        return None
    height = max(np.mean([e["box"][3] - e["box"][1] for e in ends]), 1.0)
    speeds = [math.hypot(ends[1]["kpts"][k][0] - ends[0]["kpts"][k][0], ends[1]["kpts"][k][1] - ends[0]["kpts"][k][1])
              for k in (COCO_LEFT_WRIST, COCO_RIGHT_WRIST)
              if min(ends[0]["kpts"][k][2], ends[1]["kpts"][k][2]) >= MIN_KEYPOINT_SCORE]
    return round(max(speeds) / (2 * SWING_FRAMES) / height, 4) if speeds else None


def flight_block(f: dict) -> dict:
    """The flight evidence kept beside a candidate (whether or not it is used)."""
    keys = ("found_by", "kind", "type_by_fit", "weight", "weights", "good", "pixels_good", "tau_frame", "point_m",
            "point_sigma_m", "point_cov_xy", "v_in_mps", "v_out_mps", "speed_in_mps", "speed_out_mps",
            "inlier_rms_px", "frames")
    return {k: f[k] for k in keys if k in f} | {"costs": {k: v["score"] for k, v in f.get("types", {}).items()}}


def use_flight(c: dict, f: dict, players_by_frame: dict, camera: Camera | None) -> None:
    """Switch a candidate to the flight's answers (see the module docstring)."""
    c["frame_c2"], c["ball_px_c2"] = c["frame"], c["ball_px"]
    c["frame"] = int(round(f["tau_frame"]))
    point = f["point_m"]
    if camera is not None:                    # the fitted contact point, seen in the refined frame
        c["ball_px"] = [round(float(v), 1) for v in camera.project(np.array([point]))[0]]
    kind = f["type_by_fit"]
    if kind == "racket" and c["rule_type"] == "player":
        kind = "player"
    c["type"], c["type_source"] = kind, FLIGHT
    c["point_m"] = point
    if kind == "floor":
        c["landing_m"], c["landing_cov_m2"] = point[:2], f["point_cov_xy"]
        c["side"], c["player_slot"] = side_of_y(point[1]), None
    elif kind in ("glass", "mesh", "net"):
        c["wall_point_m"], c["side"], c["player_slot"] = point, side_of_y(point[1]), None
    else:
        slot, distance, how = hitter(point, players_by_frame.get(c["frame"], []), camera)
        c["hitter"] = {"slot": slot, "distance_m": None if distance is None else round(distance, 3), "by": how}
        c["player_slot"] = slot
        c["side"] = slot.split("_")[0] if slot else side_of_y(point[1])
        c["hit_height_m"] = point[2]


def agrees(rule_type: str, fit_type: str) -> bool:
    """Do C2's rule type and the fit's type name the same surface family (or did the rules give up)?"""
    return rule_type == "other" or FAMILY.get(rule_type) == FAMILY.get(fit_type)


def attach_flights(candidates: list[dict], flights: dict | None, players_by_frame: dict, camera_at) -> list[dict]:
    """Candidates with flight evidence and the answer each uses, in frame order.

    camera_at(frame) gives the trusted camera near a frame (or None).
    """
    matched = match(candidates, flights["contacts"]) if flights else {}
    for i, c in enumerate(candidates):
        c["rule_type"], c["type_source"] = c["type"], RULES
        f = matched.get(i)
        c["flight"] = flight_block(f) if f else None
        if f is not None and f["good"] and agrees(c["rule_type"], f["type_by_fit"]):
            use_flight(c, f, players_by_frame, camera_at(int(round(f["tau_frame"]))))
        elif f is not None and f["good"]:
            c["notes"] = c.get("notes", []) + [f"the flight fit says {f['type_by_fit']}"]
        slot = c.get("player_slot") or c.get("reach_slot") or c.get("inside_box_slot")
        c["wrist_swing"] = wrist_swing(slot, c["frame"], players_by_frame)
    return sorted(candidates, key=lambda c: c["frame"])
