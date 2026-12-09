"""Tests for padel.v2 (session I's version 2 preview): the penalties, the chain's bookkeeping and, on a simulated
rally seen through a broadcast-like camera with 2 px noise and a lost stretch, the heights within 0.3 m."""

import numpy as np

from padel.v2 import rally_fit as rf
from padel.v2.simulate import DEMO_RALLY, look_at_camera, observe, rally_path

FPS = 30000 / 1001
# The Rotterdam camera, roughly: 17.5 m behind the near baseline, 8.2 m up, f about 2,730 px (README).
CAMERA = look_at_camera((5.0, -17.5, 8.2), (5.0, 10.0, 0.0), 2730.0)


def test_a_floor_knot_wants_the_ball_one_radius_up_and_a_wall_knot_on_its_plane():
    assert rf.knot_miss_m("floor", np.array([3.0, 4.0, rf.BALL_RADIUS_M])) == 0.0
    assert abs(rf.knot_miss_m("floor", np.array([3.0, 4.0, 0.533])) - 0.5) < 1e-9
    assert abs(rf.knot_miss_m("far_back", np.array([3.0, 19.0, 1.0])) - (19.0 - (20.0 - rf.BALL_RADIUS_M))) < 1e-9
    assert rf.knot_miss_m("free", np.array([3.0, 4.0, 2.0])) == 0.0


def test_the_net_penalty_counts_only_a_crossing_below_the_tape():
    low = np.array([[5.0, 9.0, 0.5], [5.0, 11.0, 0.5]])
    high = np.array([[5.0, 9.0, 2.0], [5.0, 11.0, 2.0]])
    assert abs(rf.net_miss_m(low, "free") - (0.88 + rf.BALL_RADIUS_M - 0.5)) < 1e-9
    assert rf.net_miss_m(high, "free") == 0.0
    assert rf.net_miss_m(low, "net") == 0.0


def test_the_enclosure_penalty_is_zero_inside_and_the_distance_outside():
    inside = np.array([[5.0, 10.0, 1.0]])
    behind = np.array([[5.0, -0.467, 1.0]])
    assert rf.outside_m(inside)[0] == 0.0
    assert abs(rf.outside_m(behind)[0] - 0.5) < 1e-9


def test_each_flight_takes_its_detections_and_continues_inside_its_chain():
    frames = np.arange(0, 40)
    obs = rf.Observations(frames, np.zeros((40, 2)), np.zeros((40, 3, 4)), FPS)
    chains = [[rf.Knot(0, "free"), rf.Knot(10, "floor"), rf.Knot(20, "free")], [rf.Knot(25, "free"), rf.Knot(39, "free")]]
    flights = rf.make_flights(chains, obs)
    assert [(f.start.frame, f.end.frame, f.continues) for f in flights] == [(0, 10, True), (10, 20, False),
                                                                          (25, 39, False)]
    assert list(frames[flights[0].seen]) == list(range(0, 10))
    assert list(frames[flights[1].seen]) == list(range(10, 21))      # a chain's last flight keeps its end frame


def test_the_grid_puts_each_detection_between_its_two_quarter_frame_brackets():
    flight = rf.Flight(rf.Knot(0, "free"), rf.Knot(10, "free"), np.array([0, 1]), continues=False)
    obs = rf.Observations(np.array([0, 5]), np.zeros((2, 2)), np.zeros((2, 3, 4)), FPS)   # detections at 0 and 5
    state = np.array([5.0, 2.0, 1.0, 0.0, 12.0, 0.0])                   # 12 m/s along the court
    brackets, frames_m = rf.flight_path(flight, state, obs)
    assert brackets.shape == (4, 3) and frames_m.shape == (11, 3)
    assert np.allclose(frames_m[0], state[:3])
    assert brackets[2, 1] < frames_m[5, 1] < brackets[3, 1]             # frame 5 lies between 4.75 and 5.25


def test_a_missed_bounce_gets_a_knot_where_one_flight_cannot_explain_the_pixels():
    rally = DEMO_RALLY[:3]                                               # serve, bounce at frame 30, return
    knots, frames, truth = rally_path(rally, FPS)
    obs = observe(frames, truth, CAMERA, FPS, noise_px=2.0, lost=(-2, -1))
    without_bounce = [knots[0], knots[2]]
    flights, info, inserted = rf.solve_chain(without_bounce, obs, max_evals=150)    # a small budget: fast test
    assert len(inserted) >= 1 and min(abs(f - 30) for f in inserted) <= 3
    assert info["inlier_share"] >= rf.MIN_INLIER_SHARE


def test_with_no_anchor_the_problem_is_session_is_exactly():
    # Session L's soft anchor is off with None or {}: the same residuals and sparsity, so the same fit.
    rally = DEMO_RALLY[:3]
    knots, frames, truth = rally_path(rally, FPS)
    obs = observe(frames, truth, CAMERA, FPS, noise_px=2.0, lost=(-2, -1))
    flights = rf.make_flights([knots], obs)
    x = rf.initial_states(flights, obs).ravel()
    for off in (None, {}):
        assert np.array_equal(rf.residual_function(flights, obs, off)(x), rf.residual_function(flights, obs)(x))
        assert (rf.jacobian_sparsity(flights, obs, off) != rf.jacobian_sparsity(flights, obs)).nnz == 0
    a, _ = rf.solve([knots], obs, max_evals=60)
    b, _ = rf.solve([knots], obs, max_evals=60, anchors={})
    assert all(np.array_equal(f.state, g.state) for f, g in zip(a, b))


def test_an_anchor_places_a_knot_the_camera_did_not_see():
    # The serve's start is not seen (the first 6 frames lost): an anchor at the true hitting point holds it.
    rally = DEMO_RALLY[:3]
    knots, frames, truth = rally_path(rally, FPS)
    obs = observe(frames, truth, CAMERA, FPS, noise_px=2.0, lost=(0, 5))
    anchors = {0: (np.array(rally[0][2]), 0.5)}
    flights, _ = rf.solve([knots], obs, max_evals=200, anchors=anchors)
    assert np.linalg.norm(flights[0].positions[0] - np.array(rally[0][2])) < 0.5


def test_a_simulated_rally_is_recovered_to_within_0_3_m_in_height():
    rally = DEMO_RALLY[:5]                                               # serve, bounce, return lob, bounce, hit
    knots, frames, truth = rally_path(rally, FPS)
    obs = observe(frames, truth, CAMERA, FPS, noise_px=2.0, lost=(60, 75))
    flights, info = rf.solve([knots], obs)
    solved = np.vstack([flights[0].positions[:1]] + [f.positions[1:] for f in flights])
    assert np.abs(solved[:, 2] - truth[:, 2]).max() < 0.3
    assert info["rms_px"] < 3.0 and info["worst_violation_m"] < 0.02
