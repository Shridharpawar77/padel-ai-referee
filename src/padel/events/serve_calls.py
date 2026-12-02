"""Find the serve among a shot's contacts and make the four serve-check calls from pipeline data.

A serve (FIP rules) is the server bouncing the ball behind their service
line, near their own feet, then striking it at or below the waist; its first
floor contact beyond the net must land in the diagonal service box. So a
serve is proposed only when both are seen:
1. a self-bounce: a bounce beside the server's feet in the image, from a
   ball arriving slowly (dropped, not struck across the net);
2. then, with no other hit between, a racket contact by that player, who
   stood behind the service line at the bounce, low: the ball at most
   LOW_HIT_MARGIN_M above their hips.
Otherwise the rally starts mid-point and the log says so instead of
proposing a serve (C2's rule, "the first racket contact behind the service
line", fired on back-court groundstrokes in 43 of 46 shots).

The checks themselves are session B's (padel.events.serve), except the
waist check, which is made in 3D when heights are known (below).

ASSUMPTION (heights at the serve, LIMITATIONS.md): one camera. The ball's
height at the hit is where its camera ray meets the vertical plane across the
court through the server's foot point (a ball 0.5 m in front of or behind the
feet moves that height by about 0.1 to 0.2 m); the hip height is the hip
keypoints lifted onto that same plane. Both rest on C2's camera, and lifted
heights read 10 to 20% low on it, a bias the comparison largely cancels.
"""

from __future__ import annotations

import math

import numpy as np

from padel.court.camera import Camera, intersect_plane
from padel.events.decision import binary_call
from padel.events.in_out import (FAR_SERVICE_Y_M, NEAR_SERVICE_Y_M, SERVICE_BOXES, court_point_call, court_sigma,
                                 diagonal_box, normal_cdf)
from padel.events.serve import (COCO_LEFT_HIP, COCO_RIGHT_HIP, behind_line_probability, bounce_behind_line_call,
                                below_waist_call, lands_in_box_call, not_seen_call, serve_verdict,
                                server_behind_line_call)
from padel.io.event_log import Call

# The server bounces the ball and strikes it within about 1.5 s (FIP: the ball
# must be bounced before the serve); look that far back for the bounce.
SERVE_BOUNCE_LOOKBACK_FRAMES = 45
# The self-bounce is judged in the image, against the server's box: the floor
# homography maps a far-court ball 0.3 m above the floor about 1.3 m too far
# (dev shots 9 and 11: "bounces" 2 to 3 m behind far servers who stood 2 m in
# front of the wall), so court metres cannot say "near the feet" there. The
# ball lands beside the feet: within SELF_BOUNCE_SIDE_BOX box heights of the
# box sideways (about 1 m for a 1.7 m player) and within SELF_BOUNCE_FEET_BOX
# box heights of its bottom edge: the bounce frame can be a frame off (the
# ball then 0.3 to 0.5 m up) and the ball may land half a metre in front of or
# behind the feet. 0.25 missed the far servers of dev shots 9 and 32 (ball
# 0.4 box heights above the box's bottom at the bounce candidate).
SELF_BOUNCE_SIDE_BOX = 0.6
SELF_BOUNCE_FEET_BOX = 0.5
# A ball dropped from shoulder height (about 1.5 m) lands at about 5.4 m/s; a
# groundstroke from across the net arrives at 10 to 25 m/s. 8 m/s is 0.27 m
# per frame, about 0.15 of a 1.75 m player's height per frame, measured in the
# image (C2's speed before the candidate): the flight's arrival speed is not
# used, because its part along the camera's line of sight is poorly seen.
SELF_BOUNCE_MAX_SPEED_BOX = 0.15
# The proposal needs a low hit: the ball at most this far above the hips. A
# serve a little above the waist is still a serve (a fault), so the margin is
# generous; an overhead or a volley is a metre or more above the hips.
LOW_HIT_MARGIN_M = 0.3
# Height uncertainty (m) of a ball placed on the plane through the server's
# feet (see the ASSUMPTION), and of a hip keypoint lifted onto it (RTMPose
# hips wander by about 8 px, about 5 cm at the near baseline; the foot
# point's 10 cm error along y moves the lifted hips by a few cm more).
CAMERA_LIFT_SIGMA_M = 0.15
HIP_HEIGHT_SIGMA_M = 0.08
MIN_KEYPOINT_SCORE = 0.3        # the same bar as the ankles and wrists
COCO_LEFT_ANKLE, COCO_RIGHT_ANKLE = 15, 16


def player_in_slot(players: list[dict], slot: str | None) -> dict | None:
    """The tracked player holding a slot in one frame, or None."""
    return next((p for p in players if slot and p.get("slot") == slot), None)


def behind_service_line(foot_m, end: str) -> bool:
    """Is a foot point behind its own end's service line (y below 3.05 m near, above 16.95 m far)?"""
    return foot_m is not None and (foot_m[1] < NEAR_SERVICE_Y_M if end == "near" else foot_m[1] > FAR_SERVICE_Y_M)


def floor_point(c: dict) -> list[float]:
    """A floor contact's court point: the flight's landing point where used, else the homography's ground point."""
    return c["landing_m"] if c.get("landing_m") is not None else c["ground_m"]


def lifted_height(camera: Camera | None, pixel, foot_y: float) -> float | None:
    """Height (m) where a pixel's camera ray meets the plane y = foot_y (see the ASSUMPTION)."""
    if camera is None:
        return None
    origin, direction = camera.ray(pixel)
    point = intersect_plane(origin, direction, np.array([0.0, 1.0, 0.0]), foot_y)
    return None if point is None else float(point[2])


def hip_height_m(server: dict | None, camera: Camera | None) -> float | None:
    """The server's mean hip height (m), both confident hip keypoints lifted onto their foot plane."""
    if server is None or not server.get("kpts") or server.get("foot_m") is None:
        return None
    heights = [lifted_height(camera, server["kpts"][k][:2], float(server["foot_m"][1]))
               for k in (COCO_LEFT_HIP, COCO_RIGHT_HIP) if server["kpts"][k][2] >= MIN_KEYPOINT_SCORE]
    heights = [h for h in heights if h is not None]
    return float(np.mean(heights)) if heights else None


def hit_height(hit: dict, server: dict | None, camera: Camera | None) -> float | None:
    """Ball height (m) at the hit by the same lift as the hips (see the ASSUMPTION), or None.

    The lift reads heights 10 to 20% low on this camera (noses at 1.2 to 1.4 m,
    LIMITATIONS.md); lifting the ball and the hips the same way makes that
    bias largely cancel in the comparison. A flight's own 3D height is kept
    beside it as evidence (flight_height_m), not mixed into the comparison.
    """
    if server is None or server.get("foot_m") is None:
        return None
    return lifted_height(camera, hit["ball_px"], float(server["foot_m"][1]))


def flight_height(hit: dict) -> float | None:
    """The ball's fitted 3D height at the hit (m) where the flight's answer is used, else None."""
    if hit.get("type_source") == "flight" and hit.get("point_m") is not None:
        return round(float(hit["point_m"][2]), 3)
    return None


def arrives_slowly(bounce: dict, server: dict) -> bool | None:
    """Is the ball arriving at a bounce slow enough to have been dropped (image speed in the server's
    box heights per frame)? None when the speed is unknown.

    The speed is the median of the ball's last 3 single-frame steps
    (padel.events.contacts.arrival_step_px), not C2's 3-frame window: before
    a serve the track often sits on the server's raised racket or hand, and
    one such point made dev shot 80's dropped ball (frame 24421) arrive at
    0.26 box heights per frame and its serve was rejected; the median says
    0.10. Older contact files without it fall back to the window's speed.
    """
    speed = bounce.get("arrival_step_px", bounce.get("speed_before_px"))
    if speed is None:
        return None
    height = max(server["box"][3] - server["box"][1], 1.0)
    return speed / height <= SELF_BOUNCE_MAX_SPEED_BOX


def beside_the_feet(ball_px, server: dict) -> bool:
    """Is a ball pixel beside the server's feet in the image (see SELF_BOUNCE_SIDE_BOX)?"""
    x1, y1, x2, y2 = server["box"]
    height = max(y2 - y1, 1.0)
    sideways = max(x1 - ball_px[0], 0.0, ball_px[0] - x2)
    return sideways <= SELF_BOUNCE_SIDE_BOX * height and abs(ball_px[1] - y2) <= SELF_BOUNCE_FEET_BOX * height


def looks_like_a_bounce(c: dict) -> bool:
    """A floor contact, or a candidate C2's rules could not place ("other") with the bounce signature
    (the vertical image velocity flips or kicks upwards): near a far wall the rules miss bounces.

    A contact a physical rule retyped (padel.events.physical_rules) is a second
    frame of a kept hit or bounce, never a bounce of its own: without this, the
    merged frames of a serve's swing became its "self-bounce" (dev shot 59, 17513).
    """
    if c.get("physical_rule"):
        return False
    return c["type"] == "floor" or (c["type"] == "other" and (c.get("down_up_flip") or c.get("upward_kick")))


def self_bounce(contacts: list[dict], hit: dict, server_at) -> tuple[dict | None, str]:
    """The server's own bounce before a hit (the module's rule 1), or (None, why not)."""
    before = [c for c in contacts if hit["frame"] - SERVE_BOUNCE_LOOKBACK_FRAMES <= c["frame"] < hit["frame"]]
    if any(c["type"] in ("racket", "player") for c in before):
        before = before[max(i for i, c in enumerate(before) if c["type"] in ("racket", "player")) + 1:]
    bounces = [c for c in before if looks_like_a_bounce(c)]
    if not bounces:
        return None, "no bounce before the hit"
    bounce, server = bounces[-1], server_at(bounces[-1]["frame"])
    if server is None or not beside_the_feet(bounce["ball_px"], server):
        return None, "bounce not beside the server's feet"
    slow = arrives_slowly(bounce, server)
    if not slow:
        return None, "ball arrives too fast for a dropped ball" if slow is False else "arrival speed unknown"
    return bounce, ""


def find_serve(contacts: list[dict], players_by_frame: dict, camera_at) -> tuple[dict | None, list[str]]:
    """The serve (a racket contact with its self-bounce and heights attached), or (None, why each hit is not one).

    The server must stand behind the service line at the self-bounce (when
    they stand still); their foot at the hit, where they step into the
    serve, is judged by the server_behind_line call, not here. camera_at(frame)
    gives the trusted camera near a frame (or None).
    """
    reasons = []
    for hit in (c for c in contacts if c["type"] == "racket" and c.get("player_slot")):
        slot, frame = hit["player_slot"], hit["frame"]
        end, server = slot.split("_")[0], player_in_slot(players_by_frame.get(frame, []), slot)
        server_at = lambda f: player_in_slot(players_by_frame.get(f, []), slot)  # noqa: E731 (one line, used twice)
        bounce, why = self_bounce(contacts, hit, server_at)
        if bounce is None:
            reasons.append(f"{frame}: {why}")
            continue
        if not behind_service_line((server_at(bounce["frame"]) or {}).get("foot_m"), end):
            reasons.append(f"{frame}: server not behind the service line at the bounce")
            continue
        height = hit_height(hit, server, camera_at(frame))
        hips = hip_height_m(server, camera_at(frame))
        if height is None or hips is None or height > hips + LOW_HIT_MARGIN_M:
            reasons.append(f"{frame}: hit not seen low (ball {height}, hips {hips})")
            continue
        return {**hit, "self_bounce": bounce, "hit_height_m": round(height, 3), "hip_height_m": round(hips, 3),
                "flight_height_m": flight_height(hit)}, reasons
    return None, reasons or ["no racket contact"]


def ankle_court_points(server: dict | None, camera: Camera | None, ankle_height_m: float) -> list[list[float]]:
    """Court (x, y) in metres of each confident ankle, its camera ray met with the plane z = ankle_height_m.

    ASSUMPTION (LIMITATIONS.md): the foot is on the floor. A foot lifted in
    the step into the serve maps further from the camera than it stands.
    """
    if server is None or camera is None or not server.get("kpts"):
        return []
    points = []
    for k in (COCO_LEFT_ANKLE, COCO_RIGHT_ANKLE):
        if server["kpts"][k][2] >= MIN_KEYPOINT_SCORE:
            origin, direction = camera.ray(server["kpts"][k][:2])
            point = intersect_plane(origin, direction, np.array([0.0, 0.0, 1.0]), ankle_height_m)
            if point is not None:
                points.append([round(float(point[0]), 3), round(float(point[1]), 3)])
    return points


def server_behind_line_3d(frame: int, server: dict | None, camera: Camera | None, end: str, cfg: dict,
                          threshold: float) -> Call:
    """FIP: both feet behind the service line at the serve. Judged by the front foot itself: the ankle
    nearer the net, placed by the camera (ankle_court_points), plus the shoe's reach past the ankle.

    Without a camera or both ankles' keypoints, B's call on the ankle midpoint
    through the floor homography (padel.events.serve.server_behind_line_call).
    """
    ankles = ankle_court_points(server, camera, cfg["ankle_height_m"])
    if len(ankles) < 2:
        return server_behind_line_call(frame, server.get("foot_m") if server else None, end, cfg, threshold)
    towards_net = 1.0 if end == "near" else -1.0
    front = max(ankles, key=lambda point: towards_net * point[1])
    front_y = front[1] + towards_net * cfg["toe_ahead_of_ankle_m"]
    evidence = {"frame": frame, "ankles_m": ankles, "front_ankle_m": front, "front_foot_y_m": round(front_y, 3),
                "sigma_m": cfg["front_foot_sigma_m"], "method": "camera: front ankle",
                "assumption": "the feet are on the floor; one camera"}
    p = behind_line_probability(front_y, cfg["front_foot_sigma_m"], end)
    return binary_call("server_behind_line", p, ("yes", "no"), threshold, evidence)


def below_waist_3d(serve: dict, threshold: float) -> Call:
    """P(the ball is at or below the hips at the hit), from the heights in metres (see the ASSUMPTION)."""
    sigma = math.hypot(CAMERA_LIFT_SIGMA_M, HIP_HEIGHT_SIGMA_M)
    p = normal_cdf((serve["hip_height_m"] - serve["hit_height_m"]) / sigma)
    evidence = {"frame": serve["frame"], "contact_px": serve["ball_px"], "ball_height_m": serve["hit_height_m"],
                "hip_height_m": serve["hip_height_m"], "sigma_m": round(sigma, 3), "method": "3d",
                "height_source": "camera_lift", "flight_height_m": serve["flight_height_m"],
                "assumption": "one camera; the ball and the hips lifted onto the plane across the court through the "
                              "server's feet"}
    return binary_call("below_waist", p, ("yes", "no"), threshold, evidence)


def first_bounce_beyond_net(contacts: list[dict], serve: dict, end: str) -> dict | None:
    """The serve's first floor contact on the receivers' side, before any other hit (None if not seen)."""
    for c in contacts:
        if c["frame"] <= serve["frame"]:
            continue
        if c["type"] in ("racket", "player"):
            return None
        if c["type"] == "floor" and c["side"] != end:
            return c
    return None


def landing_call(landing: dict | None, serve: dict, H, sigma_px: float, sigma_m_of, threshold: float) -> Call:
    """lands_in_box: from the flight's landing point where used, else B's homography call."""
    if landing is None:
        return not_seen_call("lands_in_box", serve["frame"], "serve bounce not seen")
    if landing.get("landing_m") is None:
        return lands_in_box_call(landing["frame"], tuple(landing["ball_px"]), H, sigma_px, serve["player_slot"],
                                 threshold)
    box = diagonal_box(serve["player_slot"])
    return court_point_call("lands_in_box", landing["frame"], tuple(landing["landing_m"]), sigma_m_of(landing),
                            SERVICE_BOXES[box], threshold, answers=("yes", "no"),
                            evidence={"box": box, "point_source": "flight"})


def serve_calls(serve: dict, contacts: list[dict], server: dict | None, H, camera: Camera | None, cfg: dict,
                sigma_px: float, sigma_m_of, threshold: float) -> tuple[dict[str, Call], Call]:
    """The four check calls and the verdict for a proposed serve.

    camera is the trusted camera at the serve (or None); sigma_m_of(contact)
    gives a flight landing point's sigma (m) in x and y.
    """
    frame, slot = serve["frame"], serve["player_slot"]
    end = slot.split("_")[0]
    checks = {"below_waist": below_waist_3d(serve, threshold)}
    bounce = serve["self_bounce"]
    point = floor_point(bounce)
    sigma_y = sigma_m_of(bounce)[1] if bounce.get("landing_m") is not None else \
        court_sigma(H, tuple(bounce["ball_px"]), sigma_px)[1]
    checks["bounce_behind_line"] = bounce_behind_line_call(bounce["frame"], point, sigma_y, end, threshold)
    checks["server_behind_line"] = server_behind_line_3d(frame, server, camera, end, cfg, threshold)
    landing = first_bounce_beyond_net(contacts, serve, end)
    checks["lands_in_box"] = landing_call(landing, serve, H, sigma_px, sigma_m_of, threshold)
    between = [c for c in contacts if frame < c["frame"] < (landing["frame"] if landing else frame)]
    after = [c for c in contacts if landing and c["frame"] > landing["frame"]][:1]
    verdict = serve_verdict(frame, checks, touched_net=any(c["type"] == "net" for c in between),
                            mesh_after_bounce=bool(after and after[0]["type"] == "mesh"))
    return checks, verdict


def image_waist_call(serve: dict, server: dict | None, cfg: dict, threshold: float) -> Call:
    """Session B's image-space waist comparison, kept for reference in the serve's evidence."""
    return below_waist_call(serve["frame"], tuple(serve["ball_px"]), server.get("kpts") if server else None, cfg,
                            threshold)
