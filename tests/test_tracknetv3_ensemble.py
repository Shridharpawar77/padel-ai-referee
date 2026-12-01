"""Tests for TrackNetV3's temporal ensemble, re-implemented in padel.ball.tracknetv3."""

import numpy as np

from padel.ball.tracknetv3 import combine_windows, ensemble_weights

SEQ_LEN = 8


def test_weights_match_upstream_for_seq_len_8():
    # Upstream get_ensemble_weight(8, "weight"): [1, 2, 3, 4, 4, 3, 2, 1] / 20.
    assert np.allclose(ensemble_weights(8), np.array([1, 2, 3, 4, 4, 3, 2, 1]) / 20)


def test_weights_for_odd_length_are_symmetric():
    assert np.allclose(ensemble_weights(5), np.array([1, 2, 3, 2, 1]) / 9)


def window(first_frame):
    """A fake window whose heatmap at position p is filled with the value first_frame + 10 * p."""
    return np.stack([np.full((2, 2), first_frame + 10.0 * p) for p in range(SEQ_LEN)])


def test_full_ensemble_uses_positional_weights():
    windows = {s: window(s) for s in range(0, 8)}       # frame 7 is in windows 0..7
    combined = combine_windows(7, windows, SEQ_LEN)
    weights = ensemble_weights(SEQ_LEN)
    expected = sum(weights[7 - s] * (s + 10.0 * (7 - s)) for s in range(8))
    assert np.allclose(combined, expected)


def test_shot_start_averages_available_windows():
    windows = {0: window(0), 1: window(1)}               # frame 1 is in windows 0 and 1 only
    combined = combine_windows(1, windows, SEQ_LEN)
    assert np.allclose(combined, ((0 + 10.0) + (1 + 0.0)) / 2)
