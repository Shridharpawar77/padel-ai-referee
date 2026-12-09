"""Tests for loading, validating and saving label files (padel.io.labels)."""

import json

import pytest

from padel.io import labels

# Frames 0-3596 are dev and 3597-7192 eval (src/configs/splits.yaml, 120 s blocks).
DEV_FRAME, EVAL_FRAME, LAST_DEV_FRAME = 600, 4000, 3596
META = {"video": "data/raw/MO6ZyevAtdU.mp4"}


def shot(shot_id=7, start=453, end=1037, **changes):
    entry = {"shot_id": shot_id, "start_frame": start, "end_frame": end, "split": "dev",
             "class": "live", "missed_cuts": 0, "false_cut": False, "prelabel": "live"}
    return {**entry, **changes}


def ball_file(frames):
    return {"meta": dict(META), "rejected_stretches": [],
            "stretches": [{"stretch_id": 0, "shot_id": 7, "start_frame": 600, "end_frame": 720,
                           "label_frames": list(range(600, 720, 3))}],
            "frames": frames}


def rally(start=EVAL_FRAME, end=EVAL_FRAME + 150, **changes):
    entry = {
        "rally_id": labels.rally_id_for(start), "shot_id": 31, "start_frame": start, "end_frame": end,
        "starts_mid_rally": False, "cut_before_end": False, "split": "eval",
        "contacts": [
            {"frame": start, "type": "racket", "x": 900.0, "y": 650.0, "side": "near",
             "player_slot": "near_right"},
            {"frame": start + 20, "type": "floor", "x": 830.0, "y": 350.0, "side": "far", "in_out": "in"},
            {"frame": start + 25, "type": "net", "x": 830.0, "y": 450.0, "side": None},
        ],
        "serve": {"hit_frame": start, "x": 900.0, "y": 650.0, "server_slot": "near_right",
                  "checks": {name: "yes" for name in labels.SERVE_CHECKS}},
        "point_won_by": "far", "end_reason": "double_bounce",
    }
    return {**entry, **changes}


# ----------------------------------------------------------------- shots

def test_valid_shot_file_has_no_problems():
    assert labels.validate_shot_labels({"meta": META, "shots": [shot()]}) == []


def test_shot_split_must_match_its_frames():
    problems = labels.validate_shot_labels({"meta": META, "shots": [shot(start=3590, end=3610)]})
    assert any("split" in problem for problem in problems)
    assert labels.validate_shot_labels(
        {"meta": META, "shots": [shot(start=3590, end=3610, split="straddle")]}) == []


def test_shot_rejects_unknown_class_and_negative_missed_cuts():
    problems = labels.validate_shot_labels({"meta": META, "shots": [shot(**{"class": "crowd"}, missed_cuts=-1)]})
    assert len(problems) == 2


def test_shot_save_sorts_and_round_trips(tmp_path):
    path = tmp_path / "shots_rotterdam.json"
    labels.save_shot_labels(path, {"meta": dict(META), "shots": [shot(9, 1037, 1200), shot(7)]})
    loaded = labels.load_shot_labels(path)
    assert [entry["shot_id"] for entry in loaded["shots"]] == [7, 9]
    assert "updated_utc" in loaded["meta"]


# ------------------------------------------------------------------ ball

def test_ball_labels_round_trip_in_dev_folder(tmp_path):
    path = tmp_path / "dev" / "ball_bakeoff.json"
    data = ball_file([
        {"frame": 603, "stretch_id": 0, "status": "not_visible"},
        {"frame": 600, "stretch_id": 0, "status": "visible", "x": 812.5, "y": 403.0},
        {"frame": 606, "stretch_id": 0, "status": "unsure"},
    ])
    labels.save_ball_labels(path, data)
    assert [label["frame"] for label in labels.load_ball_labels(path)["frames"]] == [600, 603, 606]


def test_ball_labels_refuse_wrong_split_folder(tmp_path):
    data = ball_file([{"frame": 600, "stretch_id": 0, "status": "not_visible"}])
    with pytest.raises(ValueError, match="is in dev, not eval"):
        labels.save_ball_labels(tmp_path / "eval" / "ball_x.json", data)


def test_ball_label_checks_position_and_frame_membership():
    data = ball_file([
        {"frame": 600, "stretch_id": 0, "status": "visible", "x": 2000.0, "y": 10.0},  # off frame
        {"frame": 601, "stretch_id": 0, "status": "not_visible"},                       # not a label frame
        {"frame": 603, "stretch_id": 0, "status": "not_visible", "x": 5.0, "y": 5.0},   # x on hidden ball
    ])
    problems = labels.validate_ball_labels(data, "dev")
    assert len(problems) == 3


def test_rejected_stretch_cannot_also_be_in_use():
    data = ball_file([])
    data["rejected_stretches"] = [{"stretch_id": 0, "reason": "not live play"}]
    assert labels.validate_ball_labels(data, "dev") == ["rejected_stretches[0]: stretch 0 is also in use"]


def test_save_is_atomic_and_leaves_no_temporary_file(tmp_path):
    path = tmp_path / "dev" / "ball_bakeoff.json"
    labels.save_ball_labels(path, ball_file([]))
    assert sorted(p.name for p in path.parent.iterdir()) == ["ball_bakeoff.json"]
    assert json.loads(path.read_text())["frames"] == []


def test_invalid_save_keeps_the_old_file(tmp_path):
    path = tmp_path / "dev" / "ball_bakeoff.json"
    labels.save_ball_labels(path, ball_file([{"frame": 600, "stretch_id": 0, "status": "unsure"}]))
    with pytest.raises(ValueError):
        labels.save_ball_labels(path, ball_file([{"frame": 600, "stretch_id": 0, "status": "maybe"}]))
    assert labels.load_ball_labels(path)["frames"][0]["status"] == "unsure"


# --------------------------------------------------------------- rallies

def test_valid_rally_file_has_no_problems():
    assert labels.validate_rallies({"meta": META, "rallies": [rally()]}, "eval") == []


def test_unfinished_rally_is_allowed_without_outcome():
    data = {"meta": META, "rallies": [rally(end=None, point_won_by=None, end_reason=None)]}
    assert labels.validate_rallies(data, "eval") == []


def test_finished_rally_needs_an_outcome():
    problems = labels.validate_rallies({"meta": META, "rallies": [rally(point_won_by=None)]}, "eval")
    assert any("point_won_by" in problem for problem in problems)


def test_straddling_rally_belongs_in_the_straddle_file():
    straddler = rally(start=LAST_DEV_FRAME - 10, end=LAST_DEV_FRAME + 10, split="straddle")
    straddler["serve"]["hit_frame"] = straddler["start_frame"]
    for contact, frame in zip(straddler["contacts"], (LAST_DEV_FRAME - 10, LAST_DEV_FRAME - 5, LAST_DEV_FRAME)):
        contact["frame"] = frame
    assert labels.validate_rallies({"meta": META, "rallies": [straddler]}, "straddle") == []
    assert labels.validate_rallies({"meta": META, "rallies": [straddler]}, "dev") != []


def test_contact_rules():
    bad = rally()
    bad["contacts"] = [
        {"frame": EVAL_FRAME + 500, "type": "floor", "x": 1.0, "y": 1.0, "side": "far", "in_out": "in"},  # after end
        {"frame": EVAL_FRAME + 5, "type": "glass", "x": 1.0, "y": 1.0, "side": "far", "in_out": "in"},   # in_out on glass
        {"frame": EVAL_FRAME + 6, "type": "racket", "x": 1.0, "y": 1.0, "side": "far"},                  # no slot
        {"frame": EVAL_FRAME + 7, "type": "floor", "x": None, "y": None, "side": None, "in_out": "out"},  # no side
    ]
    problems = labels.validate_rallies({"meta": META, "rallies": [bad]}, "eval")
    assert len(problems) == 4


def test_side_must_match_a_known_player_slot():
    bad = rally()
    bad["contacts"][0]["side"] = "far"                     # near_right hitting from the far side
    problems = labels.validate_rallies({"meta": META, "rallies": [bad]}, "eval")
    assert problems == ["rallies[0].contacts[0]: side 'far' contradicts player_slot near_right"]


def test_hidden_contact_may_have_no_position():
    hidden = rally()
    hidden["contacts"][1].update(x=None, y=None)
    assert labels.validate_rallies({"meta": META, "rallies": [hidden]}, "eval") == []


def test_serve_must_start_the_rally_and_have_four_checks():
    bad = rally()
    bad["serve"]["hit_frame"] = EVAL_FRAME + 1
    del bad["serve"]["checks"]["lands_in_box"]
    assert len(labels.validate_rallies({"meta": META, "rallies": [bad]}, "eval")) == 2


def test_overlapping_rallies_are_refused():
    data = {"meta": META, "rallies": [rally(), rally(start=EVAL_FRAME + 100, end=EVAL_FRAME + 300)]}
    data["rallies"][1]["serve"] = None
    data["rallies"][1]["contacts"] = []
    problems = labels.validate_rallies(data, "eval")
    assert problems == [f"rallies[1]: starts at {EVAL_FRAME + 100}, before the previous rally ends"]


def test_rallies_save_sorts_contacts(tmp_path):
    data = {"meta": dict(META), "rallies": [rally()]}
    data["rallies"][0]["contacts"].reverse()
    path = tmp_path / "eval" / "rallies.json"
    labels.save_rallies(path, data)
    frames = [contact["frame"] for contact in labels.load_rallies(path)["rallies"][0]["contacts"]]
    assert frames == sorted(frames)


# ---------------------------------------------------------- court points

def test_court_points_check_names_split_and_range():
    data = {"meta": META, "frames": [
        {"frame": DEV_FRAME, "points": {"near_t": [960.0, 800.0], "middle_of_nowhere": [1.0, 1.0]}},
        {"frame": EVAL_FRAME, "points": {"far_t": [5000.0, 1.0]}},
    ]}
    problems = labels.validate_court_points(data, "dev", {"near_t", "far_t"})
    assert len(problems) == 3


def test_court_points_round_trip(tmp_path):
    path = tmp_path / "dev" / "court_points.json"
    data = {"meta": dict(META), "frames": [{"frame": DEV_FRAME, "points": {"near_t": [960.0, 800.0]}}]}
    labels.save_court_points(path, data, {"near_t"})
    assert labels.load_court_points(path, {"near_t"})["frames"][0]["points"]["near_t"] == [960.0, 800.0]
