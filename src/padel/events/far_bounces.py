"""Far-side floor bounces the contact stage missed, searched where the rally's structure says one must be.

For every window of padel.events.rally_structure that needs a far bounce
(no far floor contact yet, no volley), the frames are searched for an image
cue tuned for the far half:
- at a floor bounce the ball's vertical velocity flips from down to up. On
  the far half that shows as an upward kick in the image: after the bounce
  the ball climbs the image (it moves away from the camera and now rises
  too), faster than before;
- far balls move fewer pixels per metre, so the kick is measured in metres
  per second: the change of the image's vertical velocity divided by the
  camera's vertical scale at the floor point (pixels per metre of height),
  times the frame rate. C2's rule (2 px/frame) is the same kick in pixels
  on both halves.
A frame qualifies only where a bounce could be: the ball's floor point is on
the far half (at a bounce the ball is on the floor, so its floor point is
where it is), the ball is not by a near player (a near volley at the net
also kicks the ball upwards, and its floor point lies on the far half), not
within HIT_GUARD_FRAMES of a hit, it rises after the frame, and it does not
reverse across the image (that is a side wall).

The window's best frame is accepted when its kick lies between
MIN_KICK_MPS and MAX_KICK_MPS, set on dev shots. An accepted bounce becomes
a floor contact with type_source "rally structure" and its evidence: a C2
candidate at that moment (typed other, glass or mesh) is retyped, otherwise
a new candidate is added with C2's features. Weak windows are left alone:
the review adds what is missing.

Units: frames, pixels (1920x1080), metres, m/s.
"""

from __future__ import annotations

import numpy as np

from padel.court.camera import Camera
from padel.court.model import apply_homography
from padel.events import contacts as cs
from padel.events.contact_model import UNTRAINED_P
from padel.events.flight_contacts import wrist_swing
from padel.events.in_out import COURT_LENGTH_M, COURT_WIDTH_M, NET_Y_M
from padel.events.rally_structure import HIT_TYPES

SOURCE = "rally structure"
KICK_WINDOW_FRAMES = 3       # C2's window: mean velocity over the 3 frames before and the 3 after
# A floor point within this of the court's lines can be a bounce (the line
# itself is in, and far floor points move about 5 cm in y per pixel).
FLOOR_MARGIN_M = 0.3
# The ball must be past the net by this much: a ball just over the net at
# 1 m maps 3 to 4 m beyond it, so a floor point at the net is mostly a ball
# in the air.
NET_CLEAR_M = 0.5
# Racket contacts kick the ball too; a bounce is searched only this far from
# any hit C2's rules found (its candidates are NMS'd within +-3 frames).
HIT_GUARD_FRAMES = 4
# A near player reaches about a third of a body beyond their box (C2's
# RACKET_REACH); a ball within this many box heights of a near player's box
# may be on their racket.
NEAR_PLAYER_PAD = 0.35
# After a far bounce the ball climbs the image (it moves away and rises). A
# ball still falling after the frame is not bouncing there: on dev shot 58,
# frame 16930, a ball heading for the near side slowed its fall in the
# image by 15 px/frame and scored a kick.
MIN_RISE_PX = 1.0
# A side-wall rebound reverses the ball across the image; a floor bounce does
# not. Both horizontal velocities must exceed this to count as a reversal.
X_REVERSAL_PX = 1.0
# The kick's bounds, in m/s of vertical speed. Gravity alone changes it by
# -1 m/s over the window and the noise of the far windows on dev reached
# about 3 m/s (the best frames of windows with no bounce seen: -3.4 to 2.0
# m/s), while the far bounces seen on dev kicked 5.7 to 12.6 m/s (drives)
# and C2's far floor contacts up to about 30 m/s (lobs). A larger kick is a
# track jump or a racket (dev shot 79, frame 24110: 35.7 m/s at a far
# player's swing).
MIN_KICK_MPS = 5.0
MAX_KICK_MPS = 30.0
# The bounce frame is the best of the window's frames, so it may be a frame
# off (and the broadcast is interlaced); its pixel uncertainty in the in/out
# call adds the ball's image speed times this many frames.
BOUNCE_FRAME_SIGMA = 1.0
# A C2 candidate this close to the accepted frame is the same moment (C2's NMS window).
SAME_MOMENT_FRAMES = 3


def vertical_scale_px_per_m(camera: Camera, floor_m) -> float:
    """Pixels per metre of height at a floor point: how far the image of a ball moves when it rises 1 m there."""
    points = np.array([[floor_m[0], floor_m[1], 0.0], [floor_m[0], floor_m[1], 1.0]])
    pixels = camera.project(points)
    return float(np.linalg.norm(pixels[1] - pixels[0]))


def kick_mps(before: np.ndarray, after: np.ndarray, scale_px_per_m: float, fps: float) -> float:
    """The upward kick as a change of vertical speed (m/s): image y grows downwards, so a kick lowers vy."""
    return float((before[1] - after[1]) / scale_px_per_m * fps)


def on_far_floor(floor_m) -> bool:
    """Could a bounce be here: inside the far half (with FLOOR_MARGIN_M), past the net by NET_CLEAR_M?"""
    x, y = floor_m
    return -FLOOR_MARGIN_M <= x <= COURT_WIDTH_M + FLOOR_MARGIN_M and \
        NET_Y_M + NET_CLEAR_M <= y <= COURT_LENGTH_M + FLOOR_MARGIN_M


def by_near_player(ball_px, players: list[dict]) -> bool:
    """Is the ball inside a near player's box grown by NEAR_PLAYER_PAD box heights?"""
    for p in players:
        if not (p.get("slot") or "").startswith("near"):
            continue
        x1, y1, x2, y2 = p["box"]
        pad = NEAR_PLAYER_PAD * (y2 - y1)
        if x1 - pad <= ball_px[0] <= x2 + pad and y1 - pad <= ball_px[1] <= y2 + pad:
            return True
    return False


def frame_evidence(track: dict, i: int, homography, camera: Camera | None, players: list[dict],
                   fps: float) -> dict | None:
    """The kick evidence at one detected track index, or None where a far bounce cannot be (module docstring)."""
    xy = track["xy"]
    if camera is None or homography is None or np.isnan(xy[i, 0]) or track["interpolated"][i]:
        return None
    velocities = cs.window_velocities(xy, i)
    if velocities is None:
        return None
    before, after = velocities
    floor = apply_homography(homography, xy[i][None])[0]
    reverses = before[0] * after[0] < 0 and min(abs(before[0]), abs(after[0])) >= X_REVERSAL_PX
    if not on_far_floor(floor) or by_near_player(xy[i], players) or reverses or after[1] > -MIN_RISE_PX:
        return None
    scale = vertical_scale_px_per_m(camera, floor)
    return {"frame": int(track["frame"][i]), "index": i, "ball_px": [round(float(v), 1) for v in xy[i]],
            "floor_m": [round(float(v), 3) for v in floor], "kick_mps": round(kick_mps(before, after, scale, fps), 2),
            "vertical_px_per_m": round(scale, 1), "velocities": (before, after)}


def best_in_window(win: dict, track: dict, hit_frames: list[int], homography_at, camera_at, players_by_frame: dict,
                   fps: float) -> dict | None:
    """The qualifying frame with the largest upward kick inside a window; None if no frame qualifies."""
    best = None
    for i, frame in enumerate(track["frame"]):
        frame = int(frame)
        if not win["start"] < frame < win["end"] or any(abs(frame - h) <= HIT_GUARD_FRAMES for h in hit_frames):
            continue
        evidence = frame_evidence(track, i, homography_at(frame), camera_at(frame), players_by_frame.get(frame, []),
                                  fps)
        if evidence is not None and (best is None or evidence["kick_mps"] > best["kick_mps"]):
            best = evidence
    return best


def accepted(evidence: dict | None) -> bool:
    """Does the window's best frame pass the dev-set kick bounds?"""
    return evidence is not None and MIN_KICK_MPS <= evidence["kick_mps"] <= MAX_KICK_MPS


def evidence_block(win: dict, evidence: dict) -> dict:
    """What the log keeps about an accepted bounce: the window, the receiver, the kick and the thresholds."""
    before, after = evidence["velocities"]
    return {"window": [win["start"], win["end"]], "receiver_hit": win["receiver_hit"],
            "receiver_slot": win["receiver_slot"], "window_open": win["open"], "kick_mps": evidence["kick_mps"],
            "vertical_px_per_m": evidence["vertical_px_per_m"], "floor_m": evidence["floor_m"],
            "velocity_before_px": [round(float(v), 2) for v in before],
            "velocity_after_px": [round(float(v), 2) for v in after],
            "rule": f"no far floor contact between the near team's shot and the far hit, no volley; "
                    f"upward kick {MIN_KICK_MPS}-{MAX_KICK_MPS} m/s on the far floor"}


def as_floor(c: dict, win: dict, evidence: dict, speed_px: float) -> dict:
    """Make a candidate the far floor bounce: type floor, side far, the rally-structure evidence beside its own.

    Its court point is the bounce pixel's floor point (a 3D point or wall
    point from an earlier answer no longer applies).
    """
    for key in ("point_m", "landing_m", "landing_cov_m2", "hitter", "hit_height_m"):
        c.pop(key, None)
    c.update(type="floor", side="far", player_slot=None, type_source=SOURCE, ground_m=evidence["floor_m"],
             extra_sigma_px=round(BOUNCE_FRAME_SIGMA * speed_px, 2), rally_structure=evidence_block(win, evidence))
    c["notes"] = [n for n in c.get("notes", []) if not n.startswith("the flight fit says")] + \
        ["far bounce from the rally's structure"]
    return c


def new_candidate(track: dict, evidence: dict, describe) -> dict:
    """A C2-style candidate at the evidence frame (motion and geometry features), for the learned step.

    describe(candidate) adds C2's geometry features and rule type (padel.events.shot_contacts.describe).
    """
    before, after = evidence["velocities"]
    m = cs.motion_features(before, after)
    c = {"frame": evidence["frame"], "ball_px": evidence["ball_px"], "interpolated": False, **m,
         "strength": round(cs.strength(m), 3)}
    c["arrival_step_px"] = cs.arrival_step_px(track["xy"], evidence["index"])
    c["frames_to_next_detection"] = cs.next_detection_gap(track, evidence["index"])
    c = describe(c)
    c.update(rule_type=c["type"], flight=None, found_by=SOURCE, p=UNTRAINED_P)
    return c


def may_retype(c: dict, frame: int) -> bool:
    """May this C2 candidate near an accepted bounce frame become the bounce?

    "other" may (no rule could place it); a glass or mesh call only on the
    bounce frame itself (+-1): a wall contact 2 or 3 frames later is the
    usual padel sequence (floor, then back glass) and is kept beside the
    bounce. A type the flight fit chose with a good joint fit is not
    overruled by an image cue.
    """
    if c.get("type_source") == "flight":
        return False
    return c["type"] == "other" or (c["type"] in ("glass", "mesh") and abs(c["frame"] - frame) <= 1)


def add_far_bounces(contacts: list[dict], windows: list[dict], track: dict, homography_at, camera_at,
                    players_by_frame: dict, fps: float, describe) -> tuple[list[dict], list[dict]]:
    """(contacts with the accepted far bounces, one report per searched window).

    contacts are C2's described candidates with the flight evidence (frame order).
    """
    hits = [c["frame"] for c in contacts if c["type"] in HIT_TYPES]
    reports = []
    for win in (w for w in windows if w["needs_bounce"]):
        evidence = best_in_window(win, track, hits, homography_at, camera_at, players_by_frame, fps)
        ok = accepted(evidence)
        reports.append({"window": [win["start"], win["end"]], "receiver_hit": win["receiver_hit"], "accepted": ok,
                        "best": None if evidence is None else {k: evidence[k] for k in ("frame", "kick_mps", "floor_m")}})
        if not ok:
            continue
        speed = float(np.linalg.norm(evidence["velocities"][0] + evidence["velocities"][1]) / 2)
        same = [c for c in contacts if abs(c["frame"] - evidence["frame"]) <= SAME_MOMENT_FRAMES]
        retype = next((c for c in same if may_retype(c, evidence["frame"])), None)
        walls_after = [c for c in same if c["type"] in ("glass", "mesh") and c["frame"] > evidence["frame"] + 1]
        if retype is not None:
            retype["frame_c2"], retype["ball_px_c2"] = retype["frame"], retype["ball_px"]
            retype["frame"], retype["ball_px"] = evidence["frame"], evidence["ball_px"]
            as_floor(retype, win, evidence, speed)
            reports[-1]["how"] = "retyped a C2 candidate"
        elif not same or len(walls_after) == len(same):
            c = new_candidate(track, evidence, describe)
            c["wrist_swing"] = wrist_swing(None, c["frame"], players_by_frame)
            contacts.append(as_floor(c, win, evidence, speed))
            reports[-1]["how"] = "new candidate"
        else:
            reports[-1].update(accepted=False, how=f"left alone: a {same[0]['type']} candidate at {same[0]['frame']}")
    return sorted(contacts, key=lambda c: c["frame"]), reports
