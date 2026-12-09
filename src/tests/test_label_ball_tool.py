"""Tests for the ball-labelling tool's state (padel.labelling.ball) and its drawing."""

import json

import cv2
import numpy as np

from conftest import load_script
from padel.io.labels import load_ball_labels
from padel.labelling.ball import BALL_KEYS, BallLabelSession, new_label_file
from padel.labelling.view import FrameView


def stretch(stretch_id, start, backup=False):
    return {"stretch_id": stretch_id, "shot_id": 10 + stretch_id, "start_frame": start, "end_frame": start + 9,
            "label_frames": [start, start + 3, start + 6], "backup": backup}


# Three main stretches and two backups, all in the first dev block (frames < 3597).
STRETCHES = {"meta": {}, "rule": "test", "stretches": [
    stretch(0, 100), stretch(1, 200), stretch(2, 300), stretch(3, 400, backup=True), stretch(4, 500, backup=True)]}


def new_session(tmp_path):
    stretches_path = tmp_path / "bakeoff_stretches.json"
    stretches_path.write_text(json.dumps(STRETCHES))
    labels_path = tmp_path / "dev" / "ball_bakeoff.json"
    labels = new_label_file(STRETCHES, stretches_path, "video.mp4")
    return BallLabelSession(STRETCHES, labels, labels_path), labels_path


def test_new_file_uses_main_stretches_only(tmp_path):
    session, _ = new_session(tmp_path)
    assert [s["stretch_id"] for s in session.labels["stretches"]] == [0, 1, 2]
    assert [frame for _, frame in session.plan()][:4] == [100, 103, 106, 200]


def test_click_saves_rounds_and_advances(tmp_path):
    session, labels_path = new_session(tmp_path)
    session.click(812.4567, 403.04)
    saved = load_ball_labels(labels_path)["frames"]
    assert saved == [{"frame": 100, "stretch_id": 0, "status": "visible", "x": 812.5, "y": 403.0}]
    assert session.label_frame() == 103


def test_keys_label_not_visible_and_unsure(tmp_path):
    session, labels_path = new_session(tmp_path)
    session.handle(BALL_KEYS["n"])
    session.handle(BALL_KEYS["u"])
    statuses = [label["status"] for label in load_ball_labels(labels_path)["frames"]]
    assert statuses == ["not_visible", "unsure"]


def test_resume_starts_at_first_unlabelled_frame(tmp_path):
    session, labels_path = new_session(tmp_path)
    session.handle("not_visible")
    session.handle("not_visible")
    resumed = BallLabelSession(STRETCHES, load_ball_labels(labels_path), labels_path)
    assert resumed.label_frame() == 106


def test_context_frames_do_not_label(tmp_path):
    session, labels_path = new_session(tmp_path)
    session.handle(BALL_KEYS["."])
    assert session.shown_frame() == 101
    session.click(5, 5)
    assert not labels_path.exists()                  # nothing saved
    session.handle(BALL_KEYS[","])
    session.click(5, 5)
    assert load_ball_labels(labels_path)["frames"][0]["frame"] == 100


def test_previous_and_next_stop_at_the_ends(tmp_path):
    session, _ = new_session(tmp_path)
    session.handle(BALL_KEYS["a"])
    assert session.index == 0
    for _ in range(50):
        session.handle(BALL_KEYS["d"])
    assert session.index == len(session.plan()) - 1


def test_undo_restores_labels_and_position(tmp_path):
    session, labels_path = new_session(tmp_path)
    session.click(10, 10)
    session.handle(BALL_KEYS["backspace"])
    assert session.index == 0
    assert load_ball_labels(labels_path)["frames"] == []


def test_reject_brings_in_a_backup_and_drops_its_labels(tmp_path):
    session, labels_path = new_session(tmp_path)
    for _ in range(4):                    # all of stretch 0, then frame 200 of stretch 1
        session.handle("not_visible")
    session.handle(BALL_KEYS["r"])        # reject stretch 1
    saved = load_ball_labels(labels_path)
    assert [s["stretch_id"] for s in saved["stretches"]] == [0, 2, 3]
    assert saved["rejected_stretches"] == [{"stretch_id": 1, "reason": "not live play"}]
    assert {label["stretch_id"] for label in saved["frames"]} == {0}
    assert session.label_frame() == 300   # first unlabelled frame of what is left
    session.handle("undo")
    assert [s["stretch_id"] for s in load_ball_labels(labels_path)["stretches"]] == [0, 1, 2]


def test_reject_without_backups_says_so(tmp_path):
    session, _ = new_session(tmp_path)
    for _ in range(3):
        session.handle("reject")
    # 0 out, backup 3 in; 1 out, backup 4 in; 2 out, nothing left.
    assert "no backup left" in session.message
    assert [s["stretch_id"] for s in session.labels["stretches"]] == [3, 4]


def test_quit_returns_false(tmp_path):
    session, _ = new_session(tmp_path)
    assert session.handle(BALL_KEYS["q"]) is False


def test_render_draws_a_canvas(tmp_path):
    session, _ = new_session(tmp_path)
    session.click(960, 540)
    session.handle("previous")
    view = FrameView(1920, 1080, 1120)
    frame = np.full((1080, 1920, 3), 90, np.uint8)
    canvas = load_script("label_ball").render(session, view, frame)
    cv2.imwrite(str(tmp_path / "canvas.png"), canvas)
    green = (canvas[:, :, 1] > 200) & (canvas[:, :, 0] < 50)
    assert green.any()
