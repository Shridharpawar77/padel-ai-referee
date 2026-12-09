"""Reflections of the ball in the glass (padel.ball.reflections), on synthetic rallies with mirrored distractors."""

import numpy as np

from flight_world import FPS, camera_matrix
from padel.ball import flight as fl
from padel.ball import reflections as rf
from padel.ball import track as tr


def flight_near(start: np.ndarray, count: int = 16) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(frames, 3D path, cameras) of a ball flying from `start` for `count` frames."""
    frames = np.arange(200, 200 + count)
    path = fl.integrate(start[None], np.zeros(1), (frames - 200) / FPS)[0, :, :3]
    return frames, path, np.repeat(camera_matrix()[None], count, axis=0)


def with_mirror(frames, path, P, wall: str, every: int = 2) -> dict:
    """Candidates: the ball (rank 1) in every frame, its mirror image in `wall` (rank 2) every `every` frames."""
    ball = fl.project(P, path)
    mirror = fl.project(P, rf.mirror(path, wall))
    candidates = {}
    for i, frame in enumerate(frames):
        candidates[int(frame)] = [(float(ball[i, 0]), float(ball[i, 1]), 0.9)]
        if i % every == 0:
            candidates[int(frame)].append((float(mirror[i, 0]), float(mirror[i, 1]), 0.5))
    return candidates


def test_mirror_through_a_side_wall_and_a_back_wall():
    point = np.array([[1.0, 18.0, 1.5]])
    assert np.allclose(rf.mirror(point, "left"), [[-1.0, 18.0, 1.5]])
    assert np.allclose(rf.mirror(point, "far_back"), [[1.0, 22.0, 1.5]])


def test_a_ball_beside_the_left_glass_has_its_mirror_image_found():
    # From the camera 17.5 m behind the near wall, a ball 1.2 m from the left
    # wall at y = 4.5 m is mirrored in the near end's left glass (y about 0.3 m).
    frames, path, P = flight_near(np.array([1.2, 4.5, 1.5, -0.3, 2.0, 1.0]))
    candidates = with_mirror(frames, path, P, "left")
    found = rf.reflections_of(frames, path, P, candidates)
    assert found and all(r["wall"] == "left" and r["rank"] == 2 for r in found)
    assert {r["frame"] for r in found} == {int(f) for f in frames[::2]}


def test_the_ball_itself_and_a_distractor_off_the_mirror_are_kept():
    frames, path, P = flight_near(np.array([1.2, 4.5, 1.5, -0.3, 2.0, 1.0]))
    candidates = with_mirror(frames, path, P, "left")
    for frame in candidates:                         # a head or a logo 40 px below the ball
        x, y, _ = candidates[frame][0]
        candidates[frame].append((x, y + 40.0, 0.3))
    found = rf.reflections_of(frames, path, P, candidates)
    assert all(r["rank"] == 2 for r in found)


def test_no_reflection_in_the_near_back_glass_the_camera_stands_behind():
    frames, path, P = flight_near(np.array([5.0, 1.0, 1.5, 0.5, 3.0, 2.0]))
    candidates = with_mirror(frames, path, P, "near_back", every=1)
    assert rf.reflections_of(frames, path, P, candidates) == []


def test_a_ball_far_from_the_glass_leaves_no_reflection():
    frames, path, P = flight_near(np.array([5.0, 6.0, 1.5, 0.5, 3.0, 2.0]))
    candidates = with_mirror(frames, path, P, "far_back", every=1)
    assert rf.reflections_of(frames, path, P, candidates) == []


def test_removing_reflections_lets_the_viterbi_keep_the_ball():
    frames, path, P = flight_near(np.array([1.2, 4.5, 1.5, -0.3, 2.0, 1.0]))
    candidates = with_mirror(frames, path, P, "left", every=1)
    for frame in list(candidates)[4:10]:             # the mirror image outscores a blurred ball for 6 frames
        ball, mirror = candidates[frame]
        candidates[frame] = [(mirror[0], mirror[1], 0.95), (ball[0], ball[1], 0.2)]
    rejected = rf.reflections_of(frames, path, P, candidates)
    cleaned = {f: [c for c in peaks if not any(r["frame"] == f and r["x"] == c[0] and r["y"] == c[1] for r in rejected)]
               for f, peaks in candidates.items()}
    rows = tr.build_track(int(frames[0]), int(frames[-1]) + 1, cleaned, limit_px=300.0)
    ball = fl.project(P, path)
    on_ball = [np.hypot(r["x"] - ball[i, 0], r["y"] - ball[i, 1]) < 1.0 for i, r in enumerate(rows) if r["visible"]]
    assert all(on_ball) and len(on_ball) == len(frames)


def test_the_mirror_pair_lines_up_with_the_normal_vanishing_point():
    frames, path, P = flight_near(np.array([1.2, 4.5, 1.5, -0.3, 2.0, 1.0]))
    ball = fl.project(P, path)[0]
    mirror = fl.project(P, rf.mirror(path, "left"))[0]
    assert rf.line_angle_deg(P[0], "left", ball, mirror) < 0.01
