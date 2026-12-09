"""One ball position per frame from the ball model's top-3 heatmap peaks.

Three steps, per shot:
1. Viterbi over each frame's candidates plus a "no ball" state. A path
   scores each chosen candidate by its heatmap score, pays a fixed price to
   switch between "ball" and "no ball", and may not jump further between
   consecutive frames than the ball can fly in one frame.
2. Runs of detected frames shorter than MIN_RUN_FRAMES are dropped: a real
   ball is seen for longer than that, a flicker on a head or a shoe is not.
3. Gaps of up to MAX_GAP_FRAMES between surviving runs are filled by linear
   interpolation (source "interpolated"), if the jump across the gap is
   still physically possible.

Positions are source pixels (1920x1080); frames are 0-based source frames.
"""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np

from padel.court.model import apply_homography

# Physical limit on the ball's image step. A padel smash tops out at about
# 35 m/s, which at 29.97 fps is about 1.2 m between consecutive frames.
MAX_BALL_SPEED_MPS = 35.0
# The largest image scale on the court floor is across the near baseline
# (about 142 px per metre on the Rotterdam main camera; 71 px/m at the far
# baseline). A ball in the air near the camera is somewhat closer to it than
# the near baseline is, and peak positions jitter by a few pixels, so the
# limit gets a 25% margin. One limit per shot, taken at the largest scale,
# never cuts a real fast ball; it is loose on the far side, where the
# heatmap scores have to do the work.
STEP_MARGIN = 1.25
NEAR_BASELINE_M = ((0.0, 0.0), (10.0, 0.0))     # court x 0 to 10 at y = 0, metres

# Viterbi costs (negative log-likelihood style, lower is better).
# A candidate costs -log(score / NO_BALL_SCORE): peaks above 0.15 make a path
# cheaper, weaker ones are only kept when they bridge a stronger track.
# Session A saw clearly visible balls at WASB scores of 0.8 to 0.9, and
# heads, feet and blur at 0.05 to 0.3. Chosen on dev shots without labels:
# against 0.2 it halved the strong rank-1 peaks (score >= 0.5) the track left
# out (41 to 21 of 3,959 dev frames) and had fewer stationary runs (3 to 2);
# 0.1 let more stationary runs in (11). See docs/decisions.md.
NO_BALL_SCORE = 0.15
# Price of starting or ending a "ball" stretch. With 1.0, an isolated peak
# needs a score above 0.15 * e^2 = 1.1 (impossible) to be picked on its own,
# and two weak frames are not worth bridging when a gap can be interpolated.
SWITCH_COST = 1.0
# Within the limit, a jump of the full limit costs this much (quadratic in
# distance). Small: it only breaks ties between nearby candidates.
MOTION_WEIGHT = 1.0

MIN_RUN_FRAMES = 3      # plan: drop isolated runs shorter than 3 frames
MAX_GAP_FRAMES = 5      # plan: fill gaps of up to 5 frames (0.17 s) by interpolation

# Still false points (session C4). The model fires on things that do not fly:
# a ball in a hand, a logo, a racket at rest, a spot on the net tape.
# 1. A fixed spot: peaks within FIXED_SPOT_PX of each other in at least
#    FIXED_SPOT_FRAMES frames of a shot. A flying ball crosses a 4 px spot in
#    a frame or two; dev shot 32 had a peak at (1121, 147) in 19 frames.
FIXED_SPOT_PX = 4.0
FIXED_SPOT_FRAMES = 10
# 2. An isolated still run: at least STILL_MIN_FRAMES detections, each step
#    at most STILL_STEP_PX, with no ball in the frame before and after. A
#    real ball is nearly still in the image only at the top of a lob or when
#    it flies along the camera's line of sight, and then it slows into the
#    spot and out of it (dev shot 32 at the far glass, frames 9759-9764;
#    shot 80 at a lob's top, 24734-24740); it does not appear still from
#    nowhere and vanish while still (dev shot 32, frames 9875-9878 and
#    9882-9884, beside a player while the ball was mid-court). Runs next to
#    a jump were tried and dropped: a slow real ball between two false
#    points (shot 32, frames 9783-9788) and a serve's ball rising beside the
#    server before the hit (shot 11, frames 1974-1981) were removed. Held
#    objects jitter by up to about 8 px per frame (shot 32, frame 9875 to
#    9876), so the step bar sits just above that.
STILL_STEP_PX = 9.0
STILL_MIN_FRAMES = 3
MAX_STILL_PASSES = 3    # the Viterbi is re-run without the still points this many times at most

DETECTED, INTERPOLATED = "detected", "interpolated"


def max_step_px(homography: np.ndarray, fps: Fraction) -> float:
    """Largest believable ball step between consecutive frames, in pixels.

    homography maps image px to court m; its inverse puts the near baseline
    in the image, where the court's pixels per metre are largest.
    """
    ends_px = apply_homography(np.linalg.inv(homography), np.array(NEAR_BASELINE_M))
    px_per_m = float(np.linalg.norm(ends_px[1] - ends_px[0])) / (NEAR_BASELINE_M[1][0] - NEAR_BASELINE_M[0][0])
    return MAX_BALL_SPEED_MPS / float(fps) * px_per_m * STEP_MARGIN


def emission_cost(score: float) -> float:
    """Cost of choosing a candidate with this heatmap score (negative when score > NO_BALL_SCORE)."""
    return -math.log(score / NO_BALL_SCORE)


def step_cost(a: tuple[float, float], b: tuple[float, float], limit_px: float) -> float:
    """Cost of moving the ball from a to b (px) in one frame; infinite beyond the physical limit."""
    distance = math.hypot(b[0] - a[0], b[1] - a[1])
    return math.inf if distance > limit_px else MOTION_WEIGHT * (distance / limit_px) ** 2


def transition_costs(previous: list, current: list, limit_px: float) -> np.ndarray:
    """(len(previous) + 1) x (len(current) + 1) costs; the last row and column are "no ball"."""
    costs = np.full((len(previous) + 1, len(current) + 1), SWITCH_COST)
    costs[-1, -1] = 0.0
    for i, a in enumerate(previous):
        for j, b in enumerate(current):
            costs[i, j] = step_cost(a[:2], b[:2], limit_px)
    return costs


def no_ball_cost(frame: int, pinned: frozenset) -> float:
    """Cost of the "no ball" state in a frame: 0, or infinite in a pinned frame (a candidate must be chosen)."""
    return math.inf if frame in pinned else 0.0


def viterbi(frames: list[int], candidates: dict[int, list], limit_px: float,
            pinned: frozenset = frozenset()) -> dict[int, int | None]:
    """Best candidate index per frame (None = no ball), over consecutive frames.

    candidates: {frame: [(x, y, score), ...]}; frames: every frame of the shot, in order.
    pinned: frames where "no ball" is not allowed. The default pipeline pins none; version 1.4's gap fill
    (padel.ball.gap_fill) pins a gap's ends to the track points around it.
    """
    previous = candidates.get(frames[0], [])
    total = np.array([emission_cost(c[2]) for c in previous] + [no_ball_cost(frames[0], pinned)])
    back = []
    for frame in frames[1:]:
        current = candidates.get(frame, [])
        step = total[:, None] + transition_costs(previous, current, limit_px)
        emissions = np.array([emission_cost(c[2]) for c in current] + [no_ball_cost(frame, pinned)])
        back.append(step.argmin(axis=0))
        total = step.min(axis=0) + emissions
        previous = current
    state = int(total.argmin())
    path = [state]
    for pointers in reversed(back):
        state = int(pointers[state])
        path.append(state)
    path.reverse()
    return {frame: (s if s < len(candidates.get(frame, [])) else None) for frame, s in zip(frames, path)}


def runs(visible: np.ndarray) -> list[tuple[int, int]]:
    """(start, end) index spans, end exclusive, of consecutive True values."""
    edges = np.diff(np.concatenate([[0], visible.astype(int), [0]]))
    return list(zip(np.nonzero(edges == 1)[0].tolist(), np.nonzero(edges == -1)[0].tolist()))


def drop_short_runs(xy: np.ndarray, min_frames: int = MIN_RUN_FRAMES) -> np.ndarray:
    """Copy of xy (N, 2; NaN = no ball) with runs shorter than min_frames set to NaN."""
    xy = xy.copy()
    for start, end in runs(~np.isnan(xy[:, 0])):
        if end - start < min_frames:
            xy[start:end] = np.nan
    return xy


def fill_gaps(xy: np.ndarray, limit_px: float, max_gap: int = MAX_GAP_FRAMES) -> np.ndarray:
    """Boolean mask of frames filled in place by linear interpolation across short, possible gaps.

    A gap is filled when it has a ball on both sides, is at most max_gap
    frames long, and the jump across it is within limit_px per frame.
    """
    filled = np.zeros(len(xy), dtype=bool)
    for start, end in runs(np.isnan(xy[:, 0])):
        if start == 0 or end == len(xy) or end - start > max_gap:
            continue
        before, after = xy[start - 1], xy[end]
        steps = end - start + 1
        if np.linalg.norm(after - before) > steps * limit_px:
            continue
        t = (np.arange(1, steps) / steps)[:, None]
        xy[start:end] = before + t * (after - before)
        filled[start:end] = True
    return filled


def fixed_spot_peaks(candidates: dict[int, list]) -> set[tuple[int, int]]:
    """(frame, peak index) of every peak at a fixed spot: peaks within FIXED_SPOT_PX in FIXED_SPOT_FRAMES frames."""
    peaks = [(frame, k, x, y) for frame, found in candidates.items() for k, (x, y, _) in enumerate(found)]
    if not peaks:
        return set()
    points = np.array([(x, y) for _, _, x, y in peaks])
    frames = np.array([frame for frame, _, _, _ in peaks])
    fixed = set()
    for (frame, k, x, y) in peaks:
        near = np.hypot(points[:, 0] - x, points[:, 1] - y) <= FIXED_SPOT_PX
        if len(np.unique(frames[near])) >= FIXED_SPOT_FRAMES:
            fixed.add((frame, k))
    return fixed


def still_runs(xy: np.ndarray) -> list[tuple[int, int]]:
    """(start, end exclusive) index spans of isolated still runs: a whole run of detections, between frames
    with no ball, at least STILL_MIN_FRAMES long, every step at most STILL_STEP_PX."""
    found = []
    for start, end in runs(~np.isnan(xy[:, 0])):
        steps = np.linalg.norm(np.diff(xy[start:end], axis=0), axis=1)
        if end - start >= STILL_MIN_FRAMES and np.all(steps <= STILL_STEP_PX):
            found.append((start, end))
    return found


def choose_points(frames: list[int], candidates: dict[int, list], limit_px: float) -> tuple[np.ndarray, list]:
    """The Viterbi's points (N, 2; NaN = no ball) and scores, with still false points removed and the
    Viterbi re-run without them (fixed spots first, then still runs, up to MAX_STILL_PASSES times)."""
    drop = fixed_spot_peaks(candidates)
    for _ in range(MAX_STILL_PASSES + 1):
        kept = {f: [c for k, c in enumerate(found) if (f, k) not in drop] for f, found in candidates.items()}
        choice = viterbi(frames, kept, limit_px)
        xy, scores = np.full((len(frames), 2), np.nan), [None] * len(frames)
        for i, frame in enumerate(frames):
            if choice[frame] is not None:
                x, y, score = kept[frame][choice[frame]]
                xy[i], scores[i] = (x, y), score
        still = still_runs(xy)
        if not still:
            break
        for start, end in still:
            for i in range(start, end):
                drop.add((frames[i], candidates[frames[i]].index(kept[frames[i]][choice[frames[i]]])))
    return xy, scores


def build_track(start_frame: int, end_frame: int, candidates: dict[int, list], limit_px: float) -> list[dict]:
    """One row per frame of [start_frame, end_frame): frame, visible, x, y, score, source.

    score is the chosen peak's heatmap score; None for interpolated and empty frames.
    """
    frames = list(range(start_frame, end_frame))
    xy, scores = choose_points(frames, candidates, limit_px)
    xy = drop_short_runs(xy)
    interpolated = fill_gaps(xy, limit_px)
    rows = []
    for i, frame in enumerate(frames):
        visible = not np.isnan(xy[i, 0])
        source = (INTERPOLATED if interpolated[i] else DETECTED) if visible else ""
        rows.append({"frame": frame, "visible": int(visible),
                     "x": round(float(xy[i, 0]), 2) if visible else None,
                     "y": round(float(xy[i, 1]), 2) if visible else None,
                     "score": scores[i] if source == DETECTED else None, "source": source})
    return rows
