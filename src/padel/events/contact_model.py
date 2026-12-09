"""The learned step for contacts: P(a candidate is a real contact), trained on reviewed dev rallies only.

Logistic regression on the candidate features (FEATURE_NAMES), then Platt
scaling of its out-of-fold scores, so the probability is calibrated on data
the regression did not fit. Before it is trained, every candidate gets
UNTRAINED_P: we have no basis for any other number.

The model is stored as plain numbers (scaler, weights, Platt a and b) in
src/configs/calibration.yaml, so applying it needs no pickle and no sklearn.
"""

from __future__ import annotations

import math

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.preprocessing import StandardScaler

from padel.evaluation.events import match_contacts
from padel.events.calibration import fit_platt, platt_probability, require_dev

# Before training, a candidate is a coin flip: honest, and it makes every call
# that rests on a contact abstain (0.5 is far below the 0.9 bar).
UNTRAINED_P = 0.5
SEED = 0
C_REGULARISATION = 1.0      # sklearn's default; too few reviewed rallies to tune it as well
MAX_FOLDS = 5
MIN_PER_CLASS = 3           # below this many real or false candidates, there is nothing to learn from
CAPS = {"wrist_reach": 3.0, "box_reach": 3.0, "frames_to_next_detection": 10.0, "wall_distance_m": 5.0,
        "wrist_swing": 0.5}
# A missing value usually takes its cap ("far from anything"); a missing swing
# means no wrist was seen moving, so it takes 0 instead.
MISSING = {"wrist_swing": 0.0}

# wrist_swing (session C3): the nearest player's fastest wrist speed over +-3
# frames, in box heights per frame (a swing is fast). flight_good: a joint
# flight fit explains the frames around the candidate with a clear type.
FEATURE_NAMES = ("turn_deg", "down_up_flip", "upward_kick", "x_flip", "log2_speed_ratio", "speed_before_px", "speed_after_px",
                 "wrist_reach", "box_reach", "inside_box", "at_feet", "wall_distance_m", "near_wall", "net_hit", "interpolated",
                 "frames_to_next_detection", "strength", "wrist_swing", "flight_good")


def feature_vector(c: dict) -> np.ndarray:
    """The candidate's features in FEATURE_NAMES order; missing values take their cap (far from anything)."""
    values = []
    for name in FEATURE_NAMES:
        if name == "log2_speed_ratio":
            values.append(math.log2(c["speed_ratio"]))
        elif name == "flight_good":
            values.append(float(bool(c.get("flight") and c["flight"].get("good"))))
        elif name in CAPS:
            value = c.get(name)
            missing = MISSING.get(name, CAPS[name])
            values.append(missing if value is None else max(-CAPS[name], min(CAPS[name], float(value))))
        else:
            values.append(float(c[name]))
    return np.array(values, dtype=float)


def match_to_labels(candidates: list[dict], labelled_frames: list[int]) -> list[bool]:
    """True for each candidate matched to a labelled contact (Hungarian, within the scorer's tolerance)."""
    pairs = match_contacts(labelled_frames, [c["frame"] for c in candidates])
    matched = {j for _, j in pairs}
    return [j in matched for j in range(len(candidates))]


def train_contact_model(candidates: list[dict], is_real: list[bool]) -> dict:
    """Fit the regression and its Platt scaling on dev candidates; returns the plain-number model.

    Raises ValueError if any candidate is not from a dev frame, or if there
    are fewer than MIN_PER_CLASS real or false candidates.
    """
    frames = [c["frame"] for c in candidates]
    require_dev(frames)
    y = np.array(is_real, dtype=int)
    if min(y.sum(), len(y) - y.sum()) < MIN_PER_CLASS:
        raise ValueError(f"need at least {MIN_PER_CLASS} real and false candidates, got {y.sum()} and {len(y) - y.sum()}")
    X = np.vstack([feature_vector(c) for c in candidates])
    scaler = StandardScaler().fit(X)
    model = LogisticRegression(C=C_REGULARISATION, max_iter=5000, random_state=SEED)
    folds = StratifiedKFold(n_splits=min(MAX_FOLDS, int(min(y.sum(), len(y) - y.sum()))), shuffle=True,
                            random_state=SEED)
    scores = cross_val_predict(model, scaler.transform(X), y, cv=folds, method="decision_function")
    a, b = fit_platt(frames, scores.tolist(), y.astype(bool).tolist())
    model.fit(scaler.transform(X), y)
    return {"features": list(FEATURE_NAMES), "mean": scaler.mean_.tolist(), "scale": scaler.scale_.tolist(),
            "weights": model.coef_[0].tolist(), "intercept": float(model.intercept_[0]),
            "platt_a": a, "platt_b": b, "trained_on": {"candidates": len(y), "real": int(y.sum())}}


def contact_probability(model: dict | None, candidate: dict) -> float:
    """Calibrated P(real contact); UNTRAINED_P when there is no trained model yet."""
    if model is None:
        return UNTRAINED_P
    if tuple(model["features"]) != FEATURE_NAMES:
        raise ValueError("src/configs/calibration.yaml's contact model was trained on other features; retrain it")
    x = (feature_vector(candidate) - np.array(model["mean"])) / np.array(model["scale"])
    score = float(x @ np.array(model["weights"]) + model["intercept"])
    return platt_probability(score, model["platt_a"], model["platt_b"])
