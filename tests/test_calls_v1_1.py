"""Version 1.1 of the calls (padel.events.calls_v1_1): padel's double bounce, no leaning without evidence,
and version 1.0 left exactly as the frozen pipeline wrote it."""

import json
from pathlib import Path

import pytest

from padel.events import calls_v1_1 as v11
from padel.io.event_log import Call, Event, RallyLog

REPO = Path(__file__).resolve().parents[1]
FROZEN = REPO / "results" / "rallies"
THRESHOLD = 0.9


def contact(frame, surface, side, p=0.99, y=None):
    """A logged contact; floor contacts get an in/out call whose court point is y metres down the court."""
    calls = []
    if surface == "floor":
        y = y if y is not None else (5.0 if side == "near" else 15.0)
        calls = [Call("in_out", "in", 1.0, p, {"frame": frame, "court_m": [5.0, y], "sigma_m": [0.1, 0.1]})]
    return Event(f"c{frame}", "contact", frame, frame / 30, p=p, surface=surface, side=side,
                 position_px=[100.0, 200.0], calls=calls)


def rally(*contacts, outcome=None):
    """A rally log holding these contacts (frames 0 to 999)."""
    return RallyLog({"code_commit": "test"}, "r0", 1, 0, 1000, 0.0, 33.3, list(contacts),
                    outcome or Call("rally_outcome", "abstain", 0.0, 0.0, {}, "v1.0"))


def outcome_of(*contacts):
    return v11.revise_calls(rally(*contacts), THRESHOLD, mesh_ends_point=True).outcome


def test_two_bounces_on_the_near_side_mean_far_wins():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    assert call.evidence["winner_if_called"] == "far" and call.decision == "far"
    assert call.evidence["rule"] == "double bounce, near side" and call.evidence["frame"] == 60
    # Two bounces, each real (0.99) and on its side (5 m from the net, sigma 0.1 m: 1.0).
    assert call.confidence == pytest.approx(0.99 ** 2, abs=1e-6)


def test_two_bounces_on_the_far_side_mean_near_wins():
    call = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(60, "floor", "far"))
    assert call.evidence["winner_if_called"] == "near"


def test_glass_between_the_bounces_does_not_change_it():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(45, "glass", "near"),
                      contact(70, "floor", "near"))
    assert call.evidence["end_reason"] == "double_bounce" and call.evidence["winner_if_called"] == "far"


def test_a_racket_hit_between_the_bounces_is_no_double_bounce():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(40, "racket", "near"),
                      contact(70, "floor", "far"))
    assert call.evidence.get("end_reason") != "double_bounce"
    assert call.evidence.get("no_call") and "one bounce after the last hit" in call.reason


def test_a_bounce_before_the_serve_is_hit_does_not_count():
    # The server drops the ball on their own (near) side, hits it, and it bounces once on the far side.
    call = outcome_of(contact(5, "floor", "near"), contact(20, "racket", "near"), contact(50, "floor", "far"))
    assert call.evidence.get("no_call") and "winner_if_called" not in call.evidence


def test_bounces_further_apart_than_the_limit_are_not_a_double_bounce():
    gap = v11.DOUBLE_BOUNCE_MAX_FRAMES + 1
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(30 + gap, "floor", "near"))
    assert call.evidence.get("no_call")


def test_nothing_after_the_last_hit_is_no_call_without_a_leaning():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(50, "racket", "near"))
    assert call.decision == "abstain" and call.confidence == 0.0 and call.p == 0.0
    assert "winner_if_called" not in call.evidence and call.reason == "no call: nothing logged after the last hit"


def test_no_racket_hit_is_no_call():
    assert outcome_of(contact(30, "floor", "near")).reason == "no call: no racket hit seen"


def test_a_bounce_on_the_far_side_of_the_net_from_its_label_lowers_the_confidence():
    sure = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    unsure = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near", y=10.0),
                        contact(60, "floor", "near"))
    assert unsure.confidence == pytest.approx(sure.confidence * 0.5, rel=1e-3)   # on the net line: P(side) 0.5


def test_the_double_bounce_call_sits_on_the_second_bounce_only():
    log = v11.revise_calls(rally(contact(10, "racket", "far"), contact(30, "floor", "near"),
                                 contact(60, "floor", "near")), THRESHOLD, True)
    assert [e.frame for e in log.events if e.call("double_bounce")] == [60]


def test_a_serve_check_nobody_saw_and_a_verdict_at_zero_are_no_calls():
    unseen = Call("lands_in_box", "abstain", 0.5, 0.22, {"frame": 1, "seen": False}, "serve bounce not seen")
    verdict = Call("serve", "abstain", 0.37, 0.0, {"frame": 1}, "not seen: lands in box")
    seen = Call("below_waist", "abstain", 0.37, 0.27, {"frame": 1}, "confidence 0.63 below 0.90")
    serve = Event("s", "serve", 1, 0.0, p=0.4, calls=[seen, unseen, verdict])
    calls = {c.kind: c for c in v11.revise_calls(rally(serve), THRESHOLD, True).events[0].calls}
    assert calls["lands_in_box"].evidence["no_call"] and calls["lands_in_box"].confidence == 0.0
    assert calls["serve"].p == 0.5 and calls["serve"].reason == "no call: not seen: lands in box"
    assert calls["below_waist"] == seen                     # evidence there: kept with its leaning


def test_version_1_0_is_the_frozen_log_itself():
    for path in sorted(FROZEN.glob("shot_*.json")):
        log = RallyLog.from_json(path.read_text())
        assert v11.apply_calls_version(log, "1.0") is log


def test_version_1_1_logs_differ_from_the_frozen_ones_in_their_calls_only():
    for path in sorted(FROZEN.glob("shot_*.json")):
        frozen = json.loads(path.read_text())
        revised = json.loads(v11.apply_calls_version(RallyLog.from_json(path.read_text()), "1.1").to_json())
        for log in (frozen, revised):
            log["outcome"] = None
            log["events"] = [{**e, "calls": []} for e in log["events"]]
        assert frozen == revised, path.name


def test_the_committed_version_1_1_logs_are_the_frozen_logs_revised():
    folder = REPO / "results_v1_1" / "rallies"
    if not folder.exists():
        pytest.skip("results_v1_1/rallies not written")
    for path in sorted(FROZEN.glob("shot_*.json")):
        revised = v11.apply_calls_version(RallyLog.from_json(path.read_text()), "1.1")
        assert (folder / path.name).read_text() == revised.to_json(), path.name


@pytest.mark.skipif(not (REPO / "data" / "derived" / "events").exists(), reason="needs the derived data (not in git)")
def test_the_builder_with_version_1_0_gives_the_frozen_logs_back():
    from padel.events.shot_contacts import load_calibration
    from padel.events.write_rallies import build_one, pipeline_models
    from padel.io.derived import ball_model_name, load_shots, set_data_dir
    set_data_dir(REPO / "data")
    shots, model, calibration = load_shots(), ball_model_name(), load_calibration()
    for shot_id in (20, 30, 67):
        log, _ = build_one(shot_id, shots[shot_id], model, calibration, pipeline_models(model), "fitted on dev rallies",
                           "1.0")
        got, want = json.loads(log.to_json()), json.loads((FROZEN / f"shot_{shot_id:03d}.json").read_text())
        for d in (got, want):
            for key in ("created_utc", "code_commit", "code"):
                d["meta"].pop(key, None)
        assert got == want


def test_the_page_shows_no_call_with_its_reason_and_names_the_point_rule():
    from padel.viz.events_data import badge_call_text, call_text, leaning, outcome_badge
    none = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"))
    assert outcome_badge(none) == "Point · no call (one bounce after the last hit (near side))"
    assert leaning(none)[0] is None and call_text(none, True).startswith("no call: ")
    unsure = v11.double_bounce_outcome(({"side": "near", "p": 0.5, "side_p": 1.0, "frame": 30, "x": 1, "y": 2},
                                        {"side": "near", "p": 0.62, "side_p": 1.0, "frame": 60, "x": 1, "y": 2}),
                                       THRESHOLD)
    assert outcome_badge(unsure) == "Point · abstained 0.31, leans FAR WINS · double bounce, near side"
    verdict = Call("serve", "abstain", 0.37, 0.0, {"frame": 1}, "not seen: lands in box")
    assert badge_call_text(v11.no_call_if_no_evidence(verdict)) == "no call (not seen: lands in box)"
