"""Tests for padel.viz.ball_track (session H3): runs, jumps, static runs, smoothing, trail cuts and the ring."""

import numpy as np

import padel.viz.ball_track as bt


def line_points(frames, start=(100.0, 500.0), step=(10.0, -5.0)):
    """Overlay ball points [frame, x, y, "detected"] moving in a straight line."""
    return [[f, start[0] + step[0] * f, start[1] + step[1] * f, "detected"] for f in frames]


def overlay_with(points):
    """A minimal overlay: ball points and no players."""
    return {"ball": points, "players": []}


def contact(frame):
    """A minimal logged racket contact at a clip frame."""
    return {"event": "contact", "frame": frame, "surface": "racket"}


def test_a_jump_that_comes_back_is_dropped():
    points = line_points(range(10))
    points[5] = [5, 900.0, 100.0, "detected"]           # one frame far away, then back on the line
    runs, dropped = bt.build_runs(bt.detections(points))
    assert len(runs) == 1 and dropped == 1
    assert 5 not in runs[0][:, 0]


def test_a_detection_off_the_prediction_that_stays_away_starts_a_new_run():
    points = line_points(range(6)) + [[f, 900.0 + f, 100.0, "detected"] for f in range(6, 12)]
    runs, _ = bt.build_runs(bt.detections(points))
    assert [len(r) for r in runs] == [6, 6]


def test_a_gap_longer_than_three_frames_ends_the_run():
    points = line_points(range(5)) + line_points(range(10, 15))
    runs, _ = bt.build_runs(bt.detections(points))
    assert len(runs) == 2


def test_short_and_static_runs_are_hidden():
    short = overlay_with(line_points(range(3)))
    assert bt.track_ball(short, [])["ring"] == []
    still = overlay_with([[f, 400.0 + (f % 2), 300.0, "detected"] for f in range(30)])
    block = bt.track_ball(still, [])
    assert block["ring"] == [] and block["counts"]["hidden_by_gate"] == {"does not move": 1}


def test_the_ring_is_full_on_detections_and_dimmed_in_a_gap_and_stops_at_the_end(monkeypatch):
    monkeypatch.setattr(bt, "RING_IN_GAPS", True)           # session H3's drawing
    points = [p for p in line_points(range(12)) if p[0] not in (5, 6)]
    ring = {f: alpha for f, _, _, alpha in bt.track_ball(overlay_with(points), [])["ring"]}
    assert sorted(ring) == list(range(12))               # nothing past the run's last frame (RING_DIM_FRAMES = 0)
    assert ring[4] == 1.0 and ring[5] == bt.RING_DIM_ALPHA and ring[6] == bt.RING_DIM_ALPHA


def test_without_gap_rings_the_ring_skips_the_gap_but_the_trail_spans_it():
    points = [p for p in line_points(range(12)) if p[0] not in (5, 6)]
    block = bt.track_ball(overlay_with(points), [])
    assert sorted(f for f, _, _, _ in block["ring"]) == [0, 1, 2, 3, 4, 7, 8, 9, 10, 11]
    trail_frames = {f for piece in block["pieces"] for f, _, _ in piece.get("curve", [])}
    assert {5, 6} <= trail_frames


def test_smoothing_keeps_a_quadratic_exactly():
    frames = np.arange(10.0)
    part = np.column_stack([frames, 3 * frames ** 2 + 2, 5 * frames])
    path = bt.smooth_path(part)
    assert np.allclose(path[:, 1:], part[:, 1:])


def test_the_trail_restarts_at_a_logged_contact():
    block = bt.track_ball(overlay_with(line_points(range(20))), [contact(8)])
    curves = [p["curve"] for p in block["pieces"] if p["shown"]]
    assert [(c[0][0], c[-1][0]) for c in curves] == [(0, 8), (8, 19)]


def test_the_trail_restarts_at_a_sharp_turn():
    run = np.array([[f, 100.0 + 10 * f, 100.0 + 10 * min(f, 9) - 10 * max(f - 9, 0)] for f in range(20)])
    assert bt.cut_indices(run, []) == [9]


def test_strict_mode_is_sessions_g_and_h_drawing(monkeypatch):
    overlay = overlay_with(line_points(range(20)))
    monkeypatch.setattr(bt, "BALL_MODE", "strict")
    assert bt.display_ball(overlay, []) == bt.clean_ball(overlay, [])
