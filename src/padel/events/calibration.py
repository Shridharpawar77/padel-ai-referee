"""Calibrate confidences on dev labels only, and measure the cost of abstaining.

- Position calls (in/out, service box): one multiplier on the position
  sigma, fitted by log loss. Too small a sigma gives overconfident calls near
  the lines; too large a sigma abstains on easy ones.
- Detector scores (ball, bounce): Platt scaling, p = sigmoid(a * score + b).
- Risk-coverage: for each abstain threshold, the share of calls made and
  the error rate among them.

Every fit takes the frames its data came from and refuses any that is not
dev (CLAUDE.md: eval is never used for calibration).
"""

from __future__ import annotations

import math

import numpy as np

from padel.events.in_out import p_inside
from padel.splits import split_for_frame

SIGMA_MULTIPLIER_GRID = np.geomspace(0.1, 10.0, 401)   # 1.2% steps from 0.1x to 10x
PROBABILITY_FLOOR = 1e-6                               # keeps log(0) out of the log loss
NEWTON_STEPS = 50
NEWTON_TOLERANCE = 1e-10


def require_dev(frames: list[int]) -> None:
    """Refuse calibration data from any frame outside the dev split."""
    outside = sorted({frame for frame in frames if split_for_frame(frame) != "dev"})
    if outside:
        raise ValueError(f"calibration may only use dev frames; got non-dev frames {outside[:5]}...")


def log_loss(p: np.ndarray, outcomes: np.ndarray) -> float:
    """Mean negative log likelihood of 0/1 outcomes under probabilities p."""
    p = np.clip(p, PROBABILITY_FLOOR, 1 - PROBABILITY_FLOOR)
    return float(-np.mean(outcomes * np.log(p) + (1 - outcomes) * np.log(1 - p)))


def fit_sigma_multiplier(frames: list[int], points_m: list, sigmas_m: list, rects: list,
                         inside: list[bool]) -> float:
    """The sigma multiplier k that minimises log loss of P(inside) on labelled dev bounces.

    points_m, sigmas_m: predicted court points and their uncorrected sigmas (m);
    rects: the rectangle each call is about; inside: the hand label (True = in).
    A grid search: one parameter, and the loss is cheap.
    """
    require_dev(frames)
    outcomes = np.array(inside, dtype=float)

    def loss(k: float) -> float:
        p = np.array([p_inside(point, (k * s[0], k * s[1]), rect)
                      for point, s, rect in zip(points_m, sigmas_m, rects)])
        return log_loss(p, outcomes)
    return float(min(SIGMA_MULTIPLIER_GRID, key=loss))


def platt_targets(outcomes: np.ndarray) -> np.ndarray:
    """Platt's smoothed targets, so a perfectly separable dev set does not give infinite slopes."""
    positives, negatives = outcomes.sum(), len(outcomes) - outcomes.sum()
    return np.where(outcomes == 1, (positives + 1) / (positives + 2), 1 / (negatives + 2))


def fit_platt(frames: list[int], scores: list[float], correct: list[bool]) -> tuple[float, float]:
    """(a, b) with P(correct) = sigmoid(a * score + b), by Newton's method on dev data."""
    require_dev(frames)
    x, t = np.array(scores, dtype=float), platt_targets(np.array(correct, dtype=float))
    design = np.column_stack([x, np.ones_like(x)])
    params = np.zeros(2)
    for _ in range(NEWTON_STEPS):
        p = 1 / (1 + np.exp(-design @ params))
        gradient = design.T @ (p - t)
        hessian = design.T @ (design * (p * (1 - p))[:, None]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(hessian, gradient)
        params -= step
        if np.abs(step).max() < NEWTON_TOLERANCE:
            break
    return float(params[0]), float(params[1])


def platt_probability(score: float, a: float, b: float) -> float:
    """Calibrated probability of a detector score."""
    return 1 / (1 + math.exp(-(a * score + b)))


def risk_coverage(confidences: list[float], correct: list[bool]) -> list[dict]:
    """For each distinct confidence used as the abstain threshold: coverage and risk.

    coverage = share of calls made (confidence >= threshold);
    risk = share of those calls that are wrong.
    """
    pairs = sorted(zip(confidences, correct), reverse=True)
    curve, wrong = [], 0
    for made, (confidence, is_right) in enumerate(pairs, start=1):
        wrong += not is_right
        if made == len(pairs) or pairs[made][0] != confidence:
            curve.append({"threshold": confidence, "coverage": made / len(pairs), "risk": wrong / made})
    return curve
