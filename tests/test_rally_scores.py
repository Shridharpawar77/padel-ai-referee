"""The eval report's per-rally scores (padel.evaluation.rally_scores) and score_eval.py on synthetic rallies."""

import json

import pytest

from conftest import load_script
from padel.evaluation.rally_scores import rally_report
from padel.io.event_log import Call, Event, RallyLog
from padel.io.labels import save_rallies

META = {"code_commit": "test", "models": []}


def label_rally(start, end, contacts, serve=None):
    return {"rally_id": f"r{start:06d}", "shot_id": 31, "start_frame": start, "end_frame": end,
            "starts_mid_rally": True, "cut_before_end": False, "split": "eval", "contacts": contacts,
            "serve": serve, "point_won_by": "near", "end_reason": "double_bounce"}


def contact(frame, kind, **extra):
    return {"frame": frame, "type": kind, "x": 1.0, "y": 1.0, "side": "far", **extra}


def event(i, frame, surface, calls=()):
    return Event(f"e{i}", "contact", frame, frame / 30, 0.9, surface, "far", [1.0, 1.0], None, list(calls))


def in_out(decision, p, confidence):
    return Call("in_out", decision, p, confidence, {"frame": 1})


def world():
    """Two finished rallies and one unfinished, with a log for each finished one."""
    first = label_rally(4000, 4100, [contact(4000, "racket", player_slot="far_left"), contact(4020, "floor", in_out="in"),
                                     contact(4030, "glass"), contact(4060, "floor", in_out="out")])
    second = label_rally(6000, 6100, [contact(6010, "floor", in_out="in")])
    unfinished = dict(label_rally(5000, 5100, [contact(5010, "floor", in_out="in")]), end_frame=None)
    logs = [RallyLog(META, "a", 31, 4000, 4100, 0, 0, events=[
                event(1, 4001, "racket"), event(2, 4022, "floor", [in_out("in", 0.97, 0.97)]),
                event(3, 4031, "mesh"),                                     # glass called mesh
                event(4, 4050, "floor"),                                    # a false bounce
                event(5, 4061, "floor", [in_out("abstain", 0.4, 0.6)]),     # abstains, but leans out: right
                event(6, 4080, "racket")]),                                 # a hit nobody labelled
            RallyLog(META, "b", 32, 6000, 6100, 0, 0, events=[event(7, 6011, "floor", [in_out("in", 0.95, 0.95)])])]
    return [first, second], unfinished, logs


def test_bounce_surfaces_only_and_hits_as_a_precision_lower_bound():
    labelled, _, logs = world()
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert report["label_counts"] == {"rallies": 2, "serves": 0, "bounces": {"floor": 3, "glass": 1, "mesh": 0, "net": 0},
                                      "unsure_other": 0, "predictions_left_out_with_unsure": 0}
    detection = report["bounces"]["detection"]
    assert (detection["precision"]["numerator"], detection["precision"]["denominator"]) == (4, 5)
    assert detection["recall"]["value"] == 1.0
    floor = report["bounces"]["per_surface"]["floor"]
    assert floor["precision"]["value"] == 0.75 and floor["recall"]["value"] == 1.0
    assert report["bounces"]["per_surface"]["glass"]["recall"]["value"] == 0.0
    racket = report["hits"]["racket"]
    assert racket["predicted"] == 2 and racket["precision_lower_bound"]["value"] == 0.5
    assert "recall" not in json.dumps(report["hits"])


def test_an_other_label_and_the_prediction_matched_to_it_are_left_out_of_every_score():
    labelled, _, logs = world()
    # The reviewer could not tell what the false bounce at 4050 was, and typed it O.
    labelled[0]["contacts"].append(contact(4049, "other"))
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert report["label_counts"]["unsure_other"] == 1
    assert report["label_counts"]["predictions_left_out_with_unsure"] == 1
    detection = report["bounces"]["detection"]
    assert (detection["precision"]["numerator"], detection["precision"]["denominator"]) == (4, 4)
    assert report["bounces"]["per_surface"]["floor"]["precision"]["value"] == 1.0


def test_an_other_label_with_no_prediction_near_it_drops_nothing_else():
    labelled, _, logs = world()
    labelled[1]["contacts"].append(contact(6050, "other"))
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert report["label_counts"]["unsure_other"] == 1
    assert report["label_counts"]["predictions_left_out_with_unsure"] == 0
    assert report["bounces"]["detection"]["precision"]["denominator"] == 5


def test_a_contact_under_the_decision_p_counts_only_among_all_candidates():
    labelled, _, logs = world()
    logs[0].events[3] = Event("e4", "contact", 4050, 4050 / 30, 0.2, "floor", "far", [1.0, 1.0], None, [])
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert report["bounces"]["detection"]["precision"]["denominator"] == 4
    assert report["bounces_all_candidates"]["detection"]["precision"]["denominator"] == 5
    assert report["bounces"]["detection"]["recall"]["value"] == 1.0


SERVE_CHECKS = ("below_waist", "bounce_behind_line", "server_behind_line", "lands_in_box")


def with_serves(labelled, logs, box_calls):
    """Give both finished rallies a labelled serve (every check yes) and a logged serve whose lands_in_box call
    is box_calls[k]; the other checks are left uncalled."""
    for k, (rally, log) in enumerate(zip(labelled, logs)):
        rally["serve"] = {"hit_frame": rally["start_frame"], "x": 1.0, "y": 1.0, "server_slot": "far_left",
                          "checks": {name: "yes" for name in SERVE_CHECKS}}
        log.events.insert(0, Event(f"s{k}", "serve", rally["start_frame"], 0.0, 0.9, calls=[box_calls[k]]))
    return labelled, logs


def box(decision, p, confidence, if_real=None):
    evidence = {"frame": 1} if if_real is None else {"frame": 1, "confidence_if_event_real": if_real}
    return Call("lands_in_box", decision, p, confidence, evidence)


def test_in_out_answers_are_never_scored_but_bounces_the_rally_shows_were_in_are():
    labelled, _, logs = world()
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert "in_out" not in report["calls"] and "in_out" not in report["coverage"]
    # 4020 is followed by the glass at 4030: in, and 4022 leans in. 4060 and 6010 end their rallies: unknown.
    known_in = report["in_out_play_continued"]
    assert known_in["accuracy_if_forced"]["numerator"] == 1 == known_in["accuracy_if_forced"]["denominator"]
    logs[0].events[1] = event(2, 4022, "floor", [in_out("abstain", 0.3, 0.7)])     # now leans out: wrong
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    assert report["in_out_play_continued"]["accuracy_if_forced"]["value"] == 0.0


def test_bounces_are_counted_per_half_by_the_label_side_and_the_logged_side():
    labelled, _, logs = world()
    labelled[0]["contacts"][1]["side"] = "near"                     # the floor at 4020, matched by 4022 (far)
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    halves = report["bounces_all_candidates"]["per_half"]
    assert (halves["near"]["labelled"], halves["near"]["predicted"]) == (1, 0)
    assert halves["near"]["recall"]["value"] == 1.0 and halves["near"]["precision"]["value"] is None
    assert halves["far"]["recall"]["value"] == 1.0 and halves["far"]["precision"]["value"] == 0.8


def test_coverage_and_reliability_can_use_the_confidence_if_the_event_is_real():
    labelled, logs = with_serves(*world()[::2], [box("yes", 0.97, 0.95), box("abstain", 0.97, 0.97 * 0.5, 0.97)])
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    stored = {row["threshold"]: row for row in report["coverage"]["lands_in_box"]}
    real = {row["threshold"]: row for row in report["coverage_if_event_real"]["lands_in_box"]}
    assert stored[0.9]["calls_made"] == 1 and real[0.9]["calls_made"] == 2
    bins = report["reliability"]["lands_in_box"]
    assert sum(b["n"] for b in bins["stored"]) == 2 and bins["stored"][0]["high"] == 0.5
    assert all(b["low"] >= 0.5 for b in bins["if_event_real"])


def test_calls_carry_abstain_rates_and_intervals_over_rallies():
    labelled, logs = with_serves(*world()[::2], [box("yes", 0.97, 0.97), box("abstain", 0.4, 0.6)])
    report = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)
    calls = report["calls"]["lands_in_box"]
    assert calls["n"] == 2 and calls["rallies_with_calls"] == 2
    assert calls["accuracy_on_calls_made"]["value"] == 1.0
    assert calls["abstain_rate"]["value"] == pytest.approx(1 / 2)
    low, high = calls["abstain_rate"]["ci95"]
    assert 0.0 <= low <= 1 / 2 <= high <= 1.0
    assert calls["accuracy_if_forced"]["value"] == pytest.approx(1 / 2)    # the abstention leans "no": wrong


def test_the_coverage_curve_moves_the_threshold():
    labelled, logs = with_serves(*world()[::2], [box("yes", 0.97, 0.97), box("yes", 0.92, 0.92)])
    curve = rally_report(labelled, {"r004000": logs[0], "r006000": logs[1]}, logs)["coverage"]["all calls"]
    by_threshold = {row["threshold"]: row for row in curve}
    assert by_threshold[0.5]["coverage"] == 1.0 and by_threshold[0.5]["accuracy"] == 1.0
    assert by_threshold[0.0]["coverage"] == 1.0          # threshold 0: every call answered by its leaning
    assert by_threshold[0.95]["calls_made"] == 1
    assert by_threshold[1.0]["coverage"] == 0.0 and by_threshold[1.0]["accuracy"] is None


def test_score_eval_leaves_unfinished_rallies_out_and_scores_live_play(tmp_path, monkeypatch):
    labelled, unfinished, logs = world()
    labels = tmp_path / "labels"
    save_rallies(labels / "eval" / "rallies.json", {"meta": {"video": "v"}, "rallies": [*labelled, unfinished]})
    shots = [{"shot_id": s, "start_frame": 4000, "end_frame": 4100, "split": "eval", "class": c, "missed_cuts": 0,
              "false_cut": False, "prelabel": None} for s, c in ((1, "live"), (2, "live"), (3, "replay"))]
    (labels / "shots_rotterdam.json").write_text(json.dumps({"meta": {"video": "v"}, "shots": shots}))
    classified = tmp_path / "shots_classified_dev.json"
    classified.write_text(json.dumps({"meta": {}, "shots": [{"shot_id": 1, "live": True}, {"shot_id": 2, "live": False},
                                                             {"shot_id": 3, "live": False}]}))
    rallies = tmp_path / "rallies"
    rallies.mkdir()
    for i, log in enumerate(logs):
        (rallies / f"shot_{i:03d}.json").write_text(log.to_json())
    monkeypatch.setattr("sys.argv", ["score_eval.py", "--split", "eval", "--rallies", str(rallies), "--labels-dir",
                                     str(labels), "--shots-pred", str(classified), "--out", str(tmp_path / "eval.json"),
                                     "--write-md"])
    load_script("score_eval").main()
    result = json.loads((tmp_path / "eval.json").read_text())
    assert result["meta"]["unfinished_labelled_rallies"] == 1 and result["report"]["label_counts"]["rallies"] == 2
    assert result["shots"]["accuracy"] == pytest.approx(2 / 3) and result["shots"]["recall_live"] == 0.5
    page = (tmp_path / "eval.md").read_text()
    assert "2 finished labelled rallies (1 unfinished left out)" in page
    assert "precision only, a lower bound" in page and "Abstain rate [95%]" in page
    assert "At the frozen threshold" in page


def test_score_eval_prints_the_headline_it_wrote(tmp_path, monkeypatch, capsys):
    # Session P: the README's scoring command shows the numbers on screen, the same cells as eval.md's headline.
    labelled, _, logs = world()
    labels = tmp_path / "labels"
    save_rallies(labels / "eval" / "rallies.json", {"meta": {"video": "v"}, "rallies": labelled})
    rallies = tmp_path / "rallies"
    rallies.mkdir()
    for i, log in enumerate(logs):
        (rallies / f"shot_{i:03d}.json").write_text(log.to_json())
    monkeypatch.setattr("sys.argv", ["score_eval.py", "--split", "eval", "--rallies", str(rallies), "--labels-dir",
                                     str(labels), "--out", str(tmp_path / "eval.json")])
    tool = load_script("score_eval")
    tool.main()
    printed = capsys.readouterr().out
    cells = tool.headline_rows(json.loads((tmp_path / "eval.json").read_text()))
    assert "Bounce precision, asserted (P(real) >= 0.5)" in cells
    assert all(f"  {measure}: {value}" in printed for measure, value in cells.items())
