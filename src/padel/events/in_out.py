"""In/out and service-box calls: P(the ball landed inside a rectangle of the court).

A bounce is seen as a point in the image with some pixel uncertainty. The
homography H (image px -> court m) is locally linear, so its Jacobian at the
bounce turns pixel uncertainty into court-metre uncertainty. A far-side
pixel covers more court than a near-side one, so far-side calls come out
less certain, as they should.

P(inside) is the product of two normal-CDF differences, one along x and one
along y. That treats the x and y errors as independent, which ignores the
small correlation the perspective adds; the dev calibration of the sigma
multiplier absorbs part of that.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import yaml

from padel.events.decision import binary_call
from padel.io.event_log import Call

COURT = yaml.safe_load((Path(__file__).resolve().parents[3] / "configs" / "court.yaml").read_text())
COURT_WIDTH_M, COURT_LENGTH_M, NET_Y_M = COURT["width_m"], COURT["length_m"], COURT["net_y_m"]
SERVICE_LINE_FROM_NET_M = COURT["service_line_from_net_m"]
CENTRE_X_M = COURT_WIDTH_M / 2
NEAR_SERVICE_Y_M = NET_Y_M - SERVICE_LINE_FROM_NET_M      # 3.05
FAR_SERVICE_Y_M = NET_Y_M + SERVICE_LINE_FROM_NET_M       # 16.95
MIN_SIGMA_M = 1e-6          # keeps the CDF finite when an input has no uncertainty

# Rectangles as (x_min, x_max, y_min, y_max) in court metres.
COURT_RECT = (0.0, COURT_WIDTH_M, 0.0, COURT_LENGTH_M)
SERVICE_BOXES = {
    "near_left": (0.0, CENTRE_X_M, NEAR_SERVICE_Y_M, NET_Y_M),
    "near_right": (CENTRE_X_M, COURT_WIDTH_M, NEAR_SERVICE_Y_M, NET_Y_M),
    "far_left": (0.0, CENTRE_X_M, NET_Y_M, FAR_SERVICE_Y_M),
    "far_right": (CENTRE_X_M, COURT_WIDTH_M, NET_Y_M, FAR_SERVICE_Y_M),
}


def apply_homography(homography: np.ndarray, point_px: tuple[float, float]) -> tuple[float, float]:
    """Map an image point (px) to the court (m) with H."""
    x, y, w = homography @ np.array([point_px[0], point_px[1], 1.0])
    return float(x / w), float(y / w)


def homography_jacobian(homography: np.ndarray, point_px: tuple[float, float]) -> np.ndarray:
    """2x2 matrix of d(court m) / d(image px) at an image point."""
    h = homography
    big_x, big_y, w = h @ np.array([point_px[0], point_px[1], 1.0])
    return np.array([
        [(h[0, 0] * w - big_x * h[2, 0]) / w ** 2, (h[0, 1] * w - big_x * h[2, 1]) / w ** 2],
        [(h[1, 0] * w - big_y * h[2, 0]) / w ** 2, (h[1, 1] * w - big_y * h[2, 1]) / w ** 2],
    ])


def court_sigma(homography: np.ndarray, point_px: tuple[float, float], sigma_px: float) -> tuple[float, float]:
    """Standard deviation in court x and y (m) of a point with isotropic pixel error sigma_px."""
    jacobian = homography_jacobian(homography, point_px)
    covariance = sigma_px ** 2 * jacobian @ jacobian.T
    return float(math.sqrt(covariance[0, 0])), float(math.sqrt(covariance[1, 1]))


def normal_cdf(z: float) -> float:
    """Standard normal cumulative distribution."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def p_inside(point_m: tuple[float, float], sigma_m: tuple[float, float], rect: tuple[float, ...]) -> float:
    """P(a Gaussian point lies inside rect), with independent x and y errors."""
    x_min, x_max, y_min, y_max = rect
    sx, sy = max(sigma_m[0], MIN_SIGMA_M), max(sigma_m[1], MIN_SIGMA_M)
    px = normal_cdf((x_max - point_m[0]) / sx) - normal_cdf((x_min - point_m[0]) / sx)
    py = normal_cdf((y_max - point_m[1]) / sy) - normal_cdf((y_min - point_m[1]) / sy)
    return px * py


def side_of(point_m: tuple[float, float]) -> str:
    """near or far half of the court."""
    return "near" if point_m[1] < NET_Y_M else "far"


def diagonal_box(server_slot: str) -> str:
    """The service box a serve from this slot must land in: the other end, the other half of x.

    near_right serves to far_left, near_left to far_right, and so on.
    """
    end, half = server_slot.split("_")
    return f"{'far' if end == 'near' else 'near'}_{'left' if half == 'right' else 'right'}"


def position_call(kind: str, frame: int, point_px: tuple[float, float], homography: np.ndarray,
                  sigma_px: float, rect: tuple[float, ...], threshold: float,
                  answers: tuple[str, str] = ("in", "out")) -> Call:
    """Inside or outside a rectangle for a bounce seen at point_px (px), with its evidence."""
    point_m = apply_homography(homography, point_px)
    sigma_m = court_sigma(homography, point_px, sigma_px)
    evidence = {"frame": frame, "contact_px": [round(point_px[0], 1), round(point_px[1], 1)],
                "court_m": [round(point_m[0], 3), round(point_m[1], 3)],
                "sigma_m": [round(sigma_m[0], 3), round(sigma_m[1], 3)], "side": side_of(point_m)}
    return binary_call(kind, p_inside(point_m, sigma_m, rect), answers, threshold, evidence)


def in_out_call(frame: int, point_px: tuple[float, float], homography: np.ndarray, sigma_px: float,
                threshold: float) -> Call:
    """Did the bounce land inside the 10 m x 20 m court?"""
    return position_call("in_out", frame, point_px, homography, sigma_px, COURT_RECT, threshold)


def court_point_call(kind: str, frame: int, point_m: tuple[float, float], sigma_m: tuple[float, float],
                     rect: tuple[float, ...], threshold: float, answers: tuple[str, str] = ("in", "out"),
                     evidence: dict | None = None) -> Call:
    """Inside or outside a rectangle for a bounce already in court metres with its sigma (m), e.g. a
    landing point from the ball's fitted flight (padel.events.flight_contacts)."""
    evidence = {"frame": frame, "court_m": [round(point_m[0], 3), round(point_m[1], 3)],
                "sigma_m": [round(sigma_m[0], 3), round(sigma_m[1], 3)], "side": side_of(point_m), **(evidence or {})}
    return binary_call(kind, p_inside(point_m, sigma_m, rect), answers, threshold, evidence)
