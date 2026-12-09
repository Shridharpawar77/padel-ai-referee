"""Fit the image-to-court homography on one broadcast frame (CLAUDE.md pipeline step 2).

What the main camera shows (checked on frames of this clip): under the
arena lights only the NEAR half of the floor, from the near back wall to the
net, is bright saturated blue. The far half is darker, and so is the floor
outside the glass. The painted lines (both service lines and the centre
line) are thin, bright and unsaturated on both halves.

Steps, all on the full 1920x1080 frame:
  1. Near-half mask: the union of the large bright-blue regions, as a
     convex hull. Its 4 corners are court (0, 0), (10, 0), (10, 10), (0, 10):
     the near wall bases and the net base. That gives a first guess of H.
  2. Line mask: thin, bright, unsaturated pixels (a top-hat filter).
  3. Refinement: move the image positions of the 4 court corners (8 numbers,
     in pixels) to minimise the distance from the projected painted lines
     to the line mask, plus (at half weight) the distance from the
     projected near-half outline to the near-half mask's edge. Only line
     pixels near the guessed court count, so the net tape, players and
     the ad boards cannot pull the fit away.
  4. Score: the line-alignment error, the median distance (px) from points
     along the visible projected painted lines to the nearest line pixel.

H always maps image pixels to court metres.
"""

from __future__ import annotations

import cv2
import numpy as np
from scipy.optimize import least_squares

from padel.court.model import apply_homography, landmarks, model_lines, sample_segment

COURT_CORNERS_M = np.array([[0, 0], [10, 0], [10, 20], [0, 20]], dtype=np.float32)
NEAR_HALF_CORNERS_M = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], dtype=np.float32)

# Floor colour, OpenCV HSV (hue 0-180). The lit near half measured at about
# (101, 241, 231) with V 191 to 210 inside it; the floor outside the glass
# and the far half are darker.
FLOOR_HUE_RANGE = (95, 112)
FLOOR_MIN_SATURATION = 150
FLOOR_MIN_VALUE = 190
# A region of the near half covers 5% of the frame or more (the three on
# frame 4523 were 5.8% to 8.3%); smaller bright-blue blobs are ad boards.
FLOOR_MIN_COMPONENT_SHARE = 0.03
NEAR_HALF_MIN_SHARE = 0.10          # the whole near half covers at least 10% of the frame
# Painted lines: thin and brighter than their surroundings, and nearly white.
LINE_TOPHAT_KERNEL_PX = 15          # wider than a painted line (about 4-8 px), narrower than a player
LINE_MIN_TOPHAT = 40                # grey levels above the local background
LINE_MAX_SATURATION = 90
COURT_MARGIN_PX = 40                # line pixels further than this outside the guessed court are ignored
LINE_SAMPLE_STEP_M = 0.10           # spacing of points along model lines
OK_LINE_ERROR_PX = 4.0              # plan: a sample is ok if the line error is under 4 px
FAR_PX = 30.0                       # cap on one point's distance, so occlusions do not dominate
EDGE_WEIGHT = 0.5                   # the near-half outline is less sharp than paint, so it counts half
CLICK_RANSAC_PX = 5.0
MAX_CENTRE_LINE_TILT_DEG = 15.0     # main camera: the centre line is close to vertical in the image               # a clicked landmark further than this from the fit is an outlier


def bright_floor(frame: np.ndarray, hue_range: tuple[int, int] = FLOOR_HUE_RANGE) -> np.ndarray:
    """Bright, saturated blue pixels (uint8 0/255), specks removed. hue_range (OpenCV hue) is the frozen one unless
    the web app's fallback passes the court's own (padel.court.fallback)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    blue = cv2.inRange(hsv, (hue_range[0], FLOOR_MIN_SATURATION, FLOOR_MIN_VALUE),
                       (hue_range[1], 255, 255))
    return cv2.morphologyEx(blue, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


def near_half_mask(frame: np.ndarray, hue_range: tuple[int, int] = FLOOR_HUE_RANGE) -> np.ndarray | None:
    """Filled convex hull (uint8 0/255) of the large bright-blue regions, or None if too small. hue_range as in
    bright_floor."""
    blue = bright_floor(frame, hue_range)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(blue)
    big = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= FLOOR_MIN_COMPONENT_SHARE * blue.size]
    if not big:
        return None
    points = cv2.findNonZero(np.isin(labels, big).astype(np.uint8))
    mask = np.zeros_like(blue)
    cv2.fillConvexPoly(mask, cv2.convexHull(points), 255)
    return mask if cv2.countNonZero(mask) >= NEAR_HALF_MIN_SHARE * blue.size else None


def line_mask(frame: np.ndarray) -> np.ndarray:
    """Thin, bright, unsaturated pixels anywhere in the frame (uint8 0/255)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (LINE_TOPHAT_KERNEL_PX, LINE_TOPHAT_KERNEL_PX))
    tophat = cv2.morphologyEx(hsv[..., 2], cv2.MORPH_TOPHAT, kernel)
    return ((tophat >= LINE_MIN_TOPHAT) & (hsv[..., 1] <= LINE_MAX_SATURATION)).astype(np.uint8) * 255


def outline(mask: np.ndarray) -> np.ndarray:
    """A filled mask's outline, 1 px wide (uint8 0/255)."""
    edges = np.zeros_like(mask)
    contours = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]
    cv2.drawContours(edges, contours, -1, 255, 1)
    return edges


def distance_to(mask: np.ndarray) -> np.ndarray:
    """Per pixel, the distance in pixels to the nearest non-zero pixel of mask (float32)."""
    return cv2.distanceTransform(255 - mask, cv2.DIST_L2, 5)


def order_corners(quad: np.ndarray) -> np.ndarray:
    """Order 4 image points as near-left, near-right, far-right, far-left (near = bottom of image)."""
    by_y = quad[np.argsort(quad[:, 1])]
    far, near = by_y[:2], by_y[2:]
    far, near = far[np.argsort(far[:, 0])], near[np.argsort(near[:, 0])]
    return np.array([near[0], near[1], far[1], far[0]], dtype=np.float32)


def quad_corners(mask: np.ndarray) -> np.ndarray | None:
    """A filled convex mask simplified to 4 ordered corners, or None if it is not 4-sided."""
    contour = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
    for share in (0.01, 0.02, 0.04, 0.08):
        quad = cv2.approxPolyDP(contour, share * cv2.arcLength(contour, True), True)
        if len(quad) == 4:
            return order_corners(quad.reshape(4, 2).astype(np.float32))
    return None


def guess_from_near_half(near_half: np.ndarray) -> np.ndarray | None:
    """First-guess H (image px -> court m) from the near half's 4 corners, or None."""
    corners = quad_corners(near_half)
    return None if corners is None else cv2.getPerspectiveTransform(corners, NEAR_HALF_CORNERS_M)


def court_to_image(H: np.ndarray, points_m: np.ndarray) -> np.ndarray:
    """Project court points (metres) into the image (px) with the inverse of H."""
    return apply_homography(np.linalg.inv(H), points_m)


def painted_points() -> np.ndarray:
    """Points (metres) every LINE_SAMPLE_STEP_M along the painted lines."""
    return np.vstack([sample_segment(a, b, LINE_SAMPLE_STEP_M) for a, b in model_lines(painted_only=True).values()])


def near_half_outline_points() -> np.ndarray:
    """Points (metres) along the near half's outline: near back wall, side walls to the net, net base."""
    corners = NEAR_HALF_CORNERS_M.astype(np.float64)
    return np.vstack([sample_segment(corners[i], corners[(i + 1) % 4], LINE_SAMPLE_STEP_M) for i in range(4)])


def sample_distance(distance: np.ndarray, points_px: np.ndarray, cap: float = FAR_PX) -> np.ndarray:
    """Distance-map values at sub-pixel points (bilinear), capped; points outside the frame get the cap."""
    xy = points_px.astype(np.float32).reshape(-1, 1, 2)
    values = cv2.remap(distance, xy[..., 0], xy[..., 1], cv2.INTER_LINEAR,
                       borderMode=cv2.BORDER_CONSTANT, borderValue=cap)
    return np.minimum(values.ravel(), cap)


def visible(points_px: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """Boolean per point: inside the frame (shape is height, width, ...)."""
    h, w = shape[:2]
    return (points_px[:, 0] >= 0) & (points_px[:, 0] < w) & (points_px[:, 1] >= 0) & (points_px[:, 1] < h)


def line_error_px(H: np.ndarray, line_distance: np.ndarray) -> float:
    """Median distance (px) from visible projected painted-line points to the nearest line pixel; inf if none."""
    points = court_to_image(H, painted_points())
    points = points[visible(points, line_distance.shape)]
    if len(points) == 0:
        return float("inf")
    return float(np.median(sample_distance(line_distance, points, cap=np.inf)))


def plausible(H: np.ndarray, shape: tuple[int, ...]) -> bool:
    """A sane main-camera view of the court.

    The court must project to a convex quad, wider at the near end, covering
    10% of the frame or more, with the centre line within
    MAX_CENTRE_LINE_TILT_DEG of vertical: the main camera sits behind the
    middle of the near back wall.
    """
    corners = court_to_image(H, COURT_CORNERS_M).astype(np.float32)
    if not np.isfinite(corners).all() or not cv2.isContourConvex(corners.reshape(-1, 1, 2)):
        return False
    near_width = np.linalg.norm(corners[1] - corners[0])
    far_width = np.linalg.norm(corners[2] - corners[3])
    points = landmarks()
    near_t, far_t = court_to_image(H, np.array([points["near_t"], points["far_t"]]))
    tilt = np.degrees(np.arctan2(abs(far_t[0] - near_t[0]), abs(far_t[1] - near_t[1])))
    return (near_width > far_width and tilt <= MAX_CENTRE_LINE_TILT_DEG
            and cv2.contourArea(corners) >= NEAR_HALF_MIN_SHARE * shape[0] * shape[1])


def fit_cost(H: np.ndarray, line_distance: np.ndarray) -> float:
    """Mean capped distance (px) of the visible painted-line points; used to choose between fits.

    The mean of capped distances punishes a fit that misses many points
    more than the median does, so it separates right and wrong fits better
    when the line mask also holds players and the net tape.
    """
    points = court_to_image(H, painted_points())
    points = points[visible(points, line_distance.shape)]
    return float(np.mean(sample_distance(line_distance, points))) if len(points) else float("inf")


def court_band(H: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    """The projected court polygon grown by COURT_MARGIN_PX (uint8 0/255)."""
    band = np.zeros(shape[:2], np.uint8)
    corners = court_to_image(H, COURT_CORNERS_M).round().astype(np.int32)
    cv2.fillConvexPoly(band, corners, 255)
    return cv2.dilate(band, np.ones((2 * COURT_MARGIN_PX + 1,) * 2, np.uint8))


def refine(H: np.ndarray, line_distance: np.ndarray, edge_distance: np.ndarray | None) -> np.ndarray:
    """Move the 4 court corners in the image so the painted lines (and the near-half outline) fit.

    Robust least squares (soft L1, scale 2 px) on distance-map values at
    points along the projected lines. The 8 unknowns are pixel positions,
    which keeps the problem well scaled. edge_distance None skips the
    outline term. Returns the refined H.
    """
    painted, edge_points = painted_points(), near_half_outline_points()

    def residuals(corner_px: np.ndarray) -> np.ndarray:
        to_image = cv2.getPerspectiveTransform(COURT_CORNERS_M, corner_px.reshape(4, 2).astype(np.float32))
        terms = [sample_distance(line_distance, apply_homography(to_image, painted))]
        if edge_distance is not None:
            terms.append(EDGE_WEIGHT * sample_distance(edge_distance, apply_homography(to_image, edge_points)))
        return np.concatenate(terms)

    start = court_to_image(H, COURT_CORNERS_M).ravel()
    # diff_step 1e-3 (relative) is about 1 px for corners near 1000 px: smoother than the default.
    result = least_squares(residuals, start, loss="soft_l1", f_scale=2.0, diff_step=1e-3, max_nfev=300)
    return cv2.getPerspectiveTransform(result.x.reshape(4, 2).astype(np.float32), COURT_CORNERS_M)


def fit_frame(frame: np.ndarray, starts: list[np.ndarray]) -> tuple[np.ndarray | None, float, int]:
    """Best refined H for one frame, its line error (px), and which start won.

    Tries each given starting H (the previous sample's H, a reference H) and
    the near-half guess, refines each, and keeps the plausible one with the
    lowest fit_cost. The returned error is line_error_px of that fit. The
    index is into `starts`, or len(starts) for the near-half guess.
    Returns (None, inf, -1) if nothing plausible was found.
    """
    near_half = near_half_mask(frame)
    guesses = list(starts)
    if near_half is not None and (guess := guess_from_near_half(near_half)) is not None:
        guesses.append(guess)
    return refine_starts(frame, guesses, near_half)


def refine_starts(frame: np.ndarray, guesses: list[np.ndarray],
                  near_half: np.ndarray | None) -> tuple[np.ndarray | None, float, int]:
    """fit_frame's steps for given starting H's: refine each plausible one on the frame's painted lines (and the
    near-half mask's outline, uint8 0/255, if not None) and keep the plausible fit with the lowest fit_cost.
    fit_frame passes its starts plus its near-half guess; the web app's fallback (padel.court.fallback) its own.
    Returns (H, line error in px, index into guesses), or (None, inf, -1)."""
    lines = line_mask(frame)
    edge_distance = None if near_half is None else distance_to(outline(near_half))
    best, best_cost, best_error, best_index = None, float("inf"), float("inf"), -1
    for index, guess in enumerate(guesses):
        if not plausible(guess, frame.shape):
            continue
        line_distance = distance_to(cv2.bitwise_and(lines, court_band(guess, frame.shape)))
        H = refine(guess, line_distance, edge_distance)
        cost = fit_cost(H, line_distance)
        if plausible(H, frame.shape) and cost < best_cost:
            best, best_cost, best_error, best_index = H, cost, line_error_px(H, line_distance), index
    return best, best_error, best_index


def fit_from_points(points_px: dict[str, list[float]]) -> np.ndarray:
    """H (image px -> court m) from clicked landmarks {name: [x, y]} (names from src/configs/court.yaml).

    RANSAC with a CLICK_RANSAC_PX reprojection threshold, so one bad click
    is ignored. The fit is court -> image, so the threshold is in pixels,
    and then inverted. Needs 4 or more points.
    """
    court = landmarks()
    names = [n for n in points_px if n in court]
    if len(names) < 4:
        raise ValueError(f"need at least 4 known landmarks, got {names}")
    image = np.array([points_px[n] for n in names], dtype=np.float64)
    metres = np.array([court[n] for n in names], dtype=np.float64)
    to_image, _ = cv2.findHomography(metres, image, cv2.RANSAC, ransacReprojThreshold=CLICK_RANSAC_PX)
    return np.linalg.inv(to_image)
