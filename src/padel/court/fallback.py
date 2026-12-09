"""The web app's second try at the court fit (session N), used only where the frozen fit found no court.

Since session P its line check (lines_on_paint, item 4 below) also runs on every frozen sample of every shot in the
app's runs (src/scripts/fit_court.py's recheck): a frozen fit that passes the pooled bound with one painted line off
paint counts as not ok, and a shot that drops under 90% that way comes here like a shot with no court.

Why it exists (docs/final_report_N.md, item 1): the frozen fit (padel.court.fit) starts each cold fit from a floor
mask set on Rotterdam, where only the near half is brightly lit: OpenCV hue 95 to 112, value 190 or more. On
another venue that fails while the court lines are plainly visible:
  - a World Padel Tour court's floor is hue 114, outside the range: no floor at all;
  - Madrid P1's floor is hue 112-113, on the range's edge, and it dims towards the near wall (value 243 at mid
    court, 192 at the wall's middle, under 190 at its corners): the mask's "near half" ends near the service line,
    and the fit settles on a court drawn too short (below).

What this changes:
  1. the floor's hue range is centred on the frame's own floor hue, measured where the main camera shows the near
     half (the lower middle of the frame), with the frozen range's width;
  2. a second near-half mask for a dimmer near half: value at least DIM_VALUE_SHARE of the floor's own median, the
     mask closed by a kernel wider than a painted line (the lines no longer cut it into pieces), its largest
     region only (the far half, lit on such courts, stays a separate region beyond the net's dark band);
  3. a guess from each mask's 4 extreme points, besides the frozen 4-sided simplification (a hull whose near
     corners are cut off is not 4-sided);
  4. every fit it accepts must have EACH painted line on paint (lines_on_paint), not only their pooled median.
  5. a fit carried from the neighbouring sample is kept while it passes; the floor guesses are tried only when it
     does not (fit_frame says why).
The refinement, the plausibility check and the acceptance bound (fit.OK_LINE_ERROR_PX, 4 px) are the frozen fit's
own (fit.refine_starts); check 4 only refuses more.

Why check 4: the pooled median can pass a wrong court. On Madrid the frozen fit's own "0.3 px" fits draw a court
too short: the centre line lies on the real centre line and the far service line on the net's white tape, which
is more than half the points, while the near service line lies 30 px from any paint
(src/demo/qa/n/court/madrid_f450_frozen_fit_full.jpg). On right fits (Rotterdam, WPT, Madrid) every line is within
about 1.6 px.

Tried and dropped: the closed mask read as the near half with the frozen value bound (the closing joined the two
halves on Rotterdam and WPT; a court drawn twice its length at 2.2 to 2.7 px, debug_union_closed.jpg); the closed
hull read as the whole court (the lines-only refinement wandered, try_whole_madrid.jpg).

Assumes the main camera behind one end, high up, with the near half of a single-colour court filling the lower
middle of the frame (LIMITATIONS.md, 2026-12-07, session N). A grey court (no saturated floor) gets no floor guess.
"""

from __future__ import annotations

import cv2
import numpy as np

from padel.court import fit
from padel.court.model import model_lines, sample_segment

# Where the main camera shows the near half's floor, as shares of the frame's height and width: below the net,
# above the near back wall's base, the middle 30% across (inside the near half on the Rotterdam, Kuwait, Madrid and
# WPT frames checked, docs/final_report_N.md).
FLOOR_BOX_ROWS = (0.55, 0.85)
FLOOR_BOX_COLUMNS = (0.35, 0.65)
# The box must be mostly floor (saturated and bright, the frozen mask's S and V bounds) to measure its colour:
# players and painted lines take a few percent of it; a grey court or a close-up leaves far less than half.
MIN_FLOOR_SHARE_IN_BOX = 0.5
# Half the frozen range's width (95 to 112): the learned range is as wide as the frozen one, centred on the floor.
HUE_HALF_WIDTH = 8
OPENCV_MAX_HUE = 179
# The dimmer mask keeps floor pixels down to this share of the floor's median value: Madrid's median is 230 and
# its near corners about 175 (0.75 x 230 = 172); on a court lit only in its near half (Rotterdam) it lets the far
# half in, its guess is wrong, and lines_on_paint refuses it.
DIM_VALUE_SHARE = 0.75
# Wider than a painted line (about 4 to 8 px at 1080p), the line mask's own top-hat size; far narrower than the
# net's dark band between the two halves (about 100 px on Madrid frames).
CLOSE_KERNEL_PX = fit.LINE_TOPHAT_KERNEL_PX
OPEN_KERNEL_PX = 5                  # the frozen mask's speck removal (fit.bright_floor)
# A painted line is checked only where at least this many of its points (one every LINE_SAMPLE_STEP_M, 0.1 m) are
# in the frame: 1 m of line.
MIN_LINE_POINTS = 10


def floor_colour(frame: np.ndarray) -> tuple[int, int] | None:
    """The floor's OpenCV hue (0 to 179) and value (0 to 255): medians of the saturated, bright pixels in the
    frame's lower middle (FLOOR_BOX_*), or None when fewer than MIN_FLOOR_SHARE_IN_BOX of that box are such pixels."""
    h, w = frame.shape[:2]
    box = frame[int(FLOOR_BOX_ROWS[0] * h):int(FLOOR_BOX_ROWS[1] * h),
                int(FLOOR_BOX_COLUMNS[0] * w):int(FLOOR_BOX_COLUMNS[1] * w)]
    hsv = cv2.cvtColor(box, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    floor = hsv[(hsv[:, 1] >= fit.FLOOR_MIN_SATURATION) & (hsv[:, 2] >= fit.FLOOR_MIN_VALUE)]
    if len(floor) < MIN_FLOOR_SHARE_IN_BOX * len(hsv):
        return None
    return int(np.median(floor[:, 0])), int(np.median(floor[:, 2]))


def floor_hue_range(hue: int) -> tuple[int, int]:
    """The learned hue range: HUE_HALF_WIDTH either side of the floor's hue, within OpenCV's 0 to 179. A red floor
    (hue near 0 or 179, where OpenCV's hue wraps) gets a one-sided range: not seen on any court so far."""
    return max(hue - HUE_HALF_WIDTH, 0), min(hue + HUE_HALF_WIDTH, OPENCV_MAX_HUE)


def dim_near_half(frame: np.ndarray, hue: int, value: int) -> np.ndarray | None:
    """Filled convex hull (uint8 0/255) of the largest region of floor-coloured pixels down to DIM_VALUE_SHARE of
    the floor's value, closed by CLOSE_KERNEL_PX; None if that region or its hull is under the frozen minimum
    shares (fit.FLOOR_MIN_COMPONENT_SHARE, fit.NEAR_HALF_MIN_SHARE)."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    low, high = floor_hue_range(hue)
    mask = cv2.inRange(hsv, (low, fit.FLOOR_MIN_SATURATION, int(DIM_VALUE_SHARE * value)), (high, 255, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((OPEN_KERNEL_PX, OPEN_KERNEL_PX), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((CLOSE_KERNEL_PX, CLOSE_KERNEL_PX), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return None
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[largest, cv2.CC_STAT_AREA] < fit.FLOOR_MIN_COMPONENT_SHARE * mask.size:
        return None
    hull = np.zeros_like(mask)
    cv2.fillConvexPoly(hull, cv2.convexHull(cv2.findNonZero((labels == largest).astype(np.uint8))), 255)
    return hull if cv2.countNonZero(hull) >= fit.NEAR_HALF_MIN_SHARE * mask.size else None


def near_half_masks(frame: np.ndarray) -> list[np.ndarray | None]:
    """The candidate near-half masks: the frozen rule at the floor's own hue, then the dimmer mask; [None] (no
    floor guess, no outline term) when the floor has no measurable colour."""
    colour = floor_colour(frame)
    if colour is None:
        return [None]
    return [fit.near_half_mask(frame, floor_hue_range(colour[0])), dim_near_half(frame, *colour)]


def extreme_corner_guess(near_half: np.ndarray) -> np.ndarray:
    """First-guess H (image px -> court m) from the near-half mask's 4 extreme points: near-left is the lowest
    x - y, near-right the highest x + y, far-right the highest x - y, far-left the lowest x + y (y down)."""
    points = cv2.findNonZero(near_half).reshape(-1, 2).astype(np.float32)
    total, difference = points.sum(axis=1), points[:, 0] - points[:, 1]
    corners = np.array([points[difference.argmin()], points[total.argmax()], points[difference.argmax()],
                        points[total.argmin()]], dtype=np.float32)
    return cv2.getPerspectiveTransform(corners, fit.NEAR_HALF_CORNERS_M)


def lines_on_paint(frame: np.ndarray, H: np.ndarray) -> bool:
    """Is each painted line, where at least MIN_LINE_POINTS of its points are in the frame, within the frozen bound
    (median distance under fit.OK_LINE_ERROR_PX to the line mask, inside the fit's court band)?"""
    distance = fit.distance_to(cv2.bitwise_and(fit.line_mask(frame), fit.court_band(H, frame.shape)))
    for start, end in model_lines(painted_only=True).values():
        points = fit.court_to_image(H, sample_segment(start, end, fit.LINE_SAMPLE_STEP_M))
        points = points[fit.visible(points, frame.shape)]
        if len(points) >= MIN_LINE_POINTS and np.median(fit.sample_distance(distance, points)) >= fit.OK_LINE_ERROR_PX:
            return False
    return True


def floor_guesses(near_half: np.ndarray | None) -> list[np.ndarray]:
    """First-guess H's from one near-half mask: the frozen 4-sided simplification (if the hull has 4 sides) and
    the 4 extreme points; none for no mask."""
    if near_half is None:
        return []
    frozen = fit.guess_from_near_half(near_half)
    return ([] if frozen is None else [frozen]) + [extreme_corner_guess(near_half)]


def passes(frame: np.ndarray, H: np.ndarray | None, error: float) -> bool:
    """Within the frozen bound, with every painted line on paint."""
    return H is not None and error < fit.OK_LINE_ERROR_PX and lines_on_paint(frame, H)


def fit_frame(frame: np.ndarray, starts: list[np.ndarray]) -> tuple[np.ndarray | None, float, int]:
    """The frozen steps (fit.refine_starts) with this module's masks. The given starts (the neighbouring sample's
    fit, the references) come first, refined with each candidate mask's outline: the first fit that passes is kept,
    so a tracked court is not swapped for a floor guess that only costs less (on Madrid such a guess drew the court
    squeezed between the near service line and the net tape, every line on paint). Only when none passes are the
    floor guesses tried, the lowest-error one that passes kept. Returns (H image px -> court m, line error px,
    index: < len(starts) for a given start, len(starts) for a floor guess), or (None, inf, -1)."""
    masks = near_half_masks(frame)
    for near_half in masks if starts else []:
        H, error, won = fit.refine_starts(frame, starts, near_half)
        if passes(frame, H, error):
            return H, error, won
    best = (None, float("inf"), -1)
    for near_half in masks:
        H, error, _ = fit.refine_starts(frame, floor_guesses(near_half), near_half)
        if passes(frame, H, error) and error < best[1]:
            best = (H, error, len(starts))
    return best
