"""Service legality: four checks, each a call that can abstain, then the serve's verdict.

1. below_waist: the ball is struck at or below the server's waist.
2. bounce_behind_line: the server's bounce before the hit is behind the service line.
3. server_behind_line: the server's front foot is behind the service line at the hit.
4. lands_in_box: the first bounce is in the diagonal service box (in_out.py).

The serve is legal if all four checks pass, a fault if any check it saw is
a confident fail, and abstained otherwise; a check with nothing to judge it
on (no bounce seen, no foot point, no hips) is "not seen" and makes the
serve abstain. Two FIP rules on top: a serve that
touches the net and lands in the box is a let (replayed); a serve that
bounces in the box and then touches the metal mesh is a fault.

ASSUMPTION (waist check): the ball's image height is compared with the hip
keypoints' image height. That is only fair if the ball and the hips are at a
similar distance from the camera, which holds roughly for a serve struck
beside the body, and if the camera is not rolled. A ball struck well in front
of or behind the body would be misjudged. Recorded in LIMITATIONS.md.
"""

from __future__ import annotations

import math

import numpy as np

from padel.events.decision import binary_call
from padel.events.in_out import (FAR_SERVICE_Y_M, NEAR_SERVICE_Y_M, SERVICE_BOXES, diagonal_box, normal_cdf,
                                 position_call)
from padel.io.event_log import ABSTAIN, Call

COCO_LEFT_HIP, COCO_RIGHT_HIP = 11, 12
CHECKS = ("below_waist", "bounce_behind_line", "server_behind_line", "lands_in_box")


def not_seen_call(kind: str, frame: int, reason: str) -> Call:
    """A check with nothing to judge it on: abstains at p 0.5, marked unseen so the verdict leaves it out."""
    return Call(kind, ABSTAIN, 0.5, 0.5, {"frame": frame, "seen": False}, reason)


def is_seen(call: Call) -> bool:
    """False for a check made by not_seen_call."""
    return call.evidence.get("seen", True)


def hip_height_px(keypoints: list | None, min_score: float) -> float | None:
    """Mean image y of the hip keypoints scoring at least min_score, or None."""
    if keypoints is None:
        return None
    hips = [keypoints[i] for i in (COCO_LEFT_HIP, COCO_RIGHT_HIP) if keypoints[i][2] >= min_score]
    return float(np.mean([hip[1] for hip in hips])) if hips else None


def below_waist_call(frame: int, ball_px: tuple[float, float], keypoints: list | None, cfg: dict,
                     threshold: float) -> Call:
    """P(ball at or below the hips) from image heights (y grows downwards). See the ASSUMPTION above."""
    hip_y = hip_height_px(keypoints, cfg["min_keypoint_score"])
    evidence = {"frame": frame, "contact_px": [round(ball_px[0], 1), round(ball_px[1], 1)],
                "assumption": "ball and hips at a similar depth"}
    if hip_y is None:
        call = not_seen_call("below_waist", frame, "no hip keypoints above the score bar")
        call.evidence.update(evidence)
        return call
    sigma = math.hypot(cfg["ball_sigma_px"], cfg["hip_sigma_px"])
    evidence["hip_y_px"] = round(hip_y, 1)
    return binary_call("below_waist", normal_cdf((ball_px[1] - hip_y) / sigma), ("yes", "no"), threshold, evidence)


def behind_line_probability(y_m: float, sigma_m: float, server_end: str) -> float:
    """P(a court y lies behind the server's service line): below 3.05 m near, above 16.95 m far."""
    if server_end == "near":
        return normal_cdf((NEAR_SERVICE_Y_M - y_m) / sigma_m)
    return normal_cdf((y_m - FAR_SERVICE_Y_M) / sigma_m)


def bounce_behind_line_call(frame: int, bounce_m: tuple[float, float] | None, sigma_y_m: float,
                            server_end: str, threshold: float) -> Call:
    """The server's own bounce before the hit, behind the service line. Abstains if it was not seen."""
    if bounce_m is None:
        return not_seen_call("bounce_behind_line", frame, "pre-serve bounce not seen")
    evidence = {"frame": frame, "court_m": [round(bounce_m[0], 3), round(bounce_m[1], 3)],
                "sigma_m": round(sigma_y_m, 3)}
    p = behind_line_probability(bounce_m[1], sigma_y_m, server_end)
    return binary_call("bounce_behind_line", p, ("yes", "no"), threshold, evidence)


def server_behind_line_call(frame: int, foot_m: tuple[float, float] | None, server_end: str, cfg: dict,
                            threshold: float) -> Call:
    """The server's front foot behind the service line at the hit.

    The foot point is the ankle midpoint, so the front foot is taken as
    foot_forward_margin_m closer to the net (an assumption in src/configs/events.yaml).
    """
    if foot_m is None:
        return not_seen_call("server_behind_line", frame, "server's foot point not on the court")
    towards_net = cfg["foot_forward_margin_m"] if server_end == "near" else -cfg["foot_forward_margin_m"]
    front_y = foot_m[1] + towards_net
    evidence = {"frame": frame, "court_m": [round(foot_m[0], 3), round(foot_m[1], 3)],
                "front_foot_y_m": round(front_y, 3)}
    p = behind_line_probability(front_y, cfg["foot_sigma_m"], server_end)
    return binary_call("server_behind_line", p, ("yes", "no"), threshold, evidence)


def lands_in_box_call(frame: int, bounce_px: tuple[float, float], homography: np.ndarray, sigma_px: float,
                      server_slot: str, threshold: float) -> Call:
    """The serve's first bounce inside the diagonal box."""
    box = diagonal_box(server_slot)
    call = position_call("lands_in_box", frame, bounce_px, homography, sigma_px, SERVICE_BOXES[box], threshold,
                         answers=("yes", "no"))
    call.evidence["box"] = box
    return call


def serve_verdict(frame: int, checks: dict[str, Call], touched_net: bool, mesh_after_bounce: bool,
                  mesh_is_fault: bool = True) -> Call:
    """legal, fault, let or abstain for the serve hit at `frame`, from the four check calls.

    p is P(legal) = the product of the seen checks' P(yes) (the checks are
    treated as independent), 0.5 if none was seen. A check nobody saw is left
    out of p rather than counted as 0.5: multiplying in 0.5 made every serve
    whose bounce went unseen lean FAULT (0.98 and 0.99 on the two serves the
    demo showed, docs/demo_report_D2.md). A fault needs a seen check that
    confidently fails, and its confidence is that check's (one failed check
    is a fault whatever the others say). Otherwise an unseen check makes the
    serve abstain, with the reason ("not seen: lands in box"). A legal
    serve's confidence is the product of the four confidences.
    """
    unseen = [name for name in CHECKS if name not in checks or not is_seen(checks[name])]
    seen = [call for name, call in checks.items() if name not in unseen]
    failed = [c for c in seen if c.decision == "no"]
    evidence = {"frame": frame, "checks": {name: call.decision for name, call in checks.items()},
                "not_seen": unseen, "touched_net": touched_net, "mesh_after_bounce": mesh_after_bounce}
    p_legal = float(np.prod([c.p for c in seen])) if seen else 0.5
    if failed:
        worst = max(failed, key=lambda c: c.confidence)
        return Call("serve", "fault", p_legal, worst.confidence, evidence, f"failed: {[c.kind for c in failed]}")
    if unseen:
        return Call("serve", ABSTAIN, p_legal, 0.0, evidence,
                    "not seen: " + ", ".join(name.replace("_", " ") for name in unseen))
    if any(c.decision == ABSTAIN for c in seen):
        unsure = [c.kind for c in seen if c.decision == ABSTAIN]
        return Call("serve", ABSTAIN, p_legal, 0.0, evidence, f"checks not decided: {unsure}")
    confidence = float(np.prod([c.confidence for c in checks.values()]))
    if mesh_after_bounce and mesh_is_fault:
        return Call("serve", "fault", p_legal, confidence, evidence, "bounced in the box, then hit the mesh (FIP)")
    if touched_net:
        return Call("serve", "let", p_legal, confidence, evidence, "touched the net and landed in the box: replay")
    return Call("serve", "legal", p_legal, confidence, evidence, "all four checks passed")
