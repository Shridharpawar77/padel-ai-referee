"""Tests for ball scoring (padel.ball.scoring)."""

import pytest

from padel.ball.scoring import match_frames, summarise, worst_frames


def visible(frame, x, y):
    return {"frame": frame, "visible": True, "x": x, "y": y}


def hidden(frame):
    return {"frame": frame, "visible": False}


def predicted(x, y):
    return {"visible": True, "x": x, "y": y}


NO_BALL = {"visible": False, "x": 0.0, "y": 0.0}


def test_distance_thresholds_and_median():
    labels = [visible(0, 100, 100), visible(1, 100, 100), visible(2, 100, 100), visible(3, 100, 100)]
    predictions = {
        0: predicted(110, 100),  # 10 px: within 15 and 30
        1: predicted(100, 120),  # 20 px: within 30 only
        2: predicted(140, 130),  # 50 px: within neither
        3: NO_BALL,              # miss
    }
    summary = summarise(match_frames(labels, predictions, frame_height=1080))
    assert summary["visible"]["detected"] == 3
    assert summary["visible"]["within_15px"] == 1
    assert summary["visible"]["within_30px"] == 2
    # Misses count against the share: 1 of 4 visible frames within 15 px.
    assert summary["visible"]["within_15px_share"] == 0.25
    # The median is over detected frames only: median of 10, 20, 50.
    assert summary["visible"]["median_error_px"] == 20


def test_false_detections_on_not_visible_frames():
    labels = [hidden(0), hidden(1), hidden(2), hidden(3)]
    predictions = {0: predicted(5, 5), 1: NO_BALL, 2: NO_BALL, 3: NO_BALL}
    summary = summarise(match_frames(labels, predictions, frame_height=1080))
    assert summary["not_visible"]["false_detections"] == 1
    assert summary["not_visible"]["false_detection_share"] == 0.25
    assert summary["visible"]["median_error_px"] is None


def test_missing_prediction_row_is_a_miss_and_is_flagged():
    labels = [visible(0, 100, 100), hidden(1)]
    summary = summarise(match_frames(labels, {}, frame_height=1080))
    assert summary["frames_without_prediction_row"] == 2
    assert summary["visible"]["detected"] == 0
    assert summary["not_visible"]["false_detections"] == 0


def test_worst_frames_puts_misses_and_false_detections_first_then_large_errors():
    labels = [visible(0, 100, 100), visible(1, 100, 100), visible(2, 100, 100), hidden(3), hidden(4)]
    predictions = {
        0: predicted(105, 100),   # 5 px
        1: predicted(160, 100),   # 60 px
        2: NO_BALL,               # miss
        3: predicted(500, 500),   # false detection
        4: NO_BALL,               # correct "no ball": never listed
    }
    rows = match_frames(labels, predictions, frame_height=1080)
    assert [row["frame"] for row in worst_frames(rows, 10)] == [2, 3, 1, 0]
    assert [row["frame"] for row in worst_frames(rows, 2)] == [2, 3]


def test_errors_are_scaled_to_1080p():
    # A 10 px error in a 720p video is 15 px at 1080p.
    rows = match_frames([visible(0, 100, 100)], {0: predicted(110, 100)}, frame_height=720)
    assert rows[0]["error_px"] == pytest.approx(15.0)
