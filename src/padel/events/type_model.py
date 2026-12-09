"""The learned type step: which surface a contact candidate touched, learned from reviewed DEV rallies only.

The review gives the true type of every confirmed dev contact, so besides
"real or false" (padel.events.contact_model) a small model can learn
corrections to the type the rules and the flight gave. It is a strongly
regularised multinomial logistic regression on the dev candidates matched to
a labelled contact (within the scorer's 3 frames), with the label's type as
the target. Its inputs (type_features):
- the contact model's features (padel.events.contact_model.FEATURE_NAMES);
- the pipeline's type (rules, flight, rally structure), one-hot, so it
  learns corrections to it;
- the flight fit's type weights, grouped as floor, wall, net and free (air);
- the court position of the ball's floor point, and its distance to each
  wall and to the net (capped: a ball in the air maps far off the court).

Rules fixed before any dev number was seen (session E's brief):
- a type with fewer than MIN_EXAMPLES dev examples is left out: the model
  never predicts it, and a candidate the pipeline typed so keeps that type
  (the pipeline's "other", "could not place it", is not a surface: the
  step may type it);
- the model changes only a candidate's type, never whether it is a
  contact, and never a contact a physical rule retyped (a frame of a kept
  hit or bounce);
- it is used only if, by leave-one-rally-out cross-validation on dev, its
  macro-F1 over floor, glass, mesh, net and racket beats the pipeline's
  types by at least MIN_MACRO_F1_GAIN and its floor F1 is no lower.
"""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.preprocessing import StandardScaler

from padel.events.contact_model import FEATURE_NAMES, feature_vector
from padel.events.physical_rules import PLACED_KEYS

TYPES = ("floor", "glass", "mesh", "net", "racket", "player", "other")
SCORED_TYPES = ("floor", "glass", "mesh", "net", "racket")      # the decision rule's macro-F1
MIN_EXAMPLES = 5
MIN_MACRO_F1_GAIN = 0.05
# Strong regularisation (sklearn's default is 1.0): a few hundred dev
# candidates over several types, from one match.
C_REGULARISATION = 0.1
SEED = 0
FLIGHT_GROUPS = {"floor": ("floor",), "wall": ("near_back", "far_back", "left", "right"), "net": ("net",),
                 "free": ("free",)}
COURT_X_RANGE, COURT_Y_RANGE = (-2.0, 12.0), (-2.0, 22.0)    # a floor point is clipped to the court plus 2 m
DISTANCE_CAP_M = 5.0                                          # as the contact model's wall_distance_m
SOURCE = "learned"


def flight_weights(c: dict) -> list[float]:
    """The flight fit's type weights summed per group (FLIGHT_GROUPS order); zeros without a fit."""
    weights = (c.get("flight") or {}).get("weights") or {}
    return [sum(weights.get(kind, 0.0) for kind in kinds) for kinds in FLIGHT_GROUPS.values()]


def position_features(c: dict) -> list[float]:
    """The floor point (m, clipped) and its distances to the left, right, near and far walls and the net (capped)."""
    x = float(np.clip(c["ground_m"][0], *COURT_X_RANGE))
    y = float(np.clip(c["ground_m"][1], *COURT_Y_RANGE))
    distances = (abs(x), abs(10.0 - x), abs(y), abs(20.0 - y), abs(y - 10.0))
    return [x, y, *(min(d, DISTANCE_CAP_M) for d in distances)]


def type_features(c: dict) -> np.ndarray:
    """One candidate's inputs (see the module docstring), as one vector."""
    one_hot = [float(c["type"] == t) for t in TYPES]
    return np.concatenate([feature_vector(c), one_hot, flight_weights(c), position_features(c)])


def feature_names() -> list[str]:
    """Names of type_features' entries, in order (stored with the model)."""
    return [*FEATURE_NAMES, *(f"type_{t}" for t in TYPES), *(f"flight_{g}" for g in FLIGHT_GROUPS),
            "floor_x_m", "floor_y_m", "to_left_m", "to_right_m", "to_near_back_m", "to_far_back_m", "to_net_m"]


def learnable(c: dict, classes: list[str]) -> bool:
    """May the step retype this candidate? Not if a physical rule retyped it, nor if the pipeline gave it a
    surface the step left out (that surface keeps its rule). "other" is the rules' "could not place it",
    not a surface, so the step may type it (C4 found far bounces among the "other" candidates)."""
    return not c.get("physical_rule") and (c["type"] in classes or c["type"] == "other")


def fit(rows: list[dict], targets: list[str]) -> dict:
    """Fit the regression on candidates and their labelled types; returns the plain-number model."""
    X = np.vstack([type_features(c) for c in rows])
    scaler = StandardScaler().fit(X)
    model = LogisticRegression(C=C_REGULARISATION, max_iter=5000, random_state=SEED)
    model.fit(scaler.transform(X), targets)
    return {"classes": [str(k) for k in model.classes_], "features": feature_names(),
            "mean": scaler.mean_.tolist(), "scale": [float(s) if s > 0 else 1.0 for s in scaler.scale_],
            "weights": model.coef_.tolist(), "intercept": model.intercept_.tolist()}


def predict_type(model: dict, c: dict) -> str:
    """The learned type of one candidate the step may retype (learnable)."""
    x = (type_features(c) - np.array(model["mean"])) / np.array(model["scale"])
    scores = np.array(model["weights"]) @ x + np.array(model["intercept"])
    if len(model["classes"]) == 2:          # sklearn stores one row for two classes: its score is for the second
        return model["classes"][int(scores[0] > 0)]
    return model["classes"][int(np.argmax(scores))]


def learned_classes(targets: list[str]) -> list[str]:
    """Label types with at least MIN_EXAMPLES dev examples, in TYPES order."""
    return [t for t in TYPES if targets.count(t) >= MIN_EXAMPLES]


def out_of_fold_types(rows: list[dict], targets: list[str], groups: list[str], classes: list[str]) -> list[str]:
    """Leave-one-rally-out predictions: each rally's candidates typed by a model fitted on the other rallies.

    A candidate the step may not retype keeps the pipeline's type; so does a
    whole rally whose training rallies hold fewer than two classes.
    """
    predicted = [c["type"] for c in rows]
    for held_out in sorted(set(groups)):
        train = [i for i, g in enumerate(groups) if g != held_out and learnable(rows[i], classes)
                 and targets[i] in classes]
        if len({targets[i] for i in train}) < 2:
            continue
        model = fit([rows[i] for i in train], [targets[i] for i in train])
        for i, g in enumerate(groups):
            if g == held_out and learnable(rows[i], classes):
                predicted[i] = predict_type(model, rows[i])
    return predicted


def f1_scores(truth: list[str], predicted: list[str]) -> dict:
    """Macro-F1 over the SCORED_TYPES present in the labels, and the floor F1 (0 when floor is absent)."""
    present = [t for t in SCORED_TYPES if t in truth]
    macro = f1_score(truth, predicted, labels=present, average="macro", zero_division=0) if present else 0.0
    floor = f1_score(truth, predicted, labels=["floor"], average="macro", zero_division=0) if "floor" in truth else 0.0
    return {"macro_f1": round(float(macro), 4), "floor_f1": round(float(floor), 4), "types_scored": present}


def decide(rules: dict, learned: dict) -> bool:
    """The fixed rule: learned macro-F1 at least MIN_MACRO_F1_GAIN higher, and floor F1 no lower."""
    return learned["macro_f1"] >= rules["macro_f1"] + MIN_MACRO_F1_GAIN and learned["floor_f1"] >= rules["floor_f1"]


def train_type_model(rows: list[dict], targets: list[str], groups: list[str]) -> dict:
    """Cross-validate by rally, decide, and fit on every dev row; returns the model with its evidence.

    rows: dev candidates matched to labelled contacts; targets: the labels'
    types; groups: each row's rally id. The returned dict has "used" (the
    decision), "cv" (both scores, counts per type, the left-out types) and,
    when at least two types can be learned, the fitted model.
    """
    classes = learned_classes(targets)
    counts = {t: targets.count(t) for t in TYPES if t in targets}
    oof = out_of_fold_types(rows, targets, groups, classes)
    rules, learned = f1_scores(targets, [c["type"] for c in rows]), f1_scores(targets, oof)
    cv = {"rallies": len(set(groups)), "candidates": len(rows), "label_counts": counts, "learned_types": classes,
          "left_out_types": [t for t in counts if t not in classes], "rules": rules, "learned": learned,
          "rule": f"learned macro-F1 >= rules + {MIN_MACRO_F1_GAIN} and learned floor F1 >= rules'"}
    train = [i for i, c in enumerate(rows) if learnable(c, classes) and targets[i] in classes]
    if len({targets[i] for i in train}) < 2:
        return {"used": False, "cv": cv, "note": "fewer than two types with enough dev examples"}
    model = fit([rows[i] for i in train], [targets[i] for i in train])
    return {"used": decide(rules, learned), "cv": cv, **model}


def apply_type_model(model: dict | None, contacts: list[dict]) -> int:
    """Retype a shot's candidates by the learned step, in place, if the model is used; returns how many changed.

    A changed contact records its old type and source (`type_before_learned`)
    and loses any floor or 3D point from its old type (as a physical rule's
    retype does).
    """
    if not model or not model.get("used"):
        return 0
    if model["features"] != feature_names():
        raise ValueError("src/configs/calibration.yaml's type model was trained on other features; retrain it")
    changed = 0
    for c in contacts:
        if not learnable(c, model["classes"]):
            continue
        new = predict_type(model, c)
        if new != c["type"]:
            c["type_before_learned"] = {"type": c["type"], "source": c.get("type_source")}
            for key in PLACED_KEYS:
                c.pop(key, None)
            c.update(type=new, type_source=SOURCE)
            changed += 1
    return changed
