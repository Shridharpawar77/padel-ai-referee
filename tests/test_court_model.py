"""Tests for the court model and homography helpers."""

import cv2
import numpy as np

from padel.court.model import apply_homography, landmarks, model_lines, sample_segment


def test_landmarks_match_court_dimensions():
    points = landmarks()
    assert len(points) == 14
    assert np.allclose(points["far_right_corner"], [10, 20])
    # FIP: service lines 6.95 m from the net at y = 10.
    assert np.isclose(points["near_t"][1], 10 - 6.95)
    assert np.isclose(points["far_t"][1], 10 + 6.95)
    # Centre line runs 0.20 m past each service line.
    assert np.isclose(points["near_centre_end"][1], 3.05 - 0.20)


def test_painted_lines_are_service_and_centre_lines():
    assert set(model_lines(painted_only=True)) == {"near_service_line", "far_service_line", "centre_line"}


def test_homography_round_trip():
    court = np.array([[0, 0], [10, 0], [10, 20], [0, 20]], dtype=np.float32)
    image = np.array([[150, 920], [1700, 920], [1340, 300], [580, 300]], dtype=np.float32)
    H = cv2.getPerspectiveTransform(image, court)            # image -> court
    assert np.allclose(apply_homography(H, image), court, atol=1e-6)
    back = apply_homography(np.linalg.inv(H), apply_homography(H, image))
    assert np.allclose(back, image, atol=1e-6)


def test_sample_segment_includes_both_ends():
    points = sample_segment(np.array([0.0, 0.0]), np.array([10.0, 0.0]), 1.0)
    assert len(points) == 11
    assert np.allclose(points[0], [0, 0]) and np.allclose(points[-1], [10, 0])
