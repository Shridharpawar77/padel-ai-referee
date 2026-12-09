"""Ball tracks from candidates (padel.ball.track) on synthetic trajectories."""

from fractions import Fraction

import numpy as np
import pytest

from padel.ball import track
from padel.io.ball_tracks import read_track, write_track

LIMIT_PX = 150.0


def parabola(n: int, start: int = 100) -> dict[int, tuple[float, float]]:
    """A lob: x moves steadily right, y rises then falls (image y grows downwards)."""
    t = np.arange(n)
    x = 400 + 12.0 * t
    y = 700 - 30.0 * t + 0.8 * t ** 2
    return {start + i: (float(x[i]), float(y[i])) for i in range(n)}


def bounce(n: int, start: int = 0) -> dict[int, tuple[float, float]]:
    """The ball falls to the floor at y = 800 and bounces back up: the vertical image velocity flips."""
    t = np.arange(n) - n // 2
    return {start + i: (900.0 + 8.0 * t[i], 800.0 - 6.0 * abs(t[i])) for i in range(n)}


def test_max_step_from_the_near_baseline():
    # Court m -> image px: 100 px per metre across, near baseline at y = 900 px.
    court_to_image = np.array([[100.0, 0.0, 400.0], [0.0, -20.0, 900.0], [0.0, 0.0, 1.0]])
    limit = track.max_step_px(np.linalg.inv(court_to_image), Fraction(30000, 1001))
    assert limit == pytest.approx(35.0 / (30000 / 1001) * 100.0 * track.STEP_MARGIN)


def test_parabola_with_distractors_follows_the_ball():
    truth = parabola(30)
    candidates = {}
    for frame, (x, y) in truth.items():
        # The ball is weaker than a static distractor on some frames (rank 2), and a
        # far-away flicker appears too: the physical limit must keep the track on the ball.
        ball = (x, y, 0.35 if frame % 4 == 0 else 0.8)
        head = (1500.0, 300.0, 0.6 if frame % 4 == 0 else 0.1)
        candidates[frame] = sorted([ball, head], key=lambda c: -c[2])
    rows = track.build_track(100, 130, candidates, LIMIT_PX)
    assert all(r["visible"] for r in rows)
    for row in rows:
        assert (row["x"], row["y"]) == pytest.approx(truth[row["frame"]], abs=0.01)
        assert row["source"] == track.DETECTED


def test_gap_is_interpolated_and_marked():
    truth = parabola(20)
    hidden = {108, 109, 110}
    candidates = {f: [(x, y, 0.9)] for f, (x, y) in truth.items() if f not in hidden}
    rows = {r["frame"]: r for r in track.build_track(100, 120, candidates, LIMIT_PX)}
    for frame in hidden:
        assert rows[frame]["visible"] == 1 and rows[frame]["source"] == track.INTERPOLATED
        assert rows[frame]["score"] is None
        # A straight line between frames 107 and 111 stays close to the parabola.
        assert abs(rows[frame]["x"] - truth[frame][0]) < 1.0
        assert abs(rows[frame]["y"] - truth[frame][1]) < 10.0


def test_long_gap_is_not_filled():
    truth = parabola(20)
    hidden = set(range(105, 112))      # 7 frames > MAX_GAP_FRAMES
    candidates = {f: [(x, y, 0.9)] for f, (x, y) in truth.items() if f not in hidden}
    rows = {r["frame"]: r for r in track.build_track(100, 120, candidates, LIMIT_PX)}
    assert all(rows[f]["visible"] == 0 for f in hidden)


def test_isolated_short_run_is_dropped():
    truth = parabola(10)
    candidates = {f: [(x, y, 0.9)] for f, (x, y) in truth.items()}
    candidates[130] = [(200.0, 200.0, 0.95)]      # two strong frames far from anything
    candidates[131] = [(205.0, 203.0, 0.95)]
    rows = {r["frame"]: r for r in track.build_track(100, 140, candidates, LIMIT_PX)}
    assert rows[130]["visible"] == 0 and rows[131]["visible"] == 0
    assert all(rows[f]["visible"] == 1 for f in range(100, 110))


def test_bounce_is_kept_through_the_turn():
    truth = bounce(21)
    candidates = {f: [(x, y, 0.7), (x + 400.0, y - 300.0, 0.3)] for f, (x, y) in truth.items()}
    rows = track.build_track(0, 21, candidates, LIMIT_PX)
    ys = [r["y"] for r in rows]
    assert ys == pytest.approx([truth[f][1] for f in range(21)])
    assert int(np.argmax(ys)) == 10       # the lowest point in the image is the bounce


def test_jump_beyond_the_limit_goes_through_no_ball():
    # Two tracks 600 px apart, back to back: they cannot be one ball, so the path
    # must pass through "no ball" for one frame (9 or 10) between them.
    # Each moves 15 px per frame: a ball, not a still point (track.STILL_STEP_PX).
    candidates = {f: [(100.0 + 15 * f, 500.0, 0.9)] for f in range(0, 10)}
    candidates.update({f: [(900.0 + 15 * f, 500.0, 0.9)] for f in range(10, 20)})
    choice = track.viterbi(list(range(20)), candidates, LIMIT_PX)
    assert [f for f in range(20) if choice[f] is None] in ([9], [10])
    rows = track.build_track(0, 20, candidates, LIMIT_PX)
    # The 1-frame gap is not interpolated: 600 px in 2 frames is beyond the limit.
    assert sum(r["visible"] for r in rows) == 19


def test_weak_candidates_alone_are_not_a_track():
    candidates = {f: [(500.0 + 3 * f, 400.0, 0.1)] for f in range(30)}
    rows = track.build_track(0, 30, candidates, LIMIT_PX)
    assert not any(r["visible"] for r in rows)


def test_csv_round_trip(tmp_path):
    truth = parabola(12)
    candidates = {f: [(x, y, 0.9)] for f, (x, y) in truth.items() if f != 105}
    rows = track.build_track(100, 115, candidates, LIMIT_PX)
    write_track(tmp_path / "shot_001.csv", rows)
    loaded = read_track(tmp_path / "shot_001.csv")
    assert loaded["frame"].tolist() == list(range(100, 115))
    assert loaded["interpolated"].tolist().count(True) == 1
    assert np.isnan(loaded["xy"][-1, 0])           # frames 112-114 have no candidate
    assert loaded["xy"][0] == pytest.approx(truth[100], abs=0.01)


def test_a_fixed_spot_is_never_the_ball():
    truth = parabola(30)
    candidates = {f: [(x, y, 0.6)] for f, (x, y) in truth.items()}
    for frame in range(100, 130, 2):              # a logo the model fires on in 15 frames, stronger than the ball
        candidates[frame] = [(1500.0, 120.0, 0.9)] + candidates[frame]
    rows = track.build_track(100, 130, candidates, LIMIT_PX)
    assert all(abs(r["x"] - 1500.0) > 1 for r in rows if r["visible"])


def test_an_isolated_still_run_is_dropped_but_a_slow_ball_is_kept():
    candidates = {f: [(800.0 + (f % 2), 300.0, 0.9)] for f in range(10, 16)}          # appears still, vanishes
    slow = {f: [(400.0 + 4.0 * f, 500.0 - 30.0 + 0.5 * (f - 40) ** 2, 0.9)] for f in range(30, 50)}
    rows = track.build_track(0, 60, {**candidates, **slow}, LIMIT_PX)
    seen = {r["frame"] for r in rows if r["visible"] and r["source"] == track.DETECTED}
    assert not seen & set(range(10, 16))
    assert set(range(30, 50)) <= seen

