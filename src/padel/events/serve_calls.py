"""Find the serve among a shot's contacts and make the four serve-check calls from pipeline data.

The checks themselves are session B's (padel.events.serve); this module
only gathers their inputs: the server and their keypoints and foot point at
the hit, the server's own bounce before it, and the serve's first bounce.

ASSUMPTION (ball height at the serve, LIMITATIONS.md): one camera cannot
see depth, so the ball is placed in the vertical plane across the court
(constant y) through the server's foot point, and its height is where the
camera ray meets that plane. A ball struck 0.5 m in front of or behind the
feet moves that height by roughly 0.5 m x (camera height - ball height) /
(camera distance), about 0.1 to 0.2 m on this camera. It is reported as
evidence only; the waist call is B's image-space comparison.
"""

from __future__ import annotations

import numpy as np

from padel.court.camera import Camera, intersect_plane
from padel.events.in_out import FAR_SERVICE_Y_M, NEAR_SERVICE_Y_M, court_sigma
from padel.events.serve import (bounce_behind_line_call, below_waist_call, lands_in_box_call, serve_verdict,
                                server_behind_line_call)
from padel.io.event_log import ABSTAIN, Call

# The server bounces the ball and strikes it within about 1.5 s (FIP: the ball
# must be bounced before the serve); look that far back for the bounce.
SERVE_BOUNCE_LOOKBACK_FRAMES = 45


def player_in_slot(players: list[dict], slot: str | None) -> dict | None:
    """The tracked player holding a slot in one frame, or None."""
    return next((p for p in players if slot and p.get("slot") == slot), None)


def behind_service_line(foot_m, end: str) -> bool:
    """Is a foot point behind its own end's service line (y below 3.05 m near, above 16.95 m far)?"""
    return foot_m is not None and (foot_m[1] < NEAR_SERVICE_Y_M if end == "near" else foot_m[1] > FAR_SERVICE_Y_M)


def find_serve(contacts: list[dict], players_by_frame: dict[int, list[dict]]) -> dict | None:
    """The first racket contact by a player whose foot point is behind their service line (the plan's rule)."""
    for c in contacts:
        if c["type"] != "racket" or not c.get("player_slot"):
            continue
        server = player_in_slot(players_by_frame.get(c["frame"], []), c["player_slot"])
        if server and behind_service_line(server.get("foot_m"), c["player_slot"].split("_")[0]):
            return c
    return None


def ball_height_at_serve(camera: Camera | None, ball_px, foot_m) -> float | None:
    """Ball height (m) where the camera ray meets the plane y = the server's foot y (see the ASSUMPTION)."""
    if camera is None or foot_m is None:
        return None
    origin, direction = camera.ray(ball_px)
    point = intersect_plane(origin, direction, np.array([0.0, 1.0, 0.0]), float(foot_m[1]))
    return None if point is None else round(float(point[2]), 3)


def pre_serve_bounce(contacts: list[dict], serve: dict, end: str) -> dict | None:
    """The last floor contact on the server's side within the lookback before the hit."""
    before = [c for c in contacts if c["type"] == "floor" and c["side"] == end
              and serve["frame"] - SERVE_BOUNCE_LOOKBACK_FRAMES <= c["frame"] < serve["frame"]]
    return before[-1] if before else None


def first_bounce_after(contacts: list[dict], serve: dict) -> dict | None:
    """The serve's first floor contact (before any other racket contact)."""
    for c in contacts:
        if c["frame"] <= serve["frame"]:
            continue
        if c["type"] == "racket":
            return None
        if c["type"] == "floor":
            return c
    return None


def serve_calls(serve: dict, contacts: list[dict], server: dict | None, H, camera: Camera | None,
                cfg: dict, sigma_px: float, threshold: float) -> tuple[dict[str, Call], Call, float | None]:
    """The four check calls, the verdict and the camera's ball height at the hit (m, or None)."""
    frame, ball, slot = serve["frame"], tuple(serve["ball_px"]), serve["player_slot"]
    end = slot.split("_")[0]
    foot_m = server.get("foot_m") if server else None
    height = ball_height_at_serve(camera, ball, foot_m)
    checks = {"below_waist": below_waist_call(frame, ball, server.get("kpts") if server else None, cfg, threshold)}
    checks["below_waist"].evidence["ball_height_m_camera"] = height
    checks["below_waist"].evidence["height_assumption"] = "ball in the plane across the court through the server's feet"
    bounce = pre_serve_bounce(contacts, serve, end)
    sigma_y = court_sigma(H, tuple(bounce["ball_px"]), sigma_px)[1] if bounce else 0.0
    checks["bounce_behind_line"] = bounce_behind_line_call(bounce["frame"] if bounce else frame,
                                                           bounce["ground_m"] if bounce else None, sigma_y, end, threshold)
    checks["server_behind_line"] = server_behind_line_call(frame, foot_m, end, cfg, threshold)
    landing = first_bounce_after(contacts, serve)
    if landing is None:
        checks["lands_in_box"] = Call("lands_in_box", ABSTAIN, 0.5, 0.5, {"frame": frame}, "serve bounce not seen")
    else:
        checks["lands_in_box"] = lands_in_box_call(landing["frame"], tuple(landing["ball_px"]), H, sigma_px, slot,
                                                   threshold)
    between = [c for c in contacts if serve["frame"] < c["frame"] < (landing["frame"] if landing else serve["frame"])]
    after = [c for c in contacts if landing and c["frame"] > landing["frame"]][:1]
    verdict = serve_verdict(frame, checks, touched_net=any(c["type"] == "net" for c in between),
                            mesh_after_bounce=bool(after and after[0]["type"] == "mesh"))
    return checks, verdict, height
