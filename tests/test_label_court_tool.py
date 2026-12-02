"""Tests for the court-landmark tool: homography fit, reprojection errors, and session state."""

from pathlib import Path

import cv2
import numpy as np
import pytest
import yaml

from conftest import load_script
from padel.io.labels import load_court_points
from padel.labelling.court import CourtLabelSession, fit_homography
from padel.labelling.view import FrameView

COURT = yaml.safe_load((Path(__file__).resolve().parents[1] / "configs" / "court.yaml").read_text())
LANDMARKS = COURT["landmarks"]

# A broadcast-like view: the court's corners where the main camera puts them (1080p).
CORNERS_M = np.float32([[0, 0], [10, 0], [0, 20], [10, 20]])
CORNERS_PX = np.float32([[223, 926], [1697, 926], [591, 300], [1346, 300]])
COURT_TO_IMAGE = cv2.getPerspectiveTransform(CORNERS_M, CORNERS_PX)


def clicks_for(names):
    """Exact image positions of landmarks under the synthetic camera."""
    court = np.array([[LANDMARKS[name] for name in names]], dtype=float)
    return {name: list(map(float, p)) for name, p in zip(names, cv2.perspectiveTransform(court, COURT_TO_IMAGE)[0])}


def test_fit_recovers_h_from_exact_clicks():
    points = clicks_for(list(LANDMARKS))
    fit = fit_homography(points, LANDMARKS)
    assert max(fit["errors_px"].values()) < 1e-3
    # H maps image px to court m: the near T-junction comes back at (5, 3.05).
    near_t = cv2.perspectiveTransform(np.array([[points["near_t"]]]), fit["H"])[0, 0]
    assert near_t == pytest.approx([5.0, 3.05], abs=1e-6)


def test_fit_needs_four_points_and_flags_an_outlier():
    names = list(LANDMARKS)
    assert fit_homography(clicks_for(names[:3]), LANDMARKS) is None
    points = clicks_for(names[:10])            # corners, service-line ends and both T-junctions
    points["near_t"] = [points["near_t"][0] + 40, points["near_t"][1]]      # a 40 px mis-click
    fit = fit_homography(points, LANDMARKS)
    assert fit["inliers"]["near_t"] is False
    assert fit["errors_px"]["near_t"] == pytest.approx(40, abs=1)
    assert all(fit["inliers"][name] for name in names[:10] if name != "near_t")


def new_session(tmp_path, frames=(600, 700)):
    path = tmp_path / "dev" / "court_points.json"
    return CourtLabelSession(list(frames), LANDMARKS, {"meta": {"video": "v"}, "frames": []}, path), path


def test_click_skip_and_undo(tmp_path):
    session, path = new_session(tmp_path)
    names = list(LANDMARKS)
    session.click(100.0, 900.0)
    session.handle("skip")
    session.click(300.0, 900.0)
    saved = load_court_points(path, set(names))["frames"][0]
    assert saved["frame"] == 600 and set(saved["points"]) == {names[0], names[2]}
    session.handle("undo")
    assert set(load_court_points(path)["frames"][0]["points"]) == {names[0]}
    assert session.landmark() == names[2]


def test_next_frame_and_resume(tmp_path):
    session, path = new_session(tmp_path)
    session.click(1.0, 1.0)
    session.click(2.0, 2.0)
    session.handle("next_frame")
    assert session.landmark_index == 0 and session.points() == {}
    resumed = CourtLabelSession([600, 700], LANDMARKS, load_court_points(path), path)
    assert resumed.landmark_index == 2


def test_frames_from_names_and_split(tmp_path):
    tool = load_script("label_court")
    for name in ("f004523.jpg", "frame_9100.png", "shot12_f600_720.jpg", "notes.txt"):
        (tmp_path / name).write_text("")
    assert tool.frames_from_names(tmp_path) == [4523, 9100, 600]
    assert tool.frames_in_split([600, 4523, 9100], "dev") == [600, 9100]


def test_render_court_canvas(tmp_path):
    tool = load_script("label_court")
    session, _ = new_session(tmp_path)
    for name, (x, y) in clicks_for(list(LANDMARKS)[:6]).items():
        session.click(x, y)
    canvas = tool.render(session, FrameView(1920, 1080, 1120), np.full((1080, 1920, 3), 60, np.uint8), COURT)
    cv2.imwrite(str(tmp_path / "court.png"), canvas)
    assert canvas.shape[1] == 1120 + 320
    assert "median error" in tool.draw_fit(np.zeros((630, 1120, 3), np.uint8), FrameView(1920, 1080, 1120),
                                           session, COURT["lines"])[0]
