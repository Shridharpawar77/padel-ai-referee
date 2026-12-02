"""One rally log per live shot: span, serve, contacts with their calls, and the rally outcome.

In a highlights package the editor cuts between points, so every live shot
is one rally candidate.
- Start: the serve (a self-bounce near the server's feet, then a low racket
  contact by that player behind their service line, padel.events.serve_calls),
  else the first frame with a ball (the shot joins a rally already under way:
  starts_mid_rally, and the meta says no serve was seen).
- End: one past the contact the rules say ends the point; if no contact
  decides it, one past the last contact (or the last ball frame), and the
  rally is marked cut_before_end. If racket contacts follow the contact the
  rules read as point-ending, play went on, so that reading is overruled:
  the outcome abstains and the rally runs to the last contact.
- Every call about an event is conditioned on the event being real: its
  confidence is multiplied by the event's p (a call about a contact that
  may not exist is no more certain than the contact).
Calls go through session B's rules engine: in/out per floor bounce, the
serve's four checks and verdict, the outcome, and a double-bounce call on
the deciding bounce when that is how the point ended.
"""

from __future__ import annotations

from fractions import Fraction

import numpy as np

from padel.events.contact_model import UNTRAINED_P
from padel.events.in_out import COURT_RECT, apply_homography, court_point_call, court_sigma, in_out_call
from padel.events.rally import rally_outcome
from padel.events.serve_calls import find_serve, image_waist_call, player_in_slot, serve_calls
from padel.io.derived import nearest_sample
from padel.io.event_log import ABSTAIN, Call, Event, RallyLog
from padel.io.labels import rally_id_for

# Contacts typed "other" are left out of the rules: they are mostly candidates
# no rule could place, and the rules read "other" after a bounce as the ball
# leaving the court, which would end points on noise.
RULE_TYPES = ("floor", "glass", "mesh", "net", "racket", "player")
# A landing point from the fitted flight goes through C2's camera, which
# differs from the floor homography by up to 4 to 5 px (docs/day2_report.md).
# That error does not average out over the frames of a fit, so it is added
# (as a pixel error through the homography) to the fit's own uncertainty.
CAMERA_MODEL_ERROR_PX = 4.0


def rally_span(contacts: list[dict], serve: dict | None, deciding_frame: int | None,
               track: dict) -> tuple[int, int, bool, bool]:
    """(start, end exclusive, starts_mid_rally, cut_before_end) for one shot."""
    visible = track["frame"][~np.isnan(track["xy"][:, 0])]
    first, last = (int(visible[0]), int(visible[-1])) if len(visible) else (int(track["frame"][0]), int(track["frame"][-1]))
    start = serve["frame"] if serve else first
    if deciding_frame is not None:
        return start, deciding_frame + 1, serve is None, False
    later = [c["frame"] for c in contacts if c["frame"] >= start]
    return start, max(later[-1] if later else last, start) + 1, serve is None, True


def overrule_if_play_continues(outcome: Call, contacts: list[dict]) -> Call:
    """Abstain when a racket contact follows the contact the rules read as point-ending: play went on."""
    frame = outcome.evidence.get("frame")
    if frame is None or not any(c["type"] == "racket" and c["frame"] > frame for c in contacts):
        return outcome
    evidence = {k: v for k, v in outcome.evidence.items() if k != "frame"}
    evidence["rules_deciding_frame"] = frame
    return Call("rally_outcome", ABSTAIN, outcome.p, 0.0, evidence,
                f"play continues after frame {frame}, which the rules read as point-ending")


def condition_on_event(call: Call, p_event: float, threshold: float) -> Call:
    """A call about an event is right only if the event is real: its confidence times the event's p."""
    confidence = call.confidence * p_event
    evidence = {**call.evidence, "confidence_if_event_real": round(call.confidence, 4), "p_event": p_event}
    if call.decision == ABSTAIN or confidence >= threshold:
        return Call(call.kind, call.decision, call.p, confidence, evidence, call.reason)
    return Call(call.kind, ABSTAIN, call.p, confidence, evidence,
                f"leans {call.decision}, but the event itself has p {p_event:.2f}")


def rule_contacts(contacts: list[dict], start: int) -> list[dict]:
    """The contacts the rules engine judges: from the start, typed, with their probability."""
    return [{"frame": c["frame"], "type": c["type"], "side": c["side"], "p": c["p"],
             "x": c["ball_px"][0], "y": c["ball_px"][1]}
            for c in contacts if c["frame"] >= start and c["type"] in RULE_TYPES]


def landing_sigma_m(c: dict, H, multiplier: float) -> tuple[float, float]:
    """Sigma (m) in x and y of a flight's landing point: the fit's own, plus the camera model's error."""
    fit_variance = np.clip(np.diag(np.array(c["landing_cov_m2"])), 0.0, None)
    pixel = apply_homography(np.linalg.inv(H), tuple(c["landing_m"]))
    camera_sigma = np.array(court_sigma(H, pixel, CAMERA_MODEL_ERROR_PX))
    return tuple(float(v) for v in multiplier * np.sqrt(fit_variance + camera_sigma ** 2))


def contact_sigma_px(c: dict, sigma_px: float, multiplier: float) -> float:
    """Pixel sigma of a bounce pixel: the configured one, plus (in quadrature) the contact's own extra error.

    A far bounce found from the rally's structure (padel.events.far_bounces)
    may be a frame off, so its pixel carries the ball's image speed times
    that frame error as well.
    """
    return float(np.hypot(sigma_px, multiplier * c.get("extra_sigma_px", 0.0)))


def in_out_for(c: dict, H, sigma_px: float, multiplier: float, threshold: float) -> Call:
    """The in/out call of a floor contact: from the flight's landing point where the flight is used,
    else from the ball pixel through the homography (C2). The evidence says which."""
    if c.get("landing_m") is not None:
        source = {"point_source": "flight", "contact_px": c["ball_px"]}
        return court_point_call("in_out", c["frame"], tuple(c["landing_m"]), landing_sigma_m(c, H, multiplier),
                                COURT_RECT, threshold, evidence=source)
    call = in_out_call(c["frame"], tuple(c["ball_px"]), H, contact_sigma_px(c, sigma_px, multiplier), threshold)
    call.evidence["point_source"] = "homography"
    if c.get("rally_structure"):
        call.evidence["found_by"] = "rally structure"
        call.evidence["extra_sigma_px"] = c["extra_sigma_px"]
    return call


def event_court_m(c: dict) -> list[float] | None:
    """Where the contact was in court metres, or None where nothing places it.

    The flight's 3D point if used; a wall contact's point on the wall (the
    image ray meets the wall's plane: 3D); a floor contact's floor point.
    Any other contact (racket, body, net, other) is a ball in the air, and
    the homography of a ball in the air is not a court point (demo report:
    (2.59, 37.16) m on dev shot 80), so it gets None.
    """
    if c.get("point_m") is not None:
        return c["point_m"]
    if c["type"] in ("glass", "mesh") and c.get("wall_point_m"):
        return c["wall_point_m"]
    return c["ground_m"] if c["type"] == "floor" else None


def contact_event(c: dict, event_id: str, fps: Fraction, H, sigma_px: float, threshold: float,
                  multiplier: float = 1.0) -> Event:
    """A contact as a log event; floor contacts carry their in/out call. court_m is 3D for flight and wall points."""
    event = Event(event_id, "contact", c["frame"], round(float(c["frame"] / fps), 3), p=c["p"], surface=c["type"],
                  side=c["side"], position_px=c["ball_px"], court_m=event_court_m(c), player_slot=c.get("player_slot"))
    if c["type"] == "floor":
        call = in_out_for(c, H, sigma_px, multiplier, threshold)
        call.evidence["type_source"] = c.get("type_source", "rules")
        event.calls.append(condition_on_event(call, c["p"], threshold))
    return event


def double_bounce_call(outcome: Call) -> Call | None:
    """The outcome restated as a double-bounce call on the deciding bounce, when that ended the point."""
    if outcome.evidence.get("end_reason") != "double_bounce":
        return None
    decision = "yes" if outcome.decision != ABSTAIN else ABSTAIN
    return Call("double_bounce", decision, outcome.p, outcome.confidence, dict(outcome.evidence), outcome.reason)


def serve_event(serve: dict, contacts: list[dict], ctx: dict, event_id: str) -> Event:
    """The serve event: the four checks and the verdict as calls, the server as the player.

    B's image-space waist call is kept in the below_waist call's evidence for comparison.
    """
    players = ctx["players"].get(serve["frame"], [])
    server = player_in_slot(players, serve["player_slot"])
    H = nearest_sample(serve["frame"], *ctx["court"])
    multiplier = ctx.get("sigma_multiplier", 1.0)
    camera = nearest_sample(serve["frame"], *ctx["cameras"])
    checks, verdict = serve_calls(serve, contacts, server, H, camera, ctx["serve_cfg"], ctx["sigma_px"],
                                  lambda c: landing_sigma_m(c, nearest_sample(c["frame"], *ctx["court"]), multiplier),
                                  ctx["threshold"])
    image_call = image_waist_call(serve, server, ctx["serve_cfg"], ctx["threshold"])
    checks["below_waist"].evidence["image_call"] = {"decision": image_call.decision, "p": round(image_call.p, 4)}
    checks["below_waist"].evidence["self_bounce_frame"] = serve["self_bounce"]["frame"]
    calls = [condition_on_event(call, serve["p"], ctx["threshold"]) for call in [*checks.values(), verdict]]
    return Event(event_id, "serve", serve["frame"], round(float(serve["frame"] / ctx["fps"]), 3), p=serve["p"],
                 position_px=serve["ball_px"], player_slot=serve["player_slot"], calls=calls)


def build_rally_log(shot: dict, contacts: list[dict], track: dict, ctx: dict, meta: dict) -> RallyLog:
    """The rally log of one live shot. ctx: fps, players by frame, court and camera samples
    as (frames, items), serve config, sigma_px and the abstain threshold."""
    serve, not_serves = find_serve(contacts, ctx["players"], lambda f: nearest_sample(f, *ctx["cameras"]))
    start_guess = serve["frame"] if serve else int(track["frame"][0])
    outcome = overrule_if_play_continues(rally_outcome(rule_contacts(contacts, start_guess), ctx["threshold"]),
                                         [c for c in contacts if c["frame"] >= start_guess])
    deciding_frame = outcome.evidence.get("frame")
    start, end, mid_rally, cut = rally_span(contacts, serve, deciding_frame, track)
    rally_id, fps = rally_id_for(start), ctx["fps"]
    bounce = double_bounce_call(outcome)
    events = [Event(f"{rally_id}_start", "rally_start", start, round(float(start / fps), 3),
                    p=serve["p"] if serve else UNTRAINED_P)]
    if serve:
        events.append(serve_event(serve, contacts, ctx, f"{rally_id}_serve"))
    for k, c in enumerate(c for c in contacts if start <= c["frame"] < end):
        H = nearest_sample(c["frame"], *ctx["court"])
        events.append(contact_event(c, f"{rally_id}_c{k:02d}", fps, H, ctx["sigma_px"], ctx["threshold"],
                                    ctx.get("sigma_multiplier", 1.0)))
        if bounce and c["frame"] == deciding_frame:
            events[-1].calls.append(bounce)
    events.append(Event(f"{rally_id}_end", "rally_end", end - 1, round(float((end - 1) / fps), 3),
                        p=outcome.p if deciding_frame is not None else UNTRAINED_P))
    log_meta = {**meta, "starts_mid_rally": mid_rally, "cut_before_end": cut,
                "serve": "proposed: self-bounce and a low hit behind the service line seen" if serve else
                "not seen: the rally starts mid-point", "not_serve_reasons": [] if serve else not_serves[:10]}
    return RallyLog(log_meta, rally_id, shot["shot_id"], start, end, round(float(start / fps), 3),
                    round(float(end / fps), 3), sorted(events, key=lambda e: e.frame), outcome)
