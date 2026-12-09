"""Tests for scoring ball candidates against labels (padel.evaluation.ball, src/scripts/eval_ball.py,
src/scripts/bakeoff_report.py) on small synthetic files with known answers."""

import csv
import json

import numpy as np
import pytest

from conftest import load_script
from padel.evaluation import ball
from padel.evaluation.ball_crops import CROP_PX, ball_crop, crop_origin, montage
from padel.io.labels import save_ball_labels

STRETCH_FRAMES = list(range(600, 612, 3))     # 600, 603, 606, 609: all dev


def labels_file(frames, shot_id=7):
    return {"meta": {"video": "v.mp4"}, "rejected_stretches": [],
            "stretches": [{"stretch_id": 0, "shot_id": shot_id, "start_frame": 600, "end_frame": 612,
                           "label_frames": STRETCH_FRAMES}],
            "frames": frames}


def visible(frame, x=100.0, y=100.0):
    return {"frame": frame, "stretch_id": 0, "status": "visible", "x": x, "y": y}


def status(frame, value):
    return {"frame": frame, "stretch_id": 0, "status": value}


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["frame", "rank", "x", "y", "score"])
        writer.writerows(rows)
    return path


# Known answers: frame 600 rank-1 is 10 px off (score 0.9), frame 603 is 20 px
# off but weak (0.3), frame 606 is unsure (skipped), frame 609 has no ball
# but a 0.6 peak (false detection at thresholds <= 0.6).
LABELS = labels_file([visible(600), visible(603), status(606, "unsure"), status(609, "not_visible")])
ROWS = [
    (600, 2, 500, 500, 0.4), (600, 1, 110, 100, 0.9),
    (603, 1, 100, 120, 0.3),
    (606, 1, 900, 900, 0.9),
    (609, 1, 50, 50, 0.6),
]


def test_read_candidates_sorts_peaks_by_rank(tmp_path):
    candidates = ball.read_candidates([write_csv(tmp_path / "shot_7.csv", ROWS)])
    assert [peak["rank"] for peak in candidates[600]] == [1, 2]
    assert candidates[600][0]["x"] == 110.0


def test_read_candidates_refuses_other_columns(tmp_path):
    path = tmp_path / "old.csv"
    path.write_text("Frame,Visibility,X,Y\n0,1,5,5\n")
    with pytest.raises(ValueError, match="columns"):
        ball.read_candidates([path])


def test_detection_is_rank_one_at_or_above_threshold(tmp_path):
    candidates = ball.read_candidates([write_csv(tmp_path / "shot_7.csv", ROWS)])
    detections = ball.detections_at(candidates, 0.6)
    assert detections[600]["visible"] and detections[609]["visible"]   # 0.6 >= 0.6
    assert not detections[603]["visible"]


def test_known_answers_at_two_thresholds(tmp_path):
    files = [write_csv(tmp_path / "shot_7.csv", ROWS)]
    low = ball.evaluate(LABELS, files, threshold=0.2)["headline"]
    assert low["visible_frames"] == 2 and low["not_visible_frames"] == 1     # unsure skipped
    assert low["within_15px_share"] == 0.5          # 10 px yes, 20 px no
    assert low["within_30px_share"] == 1.0
    assert low["median_error_px"] == pytest.approx(15.0)
    assert low["false_detection_share"] == 1.0
    high = ball.evaluate(LABELS, files, threshold=0.7)["headline"]
    assert high["detected_share"] == 0.5 and high["within_15px_share"] == 0.5
    assert high["false_detection_share"] == 0.0


def test_best_threshold_keeps_false_detections_under_the_bar(tmp_path):
    result = ball.evaluate(LABELS, [write_csv(tmp_path / "shot_7.csv", ROWS)])
    # Thresholds up to 0.6 accept the false peak at 609; 0.7 is the lowest that
    # does not, and nothing above it finds more balls, so ties go to 0.9.
    assert result["best"]["threshold"] == 0.9
    assert result["best"]["false_detection_share"] == 0.0
    assert [row["threshold"] for row in result["sweep"]] == list(ball.SWEEP_THRESHOLDS)


def test_best_threshold_falls_back_when_nothing_clears_false_detections():
    def summary(threshold, within, false_share):
        return {"threshold": threshold, "visible": {"within_15px_share": within},
                "not_visible": {"false_detection_share": false_share}}
    chosen = ball.best_threshold([summary(0.1, 0.9, 0.5), summary(0.5, 0.7, 0.2)])
    assert chosen["threshold"] == 0.5        # 0.7 - 0.2 beats 0.9 - 0.5


def test_missing_shot_file_is_reported_and_its_frames_not_scored(tmp_path):
    files = [write_csv(tmp_path / "shot_99.csv", ROWS)]
    result = ball.evaluate(LABELS, files)
    assert result["shots_without_predictions"] == [7]
    assert result["headline"]["visible_frames"] == 0


def test_wilson_interval_known_value():
    low, high = ball.wilson_interval(8, 10)
    assert low == pytest.approx(0.4902, abs=1e-4) and high == pytest.approx(0.9433, abs=1e-4)
    assert ball.wilson_interval(0, 0) is None


def test_meets_bar():
    assert ball.meets_bar({"within_15px_share": 0.8, "false_detection_share": 0.09})
    assert not ball.meets_bar({"within_15px_share": 0.8, "false_detection_share": 0.10})
    assert not ball.meets_bar({"within_15px_share": 0.79, "false_detection_share": 0.0})


# ------------------------------------------------------------------ crops

def test_crop_origin_stays_inside_the_frame():
    assert crop_origin((5, 5), (1080, 1920, 3)) == (0, 0)
    assert crop_origin((1915, 1075), (1080, 1920, 3)) == (1920 - CROP_PX, 1080 - CROP_PX)
    assert crop_origin((960, 540), (1080, 1920, 3)) == (880, 460)


def test_ball_crop_draws_label_green_and_prediction_red():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    crop = ball_crop(frame, (960, 540), (970, 540), "")
    assert crop.shape == (CROP_PX, CROP_PX, 3)
    assert crop[:, :, 1].max() > 0       # green circle
    assert crop[:, :, 2].max() > 0       # red cross
    far = ball_crop(frame, (960, 540), (1500, 540), "")    # prediction off the crop: arrow on the right
    red_columns = np.nonzero(far[:, :, 2].max(axis=0))[0]
    assert red_columns.min() > CROP_PX // 2


def test_montage_pads_the_last_row():
    tiles = [np.full((4, 4, 3), i, np.uint8) for i in range(7)]
    assert montage(tiles, columns=5).shape == (8, 20, 3)


# ---------------------------------------------------------------- scripts

def test_eval_ball_script_writes_report(tmp_path):
    labels_path = tmp_path / "dev" / "ball_bakeoff.json"
    save_ball_labels(labels_path, LABELS)
    model = tmp_path / "ball" / "wasb_tennis"
    write_csv(model / "shot_7.csv", ROWS)
    (model / "run.json").write_text(json.dumps({"fps": 12.5, "device": "mps"}))
    report = load_script("eval_ball").build_report(labels_path, model, 0.5)
    assert report["meta"]["run"]["fps"] == 12.5
    assert report["headline"]["within_15px_share"] == 0.5
    assert len(report["per_frame"]) == 3


def test_bakeoff_report_picks_winner_and_writes_verdict(tmp_path):
    report = load_script("bakeoff_report")
    labels_path = tmp_path / "dev" / "ball_bakeoff.json"
    save_ball_labels(labels_path, LABELS)
    write_csv(tmp_path / "ball" / "good" / "shot_7.csv", [(600, 1, 101, 100, 0.9), (603, 1, 100, 101, 0.9)])
    write_csv(tmp_path / "ball" / "bad" / "shot_7.csv", ROWS)
    results = {folder.name: report.evaluate_model(LABELS, folder, 0.5)
               for folder in report.model_folders(tmp_path / "ball")}
    assert report.pick_winner(results) == "good"
    assert "use it zero-shot" in report.verdict(results)
    meta = {"created_utc": "now", "code_commit": "abc"}
    page = report.markdown(labels_path, LABELS, results, 0.5, {}, meta)
    assert "dev data" in page and "| good |" in page


def test_bakeoff_report_refuses_a_model_that_skipped_a_labelled_shot(tmp_path):
    report = load_script("bakeoff_report")
    write_csv(tmp_path / "ball" / "lazy" / "shot_3.csv", ROWS)
    with pytest.raises(ValueError, match="no CSV for labelled shots"):
        report.evaluate_model(LABELS, tmp_path / "ball" / "lazy", 0.5)
