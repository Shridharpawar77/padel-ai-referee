"""Rally logs from contacts (padel.events.rally_builder), on a synthetic rally seen by a synthetic camera."""

from fractions import Fraction

import numpy as np
import pytest

from conftest import broadcast_camera, image_to_court_of
from padel.events.contacts import arrival_step_px
from padel.events.decision import load_events_config
from padel.events.rally_builder import build_rally_log, condition_on_event, event_court_m, overrule_if_play_continues
from padel.io.event_log import ABSTAIN, Call

CAMERA = broadcast_camera()
H = image_to_court_of(CAMERA)


def contact(frame: int, kind: str, point_m, side, p: float = 1.0, slot=None, speed_before_px: float = 5.0) -> dict:
    """A described contact whose ball pixel is the camera's image of a 3D point (slow arrival by default)."""
    ball = CAMERA.project(np.array([point_m], dtype=float))[0]
    return {"frame": frame, "type": kind, "side": side, "p": p, "ball_px": [float(ball[0]), float(ball[1])],
            "ground_m": [point_m[0], point_m[1]], "wall_point_m": None, "player_slot": slot,
            "speed_before_px": speed_before_px}


def server_frames(frames) -> dict:
    """The near-right server standing behind the service line, hips at 1.0 m, at every frame."""
    foot = (7.0, 1.0)
    hip = CAMERA.project(np.array([[foot[0], foot[1], 1.0]]))[0]
    keypoints = [[0.0, 0.0, 0.0]] * 17
    keypoints[11] = keypoints[12] = [float(hip[0]), float(hip[1]), 0.9]
    feet = CAMERA.project(np.array([[foot[0], foot[1], 0.0]]))[0]
    box = [float(feet[0]) - 40, float(feet[1]) - 280, float(feet[0]) + 40, float(feet[1])]
    player = {"slot": "near_right", "foot_m": list(foot), "kpts": keypoints, "box": box}
    return {f: [player] for f in frames}


def context() -> dict:
    """fps, players, court and camera samples every 10 frames, settings as in src/configs/events.yaml."""
    samples = np.arange(0, 400, 10)
    return {"fps": Fraction(30000, 1001), "players": server_frames(range(0, 400)),
            "court": (samples, [H] * len(samples)), "cameras": (samples, [CAMERA] * len(samples)),
            "serve_cfg": load_events_config()["serve"], "sigma_px": 4.0, "threshold": 0.9}


def rally_contacts(p: float) -> list[dict]:
    """Serve from near right (ball at 0.6 m), bounce in the far-left box, far return, near bounce twice."""
    return [contact(80, "floor", (7.0, 1.2, 0.0), "near", p),
            contact(100, "racket", (7.0, 1.0, 0.6), "near", p, "near_right"),
            contact(130, "floor", (2.5, 14.0, 0.0), "far", p),
            contact(160, "racket", (2.0, 18.0, 1.0), "far", p, "far_left"),
            contact(200, "floor", (4.0, 6.0, 0.0), "near", p),
            contact(230, "floor", (4.5, 3.0, 0.0), "near", p)]


def track(first: int = 60, last: int = 260) -> dict:
    frames = np.arange(first, last)
    return {"frame": frames, "xy": np.ones((len(frames), 2)), "interpolated": np.zeros(len(frames), bool)}


def test_confident_rally_is_called_and_validates():
    log = build_rally_log({"shot_id": 3}, rally_contacts(1.0), track(), context(), {"code_commit": "test"})
    assert log.validate() == []
    assert (log.start_frame, log.end_frame) == (100, 231)          # serve hit .. second near bounce
    assert log.outcome.decision == "far" and log.outcome.evidence["end_reason"] == "double_bounce"
    assert not log.meta["starts_mid_rally"] and not log.meta["cut_before_end"]
    serve = log.serve()
    assert {c.kind: c.decision for c in serve.calls} == {
        "below_waist": "yes", "bounce_behind_line": "yes", "server_behind_line": "yes", "lands_in_box": "yes",
        "serve": "legal"}
    floor_calls = [e.call("in_out").decision for e in log.contacts() if e.surface == "floor"]
    assert floor_calls == ["in", "in", "in"]
    last = log.contacts()[-1]
    assert last.call("double_bounce").decision == "yes"
    waist = serve.calls[0].evidence
    assert waist["method"] == "3d" and waist["height_source"] == "camera_lift" and waist["flight_height_m"] is None
    assert waist["ball_height_m"] == pytest.approx(0.6, abs=0.01) and waist["hip_height_m"] == pytest.approx(1.0, abs=0.01)


def test_uncertain_contacts_make_every_call_abstain_but_keep_the_leaning():
    log = build_rally_log({"shot_id": 3}, rally_contacts(0.5), track(), context(), {"code_commit": "test"})
    assert log.validate() == []
    assert log.outcome.decision == ABSTAIN and log.outcome.evidence["winner_if_called"] == "far"
    in_out = log.contacts()[1].call("in_out")
    assert in_out.decision == ABSTAIN and in_out.p > 0.99 and in_out.evidence["p_event"] == 0.5


def test_play_after_a_point_ending_contact_overrules_it():
    contacts = rally_contacts(1.0)
    contacts.append(contact(250, "racket", (4.0, 2.0, 1.0), "near", 1.0, "near_right"))
    log = build_rally_log({"shot_id": 3}, contacts, track(60, 300), context(), {"code_commit": "test"})
    assert log.outcome.decision == ABSTAIN and log.outcome.evidence["rules_deciding_frame"] == 230
    assert log.end_frame == 251 and log.meta["cut_before_end"]


def test_no_serve_starts_mid_rally_at_the_first_ball_frame():
    contacts = rally_contacts(1.0)[2:]
    log = build_rally_log({"shot_id": 3}, contacts, track(120, 260), context(), {"code_commit": "test"})
    assert log.meta["starts_mid_rally"] and log.start_frame == 120 and log.serve() is None


def test_a_fast_arriving_bounce_is_not_a_self_bounce():
    contacts = rally_contacts(1.0)
    contacts[0] = contact(80, "floor", (7.0, 1.2, 0.0), "near", 1.0, speed_before_px=90.0)   # a groundstroke arriving
    log = build_rally_log({"shot_id": 3}, contacts, track(), context(), {"code_commit": "test"})
    assert log.serve() is None and log.meta["starts_mid_rally"]
    assert any("too fast" in reason for reason in log.meta["not_serve_reasons"])


def test_the_robust_arrival_speed_decides_a_self_bounce():
    contacts = rally_contacts(1.0)
    # The 3-frame window says fast (the track sat on the server's racket), the single steps say dropped.
    contacts[0] = dict(contacts[0], speed_before_px=90.0, arrival_step_px=12.0)
    log = build_rally_log({"shot_id": 3}, contacts, track(), context(), {"code_commit": "test"})
    assert log.serve() is not None


def test_arrival_steps_ignore_one_false_point_and_distrust_a_jump_into_the_frame():
    racket_then_ball = np.array([[1111.0, 566.0], [1115.0, 563.0], [1045.0, 739.0], [1040.0, 764.0], [1038.0, 754.0]])
    assert arrival_step_px(racket_then_ball, 4) == pytest.approx(25.5, abs=1.0)      # dev shot 80, frame 24421
    jump_into = np.array([[715.0, 236.0], [712.0, 237.0], [705.0, 236.0], [656.0, 330.0]])
    assert arrival_step_px(jump_into, 3) is None                                     # dev shot 12, frame 2491
    assert arrival_step_px(np.array([[0.0, 0.0], [np.nan, np.nan]]), 1) is None


def test_a_high_hit_is_not_proposed_as_a_serve():
    contacts = rally_contacts(1.0)
    contacts[1] = contact(100, "racket", (7.0, 1.0, 2.2), "near", 1.0, "near_right")         # an overhead
    log = build_rally_log({"shot_id": 3}, contacts, track(), context(), {"code_commit": "test"})
    assert log.serve() is None and "not seen low" in log.meta["not_serve_reasons"][0]


def test_condition_on_event_scales_confidence():
    call = Call("in_out", "in", 0.99, 0.99, {"frame": 5})
    assert condition_on_event(call, 1.0, 0.9).decision == "in"
    weak = condition_on_event(call, 0.6, 0.9)
    assert weak.decision == ABSTAIN and weak.confidence == pytest.approx(0.594)
    assert overrule_if_play_continues(Call("rally_outcome", ABSTAIN, 0.0, 0.0, {}), []).decision == ABSTAIN


def test_airborne_contacts_have_no_court_point():
    ground, wall, flight = [3.0, 37.2], [10.0, 6.4, 0.5], [4.0, 18.0, 1.1]
    assert event_court_m({"type": "racket", "ground_m": ground}) is None
    assert event_court_m({"type": "other", "ground_m": ground, "wall_point_m": None}) is None
    assert event_court_m({"type": "floor", "ground_m": [3.0, 17.0]}) == [3.0, 17.0]
    assert event_court_m({"type": "glass", "ground_m": ground, "wall_point_m": wall}) == wall
    assert event_court_m({"type": "racket", "ground_m": ground, "point_m": flight}) == flight

