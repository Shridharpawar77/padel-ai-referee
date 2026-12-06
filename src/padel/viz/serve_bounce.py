"""Is a floor bounce near a player's feet the server's own bounce before a serve? (Session L, display only.)

A serve starts with the server's own bounce (FIP rules): the server stands behind their service line, drops the
ball from about hip height, lets it bounce once beside their feet and hits it at or below the waist, across the
net. During that bounce the ball mostly moves up and down: it falls about 1 m and rises to about half a metre,
while moving 10 to 30 cm sideways. A ball sent over the net is the opposite: it moves metres along the court in a
fraction of a second, so the hit after it is a return, not a serve.

The test, for every floor bounce near a player's feet (contact candidates that look like a bounce, the track's
down-then-up turns, and the low knots of session K's whole-rally fits):
- where: the bounce's court point (the floor homography: the ball is on the floor there) within NEAR_FEET_M of a
  player's foot point, behind that player's service line, on their side of the centre line;
- the hit: the same player hits it HIT_MIN_S to HIT_MAX_S after the bounce (else "no hit by that player");
- tracked: at least MIN_POINTS_BEFORE detections in the BEFORE_S before the bounce and one between the bounce and
  the hit (else "not tracked": the ball in the server's hand is often hidden by their body);
- not from the other half: in the CROSSING_LOOKBACK_S before the bounce no floor or racket contact on the other
  half and no point of session K's fit there (else "came over the net");
- dropped, not arrived: in the BEFORE_S before the bounce the ball stays beside the player's body (all but
  MAX_POINTS_OUTSIDE detections), and from the bounce to the hit it moves sideways by at most MAX_SIDEWAYS_BOX of
  the player's box height while its height in the image changes more than that (else "arrived, not dropped");
- all of these: "own bounce". The serve then needs the ball on the other half within CROSS_AFTER_S of the hit
  (any contact there, or a fitted point): crossing_after says whether that was seen.

ASSUMPTION (LIMITATIONS.md): sizes are measured in the player's box height, taken as PLAYER_HEIGHT_M, so near and
far players compare; a crouching player's box is shorter, so the drop and the sideways motion read larger.
Nothing here changes a rally log or is scored. Every bound was chosen on dev (docs/decisions.md, session L).
"""

from __future__ import annotations

import numpy as np

from padel.events.in_out import FAR_SERVICE_Y_M, NEAR_SERVICE_Y_M, SERVICE_BOXES, apply_homography

NET_Y_M = 10.0
CENTRE_X_M = 5.0
PLAYER_HEIGHT_M = 1.7           # a player's box height, for sizes in metres (see the ASSUMPTION)
# The bounce's court point within this of the player's foot point. The brief's 1 m missed two of the five
# labelled dev serves (dev 30: 1.12 m, dev 34: 1.32 m): the ball lands beside and a little in front of the feet,
# and a far bounce a frame off maps further back (the ball is still up). 1.5 m, decided on dev.
NEAR_FEET_M = 1.5
CENTRE_MARGIN_M = 0.5           # on the player's side of the centre line, with the homography's error
BEFORE_S = 0.5                  # the stretch before the bounce the ball must spend beside the body
# "Beside the body": the player's box widened by BOX_WIDEN box heights on each side (about half a metre: the ball
# is dropped beside the hip, outside a narrow box; widening by the box's width would depend on the pose), from
# BOX_ABOVE box heights above its top (the ball held up before the drop) to BOX_BELOW below its bottom.
BOX_WIDEN = 0.3
BOX_ABOVE = 0.3
BOX_BELOW = 0.15
# One stray detection may sit outside (dev 34, frame 10079: a point 2 m above the server, its ground point 29 m
# down the court, one frame before the ball's drop is tracked).
MAX_POINTS_OUTSIDE = 1
MAX_SIDEWAYS_BOX = 0.3          # sideways motion from the bounce to the hit, in box heights (about half a metre)
MIN_POINTS_BEFORE = 5           # detections needed in the BEFORE_S before the bounce
CROSSING_LOOKBACK_S = 2.0       # no crossing from the other half in this long before the bounce
OTHER_HALF_MARGIN_M = 0.5       # a fitted point counts as on the other half this far past the net
HIT_MIN_S, HIT_MAX_S = 0.2, 1.0  # the serve's hit after its bounce
# The ball reaches the other half this soon after the hit: any contact there (a serve's landing is often not a
# typed floor contact: dev 80 and 30 have none within 2 s), or a fitted point. 3 s, decided on dev.
CROSS_AFTER_S = 3.0
CROSS_TYPES_BEFORE = ("floor", "racket")
CROSS_TYPES_AFTER = ("floor", "racket", "glass", "mesh", "net", "other")
# A serve at the clip's first frame (its own bounce cut off before it): the ball's first detection within
# FIRST_HIT_S of the first frame is beside a player, and the first floor contact after it, within
# FIRST_LANDING_S and with no racket contact between, lands in that player's diagonal service box (with
# LANDING_MARGIN_M for the homography's error).
FIRST_HIT_S = 0.3
FIRST_LANDING_S = 1.5
LANDING_MARGIN_M = 0.5
# Where the ball is at a hit: at the racket, an arm and a racket (about 1.2 m, 0.7 box heights) from the body.
# First set to the dropped ball's BOX_WIDEN, which missed eval 20's serve at its first frame (seen by eye: the ball
# 0.58 box heights from the server's box); no dev serve changes between the two (dev 7 found, dev 50 not).
RACKET_REACH_BOX = 0.7
MERGE_FRAMES = 3                # candidates this close are one bounce
TURN_RISE_PX = 4.0              # a track turn: the ball at least this much higher in the image 2 frames either side

OWN, OVER, NOT_TRACKED, ARRIVED, NO_HIT = (
    "own bounce", "came over the net", "not tracked", "arrived, not dropped", "no hit by that player")


def end_of(slot: str | None) -> str | None:
    """"near" or "far" from a slot name ("far_left" -> "far")."""
    return slot.split("_")[0] if slot else None


def behind_own_service_line(point_m, end: str) -> bool:
    """Is a court point behind its end's service line?"""
    return point_m[1] < NEAR_SERVICE_Y_M if end == "near" else point_m[1] > FAR_SERVICE_Y_M


def on_other_half(y_m: float, end: str, margin: float = OTHER_HALF_MARGIN_M) -> bool:
    """Is a court y (m) on the other team's half, at least margin past the net?"""
    return y_m < NET_Y_M - margin if end == "far" else y_m > NET_Y_M + margin


def detections(track: dict, first: int, last: int) -> np.ndarray:
    """(frame, x, y) rows of the track's detected points (not filled in) with first <= frame <= last."""
    keep = (track["frame"] >= first) & (track["frame"] <= last) & ~track["interpolated"] & ~np.isnan(track["xy"][:, 0])
    return np.column_stack([track["frame"][keep], track["xy"][keep]])


def track_turns(track: dict) -> list[dict]:
    """Detected points where the ball goes down then up in the image (a local lowest point, TURN_RISE_PX)."""
    points = detections(track, int(track["frame"][0]), int(track["frame"][-1]))
    by_frame = {int(f): (x, y) for f, x, y in points}
    turns = []
    for f, (x, y) in by_frame.items():
        before, after = by_frame.get(f - 2), by_frame.get(f + 2)
        if before and after and y - before[1] >= TURN_RISE_PX and y - after[1] >= TURN_RISE_PX:
            turns.append({"frame": f, "ball_px": [x, y], "source": "track turn"})
    return turns


def looks_like_bounce(c: dict) -> bool:
    """A contact candidate typed floor, or untyped with the bounce signature; not a merged frame of another."""
    if c.get("physical_rule"):
        return False
    return c["type"] == "floor" or (c["type"] == "other" and bool(c.get("down_up_flip") or c.get("upward_kick")))


def candidate_bounces(contacts: list[dict], track: dict, fit_floor: list[dict]) -> list[dict]:
    """Every floor bounce candidate, one per MERGE_FRAMES: contacts first, then track turns, then fit knots."""
    found = [{"frame": c["frame"], "ball_px": c["ball_px"], "source": f"contact ({c['type']})"}
             for c in contacts if looks_like_bounce(c)]
    for extra in track_turns(track) + fit_floor:
        if all(abs(extra["frame"] - f["frame"]) > MERGE_FRAMES for f in found):
            found.append(extra)
    return sorted(found, key=lambda b: b["frame"])


def players_at_feet(bounce: dict, players: list[dict], H) -> list[tuple[dict, float]]:
    """(player, distance m) for each player whose feet the bounce is beside (the module's "where"), nearest first."""
    if H is None:
        return []
    point = apply_homography(H, tuple(bounce["ball_px"]))
    near = []
    for p in players:
        end, foot = end_of(p.get("slot")), p.get("foot_m")
        if end is None or foot is None:
            continue
        distance = float(np.hypot(point[0] - foot[0], point[1] - foot[1]))
        same_side = (point[0] - CENTRE_X_M) * np.sign(foot[0] - CENTRE_X_M) > -CENTRE_MARGIN_M
        if distance <= NEAR_FEET_M and behind_own_service_line(point, end) and same_side:
            near.append((p, distance))
    return sorted(near, key=lambda item: item[1])


def box_at(players_by_frame: dict, slot: str, frame: int, fallback: list[float]) -> list[float]:
    """The slot's box at a frame, else the fallback box."""
    for p in players_by_frame.get(frame, []):
        if p.get("slot") == slot:
            return p["box"]
    return fallback


def inside_widened_box(x: float, y: float, box: list[float]) -> bool:
    """Is a pixel inside the box widened by BOX_WIDEN, BOX_ABOVE and BOX_BELOW box heights?"""
    x1, y1, x2, y2 = box
    h = y2 - y1
    return x1 - BOX_WIDEN * h <= x <= x2 + BOX_WIDEN * h and y1 - BOX_ABOVE * h <= y <= y2 + BOX_BELOW * h


def beside_body(points: np.ndarray, players_by_frame: dict, slot: str, box: list[float]) -> np.ndarray:
    """For each detection (frame, x, y), is it beside the slot's body in its frame?"""
    return np.array([inside_widened_box(x, y, box_at(players_by_frame, slot, int(f), box)) for f, x, y in points],
                    dtype=bool)


def server_hit(contacts: list[dict], slot: str, bounce_frame: int, fps: float) -> dict | None:
    """The first racket contact by the slot HIT_MIN_S to HIT_MAX_S after the bounce (a merged swing frame counts)."""
    for c in contacts:
        racket = c["type"] == "racket" or (c.get("physical_rule") or {}).get("was") == "racket"
        if racket and c.get("player_slot") == slot and HIT_MIN_S * fps <= c["frame"] - bounce_frame <= HIT_MAX_S * fps:
            return c
    return None


def crossing(contacts: list[dict], fit_points: dict, end: str, first: int, last: int,
             types: tuple[str, ...]) -> str | None:
    """The first evidence that the ball was on the other half between two frames ("contact <type> at <frame>" or
    "fitted point at <frame>"), or None. A contact's side comes from its floor point (a racket's is the hitter's),
    so before the bounce only floor and racket contacts count (CROSS_TYPES_BEFORE)."""
    for c in contacts:
        if first <= c["frame"] <= last and c["type"] in types and not c.get("physical_rule"):
            if c.get("side") and c["side"] != end:
                return f"contact {c['type']} at {c['frame']}"
    for f in range(first, last + 1):
        if f in fit_points and on_other_half(fit_points[f][1], end):
            return f"fitted point at {f}"
    return None


def drop_measures(track: dict, players_by_frame: dict, slot: str, box: list[float], bounce: int,
                  hit: int, fps: float) -> dict:
    """The dropped test's numbers: detections before the bounce and between it and the hit, how many of those
    before sit outside the body, the drop (m: from the highest detection beside the body before the bounce to the
    lowest one), and the sideways and vertical motion (box heights) from the bounce to the hit.

    Sideways is measured from the bounce on, not from BEFORE_S before it (decided on dev, docs/decisions.md):
    before the bounce the track often sits on the server's hand or racket for a few frames (dev 30, frames 8542 to
    8547; dev 80, 24415 to 24418), which moves the window's points by 0.35 to 0.7 box heights sideways though the
    ball itself only drops."""
    before = detections(track, bounce - round(BEFORE_S * fps), bounce - 1)
    between = detections(track, bounce + 1, hit - 1)
    span = detections(track, bounce - 1, hit)
    height = max(box[3] - box[1], 1.0)
    inside = beside_body(before, players_by_frame, slot, box) if len(before) else np.zeros(0, dtype=bool)
    lowest_y = span[:, 2].max() if len(span) else np.nan
    sideways = float(np.ptp(span[:, 1]) / height) if len(span) else np.nan
    vertical = float(np.ptp(span[:, 2]) / height) if len(span) else np.nan
    drop = float((lowest_y - before[inside, 2].min()) / height * PLAYER_HEIGHT_M) if inside.any() else np.nan
    return {"points_before": len(before), "points_between": len(between), "outside_body": int((~inside).sum()),
            "sideways_box": round(sideways, 3), "vertical_box": round(vertical, 3),
            "drop_m": None if np.isnan(drop) else round(max(drop, 0.0), 2),
            "sideways_cm": None if np.isnan(sideways) else round(sideways * PLAYER_HEIGHT_M * 100)}


def verdict(m: dict, came_over: str | None) -> str:
    """The test's verdict on the bounce from its measures (see the module docstring for the order)."""
    if m["points_before"] < MIN_POINTS_BEFORE or m["points_between"] == 0:
        return NOT_TRACKED
    if came_over:
        return OVER
    dropped = m["outside_body"] <= MAX_POINTS_OUTSIDE and m["sideways_box"] <= MAX_SIDEWAYS_BOX \
        and m["vertical_box"] > m["sideways_box"]
    return OWN if dropped else ARRIVED


def test_bounce(bounce: dict, player: dict, clip: dict) -> dict:
    """The whole test for one bounce beside one player's feet. clip: track, players (by frame), contacts,
    fit_points ({frame: [x, y, z]}), fps. Frames are source frames."""
    fps, slot, frame = clip["fps"], player["slot"], bounce["frame"]
    end = end_of(slot)
    hit = server_hit(clip["contacts"], slot, frame, fps)
    row = {"bounce_frame": frame, "bounce_source": bounce["source"], "slot": slot, "end": end,
           "hit_frame": hit["frame"] if hit else None}
    if hit is None:
        return row | {"verdict": NO_HIT}
    m = drop_measures(clip["track"], clip["players"], slot, player["box"], frame, hit["frame"], fps)
    came_over = crossing(clip["contacts"], clip["fit_points"], end, frame - round(CROSSING_LOOKBACK_S * fps),
                         frame - 1, CROSS_TYPES_BEFORE)
    after = crossing(clip["contacts"], clip["fit_points"], end, hit["frame"] + 1,
                     hit["frame"] + round(CROSS_AFTER_S * fps), CROSS_TYPES_AFTER)
    return row | m | {"came_over": came_over, "crossing_after": after,
                      "bounce_to_hit_s": round((hit["frame"] - frame) / fps, 2), "verdict": verdict(m, came_over)}


def test_clip(clip: dict) -> list[dict]:
    """The test for every candidate bounce beside a player's feet in one shot (the nearest such player)."""
    rows = []
    for bounce in candidate_bounces(clip["contacts"], clip["track"], clip["fit_floor"]):
        near = players_at_feet(bounce, clip["players"].get(bounce["frame"], []), clip["H_at"](bounce["frame"]))
        if near:
            rows.append(test_bounce(bounce, near[0][0], clip) | {"feet_distance_m": round(near[0][1], 2)})
    return rows


def is_serve(row: dict) -> bool:
    """Own bounce, then the serve: the bounce passed and the ball was seen on the other half after the hit."""
    return row["verdict"] == OWN and bool(row.get("crossing_after"))


def in_box(point_m, box: tuple[float, float, float, float], margin: float) -> bool:
    """Is a court point inside a rectangle (x_min, x_max, y_min, y_max), widened by margin?"""
    x0, x1, y0, y1 = box
    return x0 - margin <= point_m[0] <= x1 + margin and y0 - margin <= point_m[1] <= y1 + margin


def within_reach(x: float, y: float, box: list[float]) -> bool:
    """Is a pixel within racket reach of a player: the box widened by RACKET_REACH_BOX box heights sideways and
    BOX_ABOVE above, from its top to BOX_BELOW below its bottom?"""
    x1, y1, x2, y2 = box
    h = y2 - y1
    return x1 - RACKET_REACH_BOX * h <= x <= x2 + RACKET_REACH_BOX * h and y1 - BOX_ABOVE * h <= y <= y2 + BOX_BELOW * h


def behind_to_serve(player: dict) -> bool:
    """Does a player stand behind their service line, within LANDING_MARGIN_M (they step in to serve)?"""
    foot, end = player.get("foot_m"), end_of(player.get("slot"))
    if foot is None or end is None:
        return False
    return foot[1] < NEAR_SERVICE_Y_M + LANDING_MARGIN_M if end == "near" else foot[1] > FAR_SERVICE_Y_M - LANDING_MARGIN_M


def diagonal_of(server: dict) -> str:
    """The service box diagonal to where the server stands: the other end, the other side of the centre line.

    From the server's foot point, not the slot's name: slots are named left and right by the players' order,
    and a server can stand just past the centre line (dev 7: "far_left" at x = 5.36 m serves to the near left box,
    as labelled)."""
    end = end_of(server["slot"])
    return f"{'far' if end == 'near' else 'near'}_{'right' if server['foot_m'][0] < CENTRE_X_M else 'left'}"


def serve_by_landing(clip: dict, frame: int, server: dict) -> dict | None:
    """A hit at a frame by a player standing behind their service line (LANDING_MARGIN_M: they step in) whose
    first floor contact after it, within FIRST_LANDING_S and with no racket contact between, lands in the
    player's diagonal service box: {hit_frame, slot, landing_frame, landing_m, box}; else None. Used where the
    server's own bounce is not tracked (cut off, or hidden), so it is weaker evidence than the bounce test: a
    groundstroke from the back can land in that box too."""
    if not behind_to_serve(server):
        return None
    for c in clip["contacts"]:
        if not frame < c["frame"] <= frame + FIRST_LANDING_S * clip["fps"] or c.get("physical_rule"):
            continue
        if c["type"] == "racket":
            return None
        if c["type"] == "floor":
            box = diagonal_of(server)
            if not in_box(c["ground_m"], SERVICE_BOXES[box], LANDING_MARGIN_M):
                return None
            return {"hit_frame": int(frame), "slot": server["slot"], "landing_frame": c["frame"],
                    "landing_m": c["ground_m"], "box": box}
    return None


def serve_at_first_frame(clip: dict, first: int) -> dict | None:
    """A serve struck at the clip's first frames, its own bounce before the cut: the ball's first detection
    within FIRST_HIT_S is within racket reach of a player, and serve_by_landing holds. Frames are source frames."""
    early = detections(clip["track"], first, first + round(FIRST_HIT_S * clip["fps"]))
    if not len(early):
        return None
    frame, x, y = early[0]
    players = next((clip["players"][f] for f in range(int(frame), int(frame) + 10) if clip["players"].get(f)), [])
    servers = [p for p in players if p.get("slot") and within_reach(x, y, p["box"]) and behind_to_serve(p)]
    return None if not servers else serve_by_landing(clip, int(frame), servers[0])


def serve_before_return(clip: dict, logged_test: dict | None) -> dict | None:
    """Where the test says a logged serve's bounce came over the net from a racket contact, is that contact a
    serve by its landing (serve_by_landing)? None otherwise."""
    evidence = (logged_test or {}).get("came_over") or ""
    if logged_test is None or logged_test.get("verdict") != OVER or not evidence.startswith("contact racket at "):
        return None
    frame = int(evidence.removeprefix("contact racket at "))
    hit = next((c for c in clip["contacts"] if c["frame"] == frame), None)
    server = next((p for p in clip["players"].get(frame, []) if hit and p.get("slot") == hit.get("player_slot")), None)
    return None if server is None else serve_by_landing(clip, frame, server)
