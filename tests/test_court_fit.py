"""Tests for the court homography fit on synthetic images (padel.court.fit)."""

import cv2
import numpy as np

from padel.court import fit
from padel.court.model import landmarks, model_lines, sample_segment

SHAPE = (1080, 1920)
# Image positions of the court corners in a main-camera-like view (taken
# from a real fit): near-left, near-right, far-right, far-left.
TRUE_CORNERS_PX = np.array([[244, 912], [1685, 912], [1320, 303], [600, 303]], dtype=np.float32)
TRUE_H = cv2.getPerspectiveTransform(TRUE_CORNERS_PX, fit.COURT_CORNERS_M)


def painted_line_image(H):
    """A black image with the painted court lines drawn 5 px wide, as the line mask would see them."""
    image = np.zeros(SHAPE, np.uint8)
    for start, end in model_lines(painted_only=True).values():
        points = fit.court_to_image(H, sample_segment(start, end, 0.05)).round().astype(np.int32)
        cv2.polylines(image, [points.reshape(-1, 1, 2)], False, 255, 5)
    return image


def corner_error_px(H_a, H_b):
    """Largest distance (px) between the projected court corners of two homographies."""
    a = fit.court_to_image(H_a, fit.COURT_CORNERS_M)
    b = fit.court_to_image(H_b, fit.COURT_CORNERS_M)
    return float(np.linalg.norm(a - b, axis=1).max())


def test_order_corners():
    shuffled = TRUE_CORNERS_PX[[2, 0, 3, 1]]
    assert np.array_equal(fit.order_corners(shuffled), TRUE_CORNERS_PX)


def test_true_view_is_plausible_and_mirror_is_not():
    assert fit.plausible(TRUE_H, SHAPE)
    upside_down = cv2.getPerspectiveTransform(TRUE_CORNERS_PX[[3, 2, 1, 0]], fit.COURT_CORNERS_M)
    assert not fit.plausible(upside_down, SHAPE)


def near_half_image(H):
    """The near half of the floor (court y 0 to 10) filled, as the near-half mask would see it."""
    image = np.zeros(SHAPE, np.uint8)
    corners = fit.court_to_image(H, fit.NEAR_HALF_CORNERS_M).round().astype(np.int32)
    cv2.fillConvexPoly(image, corners, 255)
    return image


def test_refine_recovers_the_true_homography_from_a_shifted_start():
    # Painted lines alone leave the court's width free (shrinking along the
    # service lines keeps every point on paint); the near-half outline pins it.
    line_distance = fit.distance_to(painted_line_image(TRUE_H))
    edge_distance = fit.distance_to(fit.outline(near_half_image(TRUE_H)))
    shifted = cv2.getPerspectiveTransform(TRUE_CORNERS_PX + np.float32([[8, -6], [-7, 5], [6, 6], [-5, -7]]),
                                          fit.COURT_CORNERS_M)
    refined = fit.refine(shifted, line_distance, edge_distance)
    # The far corners are extrapolated beyond the near-half outline and only
    # the far service line holds them, so they get 3 px of slack.
    assert corner_error_px(refined, TRUE_H) < 3.0
    assert fit.line_error_px(refined, line_distance) < 1.0


def test_fit_from_clicked_points_matches_and_ignores_one_bad_click():
    court = landmarks()
    clicks = {name: fit.court_to_image(TRUE_H, court[name][None])[0].tolist() for name in court}
    clicks["near_t"][0] += 60          # one bad click, 60 px off
    H = fit.fit_from_points(clicks)
    assert corner_error_px(H, TRUE_H) < 0.5
