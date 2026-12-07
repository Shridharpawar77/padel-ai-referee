"""The web app's court fallback (padel.court.fallback, scripts/fit_court.py --court-fallback; session N): it runs only
where the frozen fit found no court, recovers a court the frozen fit cannot see, and refuses what it cannot fit
within the frozen bound with every painted line on paint."""

import json

import cv2
import numpy as np
import pytest

from conftest import load_script
from padel.court import fallback, fit
from padel.court.model import model_lines, sample_segment

SHAPE = (1080, 1920)
# A main-camera-like view (tests/test_court_fit.py's): near-left, near-right, far-right, far-left court corners.
TRUE_CORNERS_PX = np.array([[244, 912], [1685, 912], [1320, 303], [600, 303]], dtype=np.float32)
TRUE_H = cv2.getPerspectiveTransform(TRUE_CORNERS_PX, fit.COURT_CORNERS_M)
DEEP_BLUE_HUE = 118                 # OpenCV hue: outside the frozen range (95 to 112), as a WPT court's 114
# Only the near half lit, as at Rotterdam; V 205 leaves the white paint (255) above fit.LINE_MIN_TOPHAT.
NEAR_HALF_HSV, FAR_HALF_HSV = (DEEP_BLUE_HUE, 220, 205), (DEEP_BLUE_HUE, 220, 130)


def hsv_colour(hsv: tuple[int, int, int]) -> tuple[int, int, int]:
    """One OpenCV HSV colour as a BGR tuple."""
    return tuple(int(v) for v in cv2.cvtColor(np.uint8([[hsv]]), cv2.COLOR_HSV2BGR)[0, 0])


def synthetic_court(painted: tuple[str, ...] = ("near_service_line", "far_service_line", "centre_line")) -> np.ndarray:
    """A dark grey frame with the court's floor through TRUE_H (near half bright deep blue, far half darker) and the
    named painted lines drawn white, 5 px wide."""
    frame = np.full((*SHAPE, 3), 50, np.uint8)
    for corners_m, hsv in [(fit.NEAR_HALF_CORNERS_M, NEAR_HALF_HSV),
                           (np.float32([[0, 10], [10, 10], [10, 20], [0, 20]]), FAR_HALF_HSV)]:
        corners = fit.court_to_image(TRUE_H, corners_m).round().astype(np.int32)
        cv2.fillConvexPoly(frame, corners, hsv_colour(hsv))
    lines = model_lines(painted_only=True)
    for name in painted:
        points = fit.court_to_image(TRUE_H, sample_segment(*lines[name], 0.05)).round().astype(np.int32)
        cv2.polylines(frame, [points.reshape(-1, 1, 2)], False, (255, 255, 255), 5)
    return frame


def corner_error_px(H_a: np.ndarray, H_b: np.ndarray) -> float:
    """Largest distance (px) between the projected court corners of two homographies."""
    a, b = fit.court_to_image(H_a, fit.COURT_CORNERS_M), fit.court_to_image(H_b, fit.COURT_CORNERS_M)
    return float(np.linalg.norm(a - b, axis=1).max())


def test_a_deep_blue_court_the_frozen_fit_refuses_is_recovered_within_the_bound():
    frame = synthetic_court()
    assert fit.fit_frame(frame, [])[0] is None          # the frozen floor mask sees no floor at hue 118
    assert fallback.floor_colour(frame) == (DEEP_BLUE_HUE, NEAR_HALF_HSV[2])
    H, error, won = fallback.fit_frame(frame, [])
    assert H is not None and error < fit.OK_LINE_ERROR_PX and won == 0        # a floor guess (no starts given)
    assert corner_error_px(H, TRUE_H) < 3.0


def test_each_painted_line_must_be_on_paint():
    assert fallback.lines_on_paint(synthetic_court(), TRUE_H)
    # Madrid's wrong fit: two of the three lines on paint passes the pooled median, not the per-line check.
    frame = synthetic_court(painted=("far_service_line", "centre_line"))
    distance = fit.distance_to(cv2.bitwise_and(fit.line_mask(frame), fit.court_band(TRUE_H, frame.shape)))
    assert fit.line_error_px(TRUE_H, distance) < fit.OK_LINE_ERROR_PX
    assert not fallback.lines_on_paint(frame, TRUE_H)


def test_a_court_it_cannot_fit_within_the_bound_is_refused():
    no_lines = synthetic_court(painted=())
    assert fallback.fit_frame(no_lines, [])[0] is None
    assert fallback.fit_frame(no_lines, [TRUE_H])[0] is None        # not even from the right start
    grey = np.full((*SHAPE, 3), 120, np.uint8)
    assert fallback.floor_colour(grey) is None and fallback.fit_frame(grey, [])[0] is None


def test_a_carried_fit_that_still_passes_is_kept():
    shifted = cv2.getPerspectiveTransform(TRUE_CORNERS_PX + np.float32([[4, -3], [-3, 2], [3, 3], [-2, -3]]),
                                          fit.COURT_CORNERS_M)
    H, error, won = fallback.fit_frame(synthetic_court(), [shifted])
    assert won == 0 and error < fit.OK_LINE_ERROR_PX and corner_error_px(H, TRUE_H) < 3.0


def samples(ok: list[bool]) -> list[dict]:
    """Court samples 10 frames apart, ok as given."""
    return [{"frame": 10 * i, "H": TRUE_H.tolist(), "line_err_px": 0.1, "ok": good, "start": "previous"}
            for i, good in enumerate(ok)]


def test_the_fallback_never_runs_when_the_frozen_fit_found_the_court(monkeypatch):
    fit_court = load_script("fit_court")
    monkeypatch.setattr(fit_court, "fallback_samples", lambda *args: pytest.fail("the fallback ran"))
    doc = {"method": "auto", "samples": samples([True] * 9 + [False])}           # 90%: the court is found
    assert fit_court.apply_fallback(None, {"shot_id": 0}, doc, []) is doc


def test_the_fallback_is_kept_only_when_more_samples_pass(monkeypatch):
    fit_court = load_script("fit_court")
    doc = {"method": "auto", "samples": samples([True] * 8 + [False] * 2)}
    monkeypatch.setattr(fit_court, "fallback_samples", lambda *args: samples([True] * 10))
    better = fit_court.apply_fallback(None, {"shot_id": 0}, doc, [])
    assert better["fallback"]["used"] and all(s["ok"] for s in better["samples"])
    monkeypatch.setattr(fit_court, "fallback_samples", lambda *args: samples([True] * 3 + [False] * 7))
    worse = fit_court.apply_fallback(None, {"shot_id": 0}, doc, [])
    assert not worse["fallback"]["used"] and worse["samples"] == doc["samples"]


def test_the_fallback_is_on_in_the_apps_runs_and_off_in_run_videos_default(tmp_path):
    frozen = dict(load_script("run_video").stages(tmp_path / "v.mp4", tmp_path / "run", "p_", 4))
    app = dict(load_script("run_clip").clip_stages(tmp_path / "v.mp4", tmp_path / "run", "p_", 4))
    assert "--court-fallback" not in frozen["fit_court"] and "--court-fallback" in app["fit_court"]
    assert {k: v for k, v in app.items() if k != "fit_court"} == {**{k: v for k, v in frozen.items()
                                                                     if k != "fit_court"},
                                                                  "page_data": [], "overlay_video": []}


def write_court(run, rows: list[tuple[int, float]], made_a_court: bool) -> None:
    """A run's derived/court/: summary.csv with (shot id, ok share) rows and one shot file per row."""
    court = run / "derived" / "court"
    court.mkdir(parents=True)
    (court / "summary.csv").write_text("shot_id,method,median_line_err_px,ok_share,visual_verdict,note\n" +
                                       "".join(f"{i},none,,{share},,\n" for i, share in rows))
    for shot_id, _ in rows:
        sample = {"frame": 0, "H": TRUE_H.tolist() if made_a_court else None, "line_err_px": None, "ok": False}
        (court / f"shot_{shot_id:03d}.json").write_text(json.dumps({"samples": [sample]}))


@pytest.mark.parametrize("rows, made_a_court, words", [
    ([], False, "couldn't find a live-play shot from the broadcast camera"),
    ([(1, 0.0)], False, "couldn't find a padel court in its live-play shots"),
    ([(1, 0.5), (3, 0.0)], True, "match held on 90% of the frames in 0 of 2 live-play shots, and 50%"),
])
def test_each_refusal_says_what_failed(tmp_path, rows, made_a_court, words):
    run_clip = load_script("run_clip")
    if rows:
        write_court(tmp_path, rows, made_a_court)
    message = run_clip.no_court_message(tmp_path)
    assert message.startswith("This app needs the broadcast camera behind one end of the court. ") and words in message
