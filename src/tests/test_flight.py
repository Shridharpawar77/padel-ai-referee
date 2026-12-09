"""The ball's flight in 3D (padel.ball.flight, padel.ball.contact_fit) on synthetic rallies through a known camera.

Each rally has 1 px pixel noise and two dropped frames. The checks are
what the pipeline uses: the landing point, the contact time, the contact
type, and the start velocity across the image. Velocity along the camera's
line of sight is weakly determined by one camera (docs/day2_report_C3.md),
so it is not checked tightly.
"""

import numpy as np
import pytest

from flight_world import FPS, camera_matrix, make_rally
from padel.ball import contact_fit as cf
from padel.ball import flight as fl
from padel.court.camera import Camera
from padel.court.camera_frames import blend, camera_at


def test_drag_constant_from_the_ball_and_air():
    # k = rho Cd A / (2 m) with the FIP ball midpoints: about 0.0193 per metre.
    assert fl.DRAG_PER_M == pytest.approx(0.0193, abs=0.0005)


def test_rk4_step_matches_a_much_finer_step():
    state = np.array([[2.0, 3.0, 1.0, 3.0, 25.0, 6.0]])
    times = np.arange(1, 31) / FPS
    coarse = fl.integrate(state, np.zeros(1), times)[0, :, :3]
    saved = fl.MAX_STEP_S
    try:
        fl.MAX_STEP_S = saved / 32
        fine = fl.integrate(state, np.zeros(1), times)[0, :, :3]
    finally:
        fl.MAX_STEP_S = saved
    assert np.abs(coarse - fine).max() < 1e-3


def test_drag_slows_the_ball_and_gravity_pulls_it_down():
    state = np.array([[5.0, 2.0, 1.0, 0.0, 30.0, 0.0]])
    after = fl.integrate(state, np.zeros(1), np.array([0.5]))[0, 0]
    assert after[4] < 30.0 * 0.8                        # 0.5 s of drag at 30 m/s costs about a quarter
    assert -9.81 * 0.5 < after[5] < -4.0                # gravity, a little less: drag opposes the fall too


def test_backward_integration_retraces_the_forward_path():
    state = np.array([[3.0, 5.0, 1.0, 1.0, 15.0, 5.0]])
    forward = fl.integrate(state, np.zeros(1), np.array([0.4]))[0, 0]
    back = fl.integrate(forward[None], np.array([0.4]), np.array([0.0]))[0, 0]
    assert np.allclose(back, state[0], atol=1e-6)


def test_camera_blend_keeps_the_end_cameras_and_interpolates_between():
    a = Camera(2700.0, np.eye(3), np.array([0.0, 0.0, 20.0]))
    b = Camera(2800.0, np.eye(3), np.array([1.0, 0.0, 20.0]))
    assert blend(a, b, 0.0).f_px == 2700.0 and blend(a, b, 1.0).f_px == pytest.approx(2800.0)
    assert blend(a, b, 0.5).centre_m[0] == pytest.approx(-0.5)


def test_camera_at_holds_a_sample_near_a_flagged_one_and_refuses_beyond():
    cams = [Camera(2700.0 + k, np.eye(3), np.zeros(3)) for k in range(2)]
    frames = np.array([100, 120])                     # the sample at 110 was flagged
    assert camera_at(105, frames, cams).f_px == 2700.0
    assert camera_at(110, frames, cams) is None
    assert camera_at(115, frames, cams).f_px == 2701.0


def test_single_flight_across_the_image_recovers_its_sideways_velocity():
    start = np.array([1.5, 8.0, 1.2, 9.0, 2.0, 4.0])      # a ball crossing the court
    frames = np.array([f for f in range(500, 520) if f not in (505, 512)])
    times = (frames - 500) / FPS
    P = np.repeat(camera_matrix()[None], len(frames), axis=0)
    clean = fl.project(P, fl.integrate(start[None], np.zeros(1), times)[0, :, :3])
    noisy = clean + np.random.default_rng(3).normal(0, 1.0, clean.shape)
    court, _ = fl.fit_flight(fl.Segment(frames, noisy, P, FPS))
    assert court is not None and court.where == "court"
    assert court.inlier_rms_px < 2.0
    # The noise-free pixels lie on the fitted path (within the quarter-frame timing window).
    on_path = fl.single_residuals(fl.Segment(frames, clean, P, FPS), 500.0, drag=True, in_court=False)
    assert fl.residual_norms(on_path(court.state[None])[0]).max() < 2.0
    assert court.state[3] == pytest.approx(9.0, abs=1.0)


def test_a_short_or_straight_segment_is_weak():
    frames = np.arange(10, 16)
    P = np.repeat(camera_matrix()[None], len(frames), axis=0)
    pixels = np.column_stack([np.linspace(800, 860, 6), np.linspace(600, 540, 6)])
    court, anywhere = fl.fit_flight(fl.Segment(frames, pixels, P, FPS))
    fit = court or anywhere
    assert fit.weak


def joint(rally, hitter_foot=None, prior=None):
    """The joint fit at the rally's contact, with the candidate frame nearest the true contact."""
    candidate = int(round(rally.contact_frame))
    ray = fl.viewing_ray(camera_matrix(), fl.project(camera_matrix()[None], rally.point[None])[0])
    return cf.fit_contact(rally.side(True), rally.side(False), candidate, ray, hitter_foot, prior)


def test_floor_bounce_landing_point_and_time():
    rally = make_rally(np.array([3.0, 4.0, 1.2, 0.5, 13.0, 1.0]), "floor", seed=1)
    best, fits, weights = joint(rally)
    assert best.kind == "floor" and best.good
    assert np.linalg.norm(best.point_m[:2] - rally.point[:2]) < 0.15
    assert best.tau_frame == pytest.approx(rally.contact_frame, abs=0.5)
    assert best.point_sigma_m()[:2].max() < 0.2


def test_far_wall_rebound_lands_on_the_wall():
    rally = make_rally(np.array([4.0, 14.0, 1.2, 1.0, 15.0, 3.0]), "far_back", seed=2)
    best, fits, weights = joint(rally)
    assert best.kind == "far_back" and best.good
    assert np.linalg.norm(best.point_m - rally.point) < 0.15
    assert best.tau_frame == pytest.approx(rally.contact_frame, abs=0.5)


def test_racket_hit_is_a_free_point_near_the_hitter():
    rally = make_rally(np.array([4.0, 15.0, 2.0, 0.0, -12.0, 1.0]), "free", seed=3, hit_velocity=[0.0, 12.5, 6.0])
    best, fits, weights = joint(rally, hitter_foot=(rally.point[0] + 0.5, rally.point[1] + 0.3), prior="free")
    assert best.kind == "free" and best.good
    assert best.tau_frame == pytest.approx(rally.contact_frame, abs=0.5)
    assert abs(best.point_m[0] - rally.point[0]) < 0.15        # across the image: well seen
    assert abs(best.point_m[2] - rally.point[2]) < 0.3
    assert abs(best.point_m[1] - rally.point[1]) < 0.6         # depth: held by the hitter prior


def test_a_racket_hit_out_of_every_player_s_reach_is_refused():
    rally = make_rally(np.array([4.0, 15.0, 2.0, 0.0, -12.0, 1.0]), "free", seed=3, hit_velocity=[0.0, 12.5, 6.0])
    _, fits, _ = joint(rally, hitter_foot=(rally.point[0] + 2.5, rally.point[1]), prior="free")
    assert all(not f.valid for f in fits if f.kind == "free")


def test_a_wall_type_is_refused_when_the_ball_does_not_reach_the_wall():
    rally = make_rally(np.array([3.0, 4.0, 1.2, 0.5, 13.0, 1.0]), "floor", seed=4)
    _, fits, _ = joint(rally)
    near_back = [f for f in fits if f.kind == "near_back"]
    assert all(not f.valid for f in near_back)


def test_half_a_field_of_timing_jitter_costs_little():
    start = np.array([2.0, 6.0, 1.0, 6.0, 8.0, 4.0])
    frames = np.arange(0, 16)
    P = np.repeat(camera_matrix()[None], len(frames), axis=0)
    residual = fl.single_residuals(fl.Segment(frames, np.zeros((16, 2)), P, FPS), 0.0, drag=True, in_court=False)
    shifted_times = (frames + 0.25 * (-1) ** frames) / FPS          # each frame a quarter frame early or late
    jittered = fl.project(P, fl.integrate(start[None], np.zeros(1), shifted_times)[0, :, :3])
    residual = fl.single_residuals(fl.Segment(frames, jittered, P, FPS), 0.0, drag=True, in_court=False)
    assert fl.residual_norms(residual(start[None])[0]).max() < 0.5


def test_a_candidate_two_frames_late_still_gets_the_right_contact_time():
    rally = make_rally(np.array([3.0, 4.0, 1.2, 0.5, 13.0, 1.0]), "floor", seed=6, drop=0)
    late = int(round(rally.contact_frame)) + 2
    keep = rally.frames != late
    frames, pixels, P = rally.frames[keep], rally.pixels[keep], rally.P[keep]
    before = fl.Segment(frames[frames < late], pixels[frames < late], P[frames < late], FPS)
    after = fl.Segment(frames[frames > late], pixels[frames > late], P[frames > late], FPS)
    ray = fl.viewing_ray(camera_matrix(), fl.project(camera_matrix()[None], rally.point[None])[0])
    best, _, _ = cf.fit_contact(before, after, late, ray, None, None)
    assert best.kind == "floor"
    assert best.tau_frame == pytest.approx(rally.contact_frame, abs=0.5)
