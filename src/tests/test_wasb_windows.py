"""Tests for the WASB wrapper's pure helpers (no weights needed).

padel.ball.wasb imports WASB-SBDT's code from the src/third_party/ submodule, so
these tests skip in a clone whose submodules are not initialised yet
(README: git submodule update --init).
"""

import numpy as np
import pytest

wasb = pytest.importorskip("padel.ball.wasb", reason="src/third_party/WASB-SBDT submodule not initialised")
affine_matrices, pick_ball, window_starts = wasb.affine_matrices, wasb.pick_ball, wasb.window_starts


def candidate(x, y, score):
    return {"xy": np.array([x, y], dtype=float), "score": score}


def test_pick_ball_takes_best_score_without_a_previous_ball():
    picked = pick_ball([candidate(10, 10, 1.0), candidate(900, 500, 3.0)], previous_xy=None)
    assert picked["score"] == 3.0


def test_pick_ball_ignores_candidates_300_px_or_more_from_previous_ball():
    previous = np.array([100.0, 100.0])
    picked = pick_ball([candidate(110, 100, 1.0), candidate(400, 100, 9.0)], previous)
    assert picked["score"] == 1.0
    assert pick_ball([candidate(400, 100, 9.0)], previous) is None


def test_windows_cover_every_frame_once_when_divisible_by_three():
    assert window_starts(9) == [0, 3, 6]


def test_extra_window_ends_on_the_last_frame():
    # 584 frames: 194 full windows cover 0..581, one more covers 581..583.
    starts = window_starts(584)
    assert starts[-2:] == [579, 581]
    covered = {s + k for s in starts for k in range(3)}
    assert covered == set(range(584))


def test_affine_is_a_plain_resize_for_16_by_9():
    # 1920x1080 -> 512x288 is a uniform scale of 512/1920 with no shift, and
    # the inverse maps heatmap pixels straight back to source pixels.
    to_input, to_source = affine_matrices(1920, 1080)
    assert np.allclose(to_input, [[512 / 1920, 0, 0], [0, 512 / 1920, 0]], atol=1e-4)
    assert np.allclose(to_source @ [256, 144, 1], [960, 540], atol=1e-2)
