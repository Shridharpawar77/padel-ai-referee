"""Tests for shot labelling, boundary scoring and the shot classifier, on synthetic data."""

import numpy as np
import pytest

from conftest import load_script
from padel.evaluation.shots import boundary_counts, boundary_scores, confusion_matrix, per_class_scores
from padel.io.labels import load_shot_labels
from padel.labelling.shots import SHOT_KEYS, ShotLabelSession

# Frames 0-3596 are dev, 3597-7192 eval.
SHOTS = [{"shot_id": 0, "start_frame": 0, "end_frame": 100},
         {"shot_id": 1, "start_frame": 100, "end_frame": 250},
         {"shot_id": 2, "start_frame": 250, "end_frame": 400}]
PRELABELS = {1: {"shot_id": 1, "prelabel": "replay", "p_live": 0.1, "scores": {"replay": 0.8, "live": 0.1}}}


def new_session(tmp_path):
    path = tmp_path / "shots_rotterdam.json"
    return ShotLabelSession(SHOTS, PRELABELS, {"meta": {"video": "v"}, "shots": []}, path), path


# --------------------------------------------------------------- session

def test_class_key_saves_with_split_and_moves_on(tmp_path):
    session, path = new_session(tmp_path)
    session.handle(SHOT_KEYS["l"])
    saved = load_shot_labels(path)["shots"]
    assert saved == [{"shot_id": 0, "start_frame": 0, "end_frame": 100, "split": "dev", "class": "live",
                      "missed_cuts": 0, "false_cut": False, "prelabel": None}]
    assert session.shot()["shot_id"] == 1


def test_flags_before_the_class_are_saved_with_it(tmp_path):
    session, path = new_session(tmp_path)
    session.handle("next")
    session.handle(SHOT_KEYS["x"])
    session.handle(SHOT_KEYS["x"])
    session.handle(SHOT_KEYS["m"])
    assert not path.exists()                 # nothing saved until the class is set
    session.handle(SHOT_KEYS["enter"])       # accept pre-label "replay"
    entry = load_shot_labels(path)["shots"][0]
    assert (entry["class"], entry["missed_cuts"], entry["false_cut"], entry["prelabel"]) == ("replay", 2, True, "replay")


def test_flags_on_a_labelled_shot_save_at_once_and_undo(tmp_path):
    session, path = new_session(tmp_path)
    session.handle("live")
    session.handle("previous")
    session.handle("missed_cut")
    assert load_shot_labels(path)["shots"][0]["missed_cuts"] == 1
    session.handle("undo")
    assert load_shot_labels(path)["shots"][0]["missed_cuts"] == 0


def test_moving_away_drops_pending_flags(tmp_path):
    session, _ = new_session(tmp_path)
    session.handle("missed_cut")
    session.handle("next")
    session.handle("previous")
    assert session.flags() == {"missed_cuts": 0, "false_cut": False}


def test_first_shot_cannot_have_a_false_cut(tmp_path):
    session, _ = new_session(tmp_path)
    session.handle("false_cut")
    assert session.flags()["false_cut"] is False
    assert "no cut" in session.message


def test_enter_without_prelabel_does_nothing(tmp_path):
    session, path = new_session(tmp_path)
    session.handle("accept")
    assert not path.exists() and session.index == 0


def test_resume_at_first_unlabelled_shot(tmp_path):
    session, path = new_session(tmp_path)
    session.handle("live")
    resumed = ShotLabelSession(SHOTS, PRELABELS, load_shot_labels(path), path)
    assert resumed.shot()["shot_id"] == 1


def test_render_shot_canvas(tmp_path):
    tool = load_script("label_shots")
    session, _ = new_session(tmp_path)
    session.handle("next")
    wanted = tool.thumbnail_frames(session.shot())
    assert wanted["before_cut"] == 99 and wanted["first"] == 100 and wanted["grid"][-1] == 249
    thumbs = {i: np.full((270, 480, 3), 80, np.uint8) for i in [99, 100, *wanted["grid"]]}
    canvas = tool.render(session, thumbs)
    assert canvas.shape[1] == 960 + tool.PANEL_WIDTH_PX


# -------------------------------------------------------------- boundaries

def label(shot_id, start, end, split, missed=0, false=False):
    return {"shot_id": shot_id, "start_frame": start, "end_frame": end, "split": split, "class": "live",
            "missed_cuts": missed, "false_cut": false, "prelabel": None}


def test_boundary_counts_and_scores_by_split():
    shots = [
        label(0, 0, 100, "dev", missed=1),                 # no cut at frame 0; one missed
        label(1, 100, 200, "dev", false=True),             # a false cut
        label(2, 200, 300, "dev"),                         # a true cut
        label(3, 3590, 3610, "straddle", missed=2),        # cut in dev; its misses count nowhere
        label(4, 4000, 4100, "eval"),                      # a true eval cut
    ]
    counts = boundary_counts(shots)
    assert counts["dev"] == {"shots": 3, "detected": 3, "false": 1, "missed": 1}
    assert counts["eval"] == {"shots": 1, "detected": 1, "false": 0, "missed": 0}
    dev = boundary_scores(counts["dev"])
    assert dev["precision"] == pytest.approx(2 / 3)
    assert dev["recall"] == pytest.approx(2 / 3)       # 2 true detected of 2 + 1 missed
    assert boundary_scores({"shots": 0, "detected": 0, "false": 0, "missed": 0})["precision"] is None


def test_confusion_and_per_class():
    true = ["live", "live", "replay", "graphic"]
    predicted = ["live", "uncertain", "live", "graphic"]
    assert confusion_matrix(true, predicted, ["graphic", "live", "replay"],
                            ["graphic", "live", "replay", "uncertain"]) == [[1, 0, 0, 0], [0, 1, 0, 1], [0, 1, 0, 0]]
    scores = per_class_scores(true, predicted, ["live", "replay"])
    assert scores["live"] == {"support": 2, "predicted": 2, "precision": 0.5, "recall": 0.5}
    assert scores["replay"]["precision"] is None


# -------------------------------------------------------------- classifier

def synthetic_features(rng, classes_per_shot):
    """Each class gets its own direction in a 512-d space, plus noise; motion separates replays."""
    centres = {name: rng.normal(size=512) for name in ("live", "replay", "graphic")}
    clip = np.array([centres[name] + 0.3 * rng.normal(size=512) for name in classes_per_shot])
    motion = np.array([0.3 if name == "replay" else 1.0 for name in classes_per_shot]) + 0.05 * rng.normal(size=len(classes_per_shot))
    return {"shot_id": np.arange(len(classes_per_shot)), "clip": clip, "motion": motion}


def test_classifier_trains_on_dev_and_scores_eval():
    tool = load_script("train_shot_classifier")
    rng = np.random.default_rng(0)
    classes = ["live"] * 30 + ["replay"] * 12 + ["graphic"] * 8
    features = synthetic_features(rng, classes * 2)
    # The first 50 shots are dev (frames < 3597), the next 50 eval.
    entries = []
    for i, name in enumerate(classes * 2):
        start = i * 10 if i < 50 else 4000 + i * 10
        entries.append(label(i, start, start + 10, "dev" if i < 50 else "eval") | {"class": name})
    labels = {"meta": {}, "shots": entries}
    trained = tool.train(features, labels)
    assert trained["dev_shots"] == 50
    assert 0.0 <= trained["threshold"] < 1.0
    result = tool.evaluate_on_eval(trained["model"], trained["threshold"], features, labels)
    assert result["live_precision"] == 1.0 and result["live_recall"] >= 0.9
    assert sum(map(sum, result["confusion"])) == 50
    shots = [{"shot_id": e["shot_id"], "start_frame": e["start_frame"], "end_frame": e["end_frame"]} for e in entries]
    rows = tool.classify_all(trained["model"], trained["threshold"], features, shots, labels)
    assert len(rows) == 100 and rows[0]["in_training"] and not rows[-1]["in_training"]


def test_decide_marks_low_confidence_uncertain():
    tool = load_script("train_shot_classifier")
    probabilities = np.array([[0.9, 0.1], [0.55, 0.45]])
    assert tool.decide(probabilities, ["live", "replay"], 0.6) == ["live", "uncertain"]


def test_pick_threshold_is_the_lowest_reaching_the_precision_target():
    tool = load_script("train_shot_classifier")
    # Shot 1 is a replay the model calls live with p = 0.6: any threshold
    # above 0.6 drops it and makes live precision 100%.
    probabilities = np.array([[0.95, 0.05], [0.6, 0.4], [0.9, 0.1], [0.2, 0.8]])
    threshold, table = tool.pick_threshold(probabilities, ["live", "replay"], ["live", "replay", "live", "replay"])
    assert threshold == 0.65
    assert len(table) == len(tool.THRESHOLD_GRID)
