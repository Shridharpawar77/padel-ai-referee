"""Tests for session L's rebuilt rally on the page (padel.viz.rebuild_display)."""

import numpy as np

from padel.viz import rebuild_display as rd
from padel.viz.side_view import BALL_RADIUS_M

FPS = 30000 / 1001


def test_a_chain_wins_over_a_bridge_on_the_frames_both_cover():
    fit = {"chains": [{"flights": [{"first": 10, "points_m": [[1, 1, 1], [2, 2, 2]]}]}],
           "bridges": [{"flights": [{"first": 8, "points_m": [[0, 0, 0], [0, 0, 0], [9, 9, 9]]}]}]}
    points = rd.points_by_frame(fit)
    assert points == {8: [0, 0, 0], 9: [0, 0, 0], 10: [1, 1, 1], 11: [2, 2, 2]}


def test_a_frame_is_solid_only_on_supported_detections_and_short_gaps_between_them():
    px = {f: np.array([100.0 + f, 200.0]) for f in range(20)}
    detections = {5: np.array([105.0, 205.0]), 8: np.array([108.0, 200.0]), 15: np.array([115.0, 260.0]),
                  16: np.array([116.0, 200.0])}                       # 15 is 60 px off; 8 to 16 is too long a gap
    assert rd.solid_frames(px, detections) == {5, 6, 7, 8, 16}


def test_the_serves_own_bounce_drops_straight_down_and_rises_to_the_hit():
    path = rd.serve_bounce_path(100, 112, (3.0, 1.5), 0.6, FPS)
    assert all(p[:2] == [3.0, 1.5] for p in path.values())
    assert abs(path[100][2] - BALL_RADIUS_M) < 0.01 and abs(path[112][2] - 0.6) < 0.01
    assert abs(path[min(path)][2] - rd.DROP_HEIGHT_M) < 0.1


def test_a_shot_has_its_speed_off_the_racket_and_its_peak():
    points = {f: [0.0, f * 20.0 / FPS, 1.0 + 0.1 * f - 0.002 * f * f] for f in range(0, 60)}   # 20 m/s along y
    shots = rd.shot_numbers([0, 40], points, 59, FPS)
    assert abs(shots[0]["speed_kmh"] - 72) <= 3 and shots[0]["apex_frame"] == 25    # 20 m/s along, a little up
    assert shots[1]["frame"] == 40


def test_hold_out_misses_count_only_frames_the_path_covers():
    px = {1: np.array([0.0, 0.0]), 2: np.array([10.0, 0.0])}
    detections = {1: np.array([3.0, 4.0]), 2: np.array([10.0, 0.0]), 3: np.array([0.0, 0.0])}
    assert rd.misses_px(px, detections, [1, 2, 3]) == [5.0, 0.0]
    assert rd.summary_px([5.0, 0.0])["median"] == 2.5
