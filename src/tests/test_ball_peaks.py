"""Tests for heatmap peak extraction (padel.ball.peaks)."""

import numpy as np

from padel.ball.peaks import MAX_PEAKS, heatmap_peaks

H, W = 288, 512


def blob(x, y, height, sigma=1.5):
    """A Gaussian blob centred at sub-pixel (x, y) with the given peak height."""
    grid_y, grid_x = np.mgrid[0:H, 0:W]
    return (height * np.exp(-((grid_x - x) ** 2 + (grid_y - y) ** 2) / (2 * sigma ** 2))).astype(np.float32)


def test_empty_heatmap_has_no_peaks():
    assert heatmap_peaks(np.zeros((H, W), np.float32)) == []


def test_single_blob_is_found_at_sub_pixel_centre():
    peaks = heatmap_peaks(blob(100.3, 50.6, 0.9))
    assert len(peaks) == 1
    x, y, score = peaks[0]
    assert abs(x - 100.3) < 0.25 and abs(y - 50.6) < 0.25
    assert 0.8 < score <= 0.9


def test_peaks_are_strongest_first_and_capped():
    heatmap = blob(50, 50, 0.3) + blob(200, 100, 0.9) + blob(400, 200, 0.6) + blob(300, 30, 0.2)
    peaks = heatmap_peaks(heatmap)
    assert len(peaks) == MAX_PEAKS
    assert [round(p[0]) for p in peaks] == [200, 400, 50]


def test_weak_blob_below_threshold_is_dropped():
    peaks = heatmap_peaks(blob(100, 100, 0.9) + blob(300, 100, 0.04))
    assert len(peaks) == 1


def test_flat_top_gives_one_peak():
    heatmap = np.zeros((H, W), np.float32)
    heatmap[100:103, 200:203] = 1.0   # saturated 3x3 top
    peaks = heatmap_peaks(heatmap)
    assert len(peaks) == 1
    assert abs(peaks[0][0] - 201) < 1e-6 and abs(peaks[0][1] - 101) < 1e-6
