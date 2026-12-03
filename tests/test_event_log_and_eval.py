"""Tests for the event log (padel.io.event_log) and the eval scorer (padel.evaluation.events, score_eval.py)."""

from pathlib import Path

import pytest

from conftest import load_script
from padel.evaluation import events as score
from padel.io.event_log import Call, Event, RallyLog
from padel.io.labels import SERVE_CHECKS, save_rallies

EXAMPLE = Path(__file__).resolve().parents[1] / "docs" / "examples" / "event_log_example.json"
META = {"code_commit": "test"}


# --------------------------------------------------------------- event log

def test_example_log_is_valid_and_round_trips():
    log = RallyLog.from_json(EXAMPLE.read_text())
    assert log.validate() == []
    assert RallyLog.from_json(log.to_json()) == log
    assert log.serve().call("serve").decision == "legal"
    assert [e.surface for e in log.contacts()][:2] == ["racket", "floor"]


def test_validate_finds_problems():
    bad = RallyLog({}, "r1", 1, 100, 200, 3.3, 6.7, events=[
        Event("e1", "contact", 150, 5.0, 1.2, "sand"),
        Event("e2", "bounce", 250, 8.3),
        Event("e3", "contact", 120, 4.0, 0.9, "floor", calls=[Call("in_out", "in", 0.95, 0.95, {})]),
    ])
    problems = bad.validate()
    assert any("code_commit" in p for p in problems)
    assert any("sand" in p for p in problems) and any("not a probability" in p for p in problems)
    assert any("bounce" in p for p in problems) and any("outside the rally" in p for p in problems)
    assert any("frame order" in p for p in problems)
    assert any("no evidence frame" in p for p in problems)


# ---------------------------------------------------------------- matching

def test_contact_matching_is_optimal_and_respects_the_tolerance():
    # Greedy would give 11 to label 12 (both 1 away) and strand label 10.
    assert sorted(score.match_contacts([10, 12], [11, 13])) == [(0, 0), (1, 1)]
    assert score.match_contacts([10], [14]) == []                    # 4 frames apart: too far
    assert score.match_contacts([10], [13]) == [(0, 0)]              # exactly the tolerance
    assert score.match_contacts([], [1]) == []


def test_rallies_pair_by_overlap():
    labelled = [{"start_frame": 100, "end_frame": 200}, {"start_frame": 300, "end_frame": 400}]
    logs = [RallyLog(META, "a", 1, 310, 420, 0, 0), RallyLog(META, "b", 1, 90, 190, 0, 0)]
    pairs = score.match_rallies(labelled, logs)
    assert [log.rally_id for _, log in pairs] == ["b", "a"]


def test_f1_is_zero_not_missing_when_nothing_matches():
    assert score.f1_score(0.0, 0.0) == 0.0
    assert score.f1_score(None, 0.5) is None
    labelled, predicted = [{"type": "glass"}], [Event("e", "contact", 1, 0.0, 0.9, "mesh")]
    glass = score.surface_scores([(labelled[0], predicted[0])], ["glass"], ["glass"])["per_surface"]["glass"]
    assert (glass["precision"], glass["recall"], glass["f1"]) == (0.0, 0.0, 0.0)


def test_call_scores_and_calibration():
    calls = [Call("in_out", "in", 0.95, 0.95, {"frame": 1}), Call("in_out", "out", 0.02, 0.98, {"frame": 2}),
             Call("in_out", "abstain", 0.6, 0.6, {}), Call("in_out", "in", 0.92, 0.92, {"frame": 4})]
    result = score.call_scores(calls, ["in", "out", "out", "out"], "in")
    assert result["calls_made"] == 3 and result["accuracy_on_calls_made"] == pytest.approx(2 / 3)
    assert result["abstain_rate"] == 0.25
    assert result["accuracy_if_forced"] == 0.5                       # the abstained 0.6 would say in: wrong
    assert result["calibration"]["brier"] == pytest.approx((0.05 ** 2 + 0.02 ** 2 + 0.6 ** 2 + 0.92 ** 2) / 4)


def test_ece_is_zero_when_confidence_matches_accuracy():
    # Ten calls at 0.8 confidence, eight of them right.
    summary = score.calibration_summary([0.8] * 10, [True] * 8 + [False] * 2)
    assert summary["ece"] == pytest.approx(0.0)
    assert summary["bins"][0]["n"] == 10
    overconfident = score.calibration_summary([0.99] * 10, [True] * 5 + [False] * 5)
    assert overconfident["ece"] == pytest.approx(0.49)


# ------------------------------------------------------------- end to end

def label_rally(start, end, contacts, serve_checks=None, won="near"):
    return {"rally_id": f"r{start:06d}", "shot_id": 31, "start_frame": start, "end_frame": end,
            "starts_mid_rally": False, "cut_before_end": False, "split": "eval", "contacts": contacts,
            "serve": None if serve_checks is None else {"hit_frame": start, "x": 1.0, "y": 1.0,
                                                         "server_slot": "near_left", "checks": serve_checks},
            "point_won_by": won, "end_reason": "double_bounce"}


def contact(frame, kind, side="far", **extra):
    return {"frame": frame, "type": kind, "x": 1.0, "y": 1.0, "side": side, **extra}


def predicted_contact(i, frame, surface, calls=()):
    return Event(f"e{i}", "contact", frame, frame / 30, 0.9, surface, "far", [1.0, 1.0], None, list(calls))


def yes(name, frame=4000):
    return Call(name, "yes", 0.97, 0.97, {"frame": frame})


def test_evaluate_known_answers():
    labelled = [label_rally(4000, 4100, [
        contact(4000, "racket", "near", player_slot="near_left"),
        contact(4020, "floor", in_out="in"),
        contact(4030, "glass", source="added"),
        contact(4060, "floor", in_out="out"),
    ], serve_checks={name: "yes" for name in SERVE_CHECKS})]
    serve_event = Event("s", "serve", 4000, 133.3, 0.9, calls=[yes(n) for n in SERVE_CHECKS] +
                        [Call("serve", "let", 0.9, 0.9, {"frame": 4000})])
    log = RallyLog(META, "r", 31, 4002, 4095, 0, 0, events=[serve_event,
        predicted_contact(1, 4001, "racket"),
        predicted_contact(2, 4022, "floor", [Call("in_out", "in", 0.97, 0.97, {"frame": 4022})]),
        predicted_contact(3, 4031, "mesh"),                                       # glass called mesh
        predicted_contact(4, 4050, "floor"),                                      # a false bounce
        predicted_contact(5, 4061, "floor", [Call("in_out", "abstain", 0.4, 0.6, {})]),
    ], outcome=Call("rally_outcome", "near", 0.95, 0.95, {"frame": 4060}))
    result = load_script("score_eval").evaluate(labelled, [log])
    assert result["contacts"]["matched"] == 4 and result["contacts"]["predicted"] == 5
    floor = result["surfaces"]["per_surface"]["floor"]
    assert (floor["labelled"], floor["predicted"], floor["true_positives"]) == (2, 3, 2)
    assert result["surfaces"]["per_surface"]["glass"]["recall"] == 0.0
    # In/out answers are never scored; the floor at 4020 is followed by the glass, so it was in, and 4022 says in.
    assert "in_out" not in result and "in_out" not in result["report"]["calls"]
    known_in = result["report"]["in_out_play_continued"]
    assert known_in["accuracy_on_calls_made"]["numerator"] == 1 == known_in["accuracy_on_calls_made"]["denominator"]
    serve_bounce = result["in_out_checks"]["serve_bounce_vs_lands_in_box"]
    assert (serve_bounce["compared"], serve_bounce["agree"]) == (1, 1)
    assert result["first_labels"]["label_counts"]["bounces"]["glass"] == 0           # the added glass
    assert result["report"]["label_counts"]["bounces"]["glass"] == 1
    assert result["serve"]["legality"]["accuracy_on_calls_made"] == 1.0      # let counts as legal
    assert result["rallies"]["start_error_frames"]["median"] == 2.0
    assert result["rallies"]["end_error_frames"]["median"] == 5.0
    assert result["outcome"]["accuracy_on_calls_made"] == 1.0


def test_score_eval_script_writes_json_and_markdown(tmp_path, monkeypatch):
    tool = load_script("score_eval")
    save_rallies(tmp_path / "labels" / "eval" / "rallies.json", {"meta": {"video": "v"}, "rallies": [
        label_rally(4000, 4100, [contact(4020, "floor", in_out="in")])]})
    pred = tmp_path / "events"
    pred.mkdir()
    log = RallyLog(META, "r", 31, 4000, 4100, 0, 0, events=[predicted_contact(1, 4021, "floor")])
    (pred / "r004000.json").write_text(log.to_json())
    (pred / "broken.json").write_text(RallyLog({}, "x", 1, 5, 1, 0, 0).to_json())
    monkeypatch.setattr("sys.argv", ["score_eval.py", "--split", "eval", "--pred", str(pred),
                                     "--labels-dir", str(tmp_path / "labels"), "--out", str(tmp_path / "eval.json"),
                                     "--write-md"])
    tool.main()
    page = (tmp_path / "eval.md").read_text()
    assert "Rally segmentation" in page and "| floor | 1 | 1 | 100.0% [100.0, 100.0] (1/1) |" in page


def test_an_added_bounce_doubling_a_labelled_one_of_the_same_type_is_left_out_of_the_sensitivity_check():
    contacts = [contact(100, "glass"), contact(102, "glass", source="added"),     # doubles the proposal at 100
                contact(150, "floor", source="added"), contact(152, "floor", source="added"),  # added twice
                contact(160, "floor", source="added"), contact(161, "glass", source="added")]  # two surfaces: kept
    kept = score.without_double_added(contacts)
    assert [(c["frame"], c["type"]) for c in kept] == [(100, "glass"), (150, "floor"), (160, "floor"), (161, "glass")]
    assert score.without_added(contacts) == [contacts[0]]
