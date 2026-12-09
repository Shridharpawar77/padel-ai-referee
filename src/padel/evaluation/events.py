"""Score predicted rally logs against hand-labelled rallies (docs/labels/{split}/rallies.json).

- Rallies are paired by frame overlap; start and end errors are measured on
  pairs (a start that is not a serve, or an end cut off by the edit, is not).
- Contacts are matched inside each labelled rally with the Hungarian
  algorithm on frame difference, at most CONTACT_TOLERANCE_FRAMES apart,
  whatever their surface. Precision, recall and F1 are then per surface
  (a match counts for a surface only if both agree), with a confusion
  matrix of matched pairs. Predicted contacts outside every labelled rally
  are not scored: nobody labelled what happened there.
- Calls are scored on calls made (accuracy), with the abstain rate beside
  it, and "forced" accuracy if every abstention had to answer by its p.
- Calibration: ECE over 10 confidence bins, Brier score, reliability bins.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from scipy.optimize import linear_sum_assignment

from padel.io.event_log import ABSTAIN, SURFACES, RallyLog
from padel.io.labels import SERVE_CHECKS

# A contact predicted within 3 frames (0.1 s) of the labelled one is the same
# contact: the label itself can be a frame off (the contact falls between frames),
# and a bounce seen through motion blur another frame or two.
CONTACT_TOLERANCE_FRAMES = 3
ECE_BINS = 10
NO_MATCH_COST = 1e6
# The reviewer typed O ("other") when they could not tell what a contact was,
# for example a ball in the air that only looks like it is on the floor from
# this camera (session E's brief). Such a label is unsure: it, and the
# prediction matched to it, are left out of every score.
UNSURE_TYPE = "other"
ADDED_SOURCE = "added"        # a contact the reviewer added by hand (docs/labels/SCHEMA.md)


# ------------------------------------------------------------------ rallies

def overlap(a: tuple[int, int], b: tuple[int, int]) -> int:
    """Frames shared by two end-exclusive spans."""
    return max(0, min(a[1], b[1]) - max(a[0], b[0]))


def match_rallies(labelled: list[dict], predicted: list[RallyLog]) -> list[tuple[dict, RallyLog]]:
    """Pair each labelled rally with the unused predicted rally that overlaps it most."""
    pairs, used = [], set()
    for rally in labelled:
        span = (rally["start_frame"], rally["end_frame"])
        candidates = [(overlap(span, (p.start_frame, p.end_frame)), i) for i, p in enumerate(predicted) if i not in used]
        best = max(candidates, default=(0, None))
        if best[0] > 0:
            used.add(best[1])
            pairs.append((rally, predicted[best[1]]))
    return pairs


def segmentation_scores(pairs: list[tuple[dict, RallyLog]], labelled: list[dict]) -> dict:
    """Start and end frame errors on paired rallies, and how many labelled rallies found no partner."""
    starts = [abs(p.start_frame - r["start_frame"]) for r, p in pairs if not r["starts_mid_rally"]]
    ends = [abs(p.end_frame - r["end_frame"]) for r, p in pairs if not r["cut_before_end"]]
    return {"labelled_rallies": len(labelled), "matched": len(pairs), "missed": len(labelled) - len(pairs),
            "start_error_frames": error_summary(starts), "end_error_frames": error_summary(ends)}


def error_summary(errors: list[int]) -> dict:
    """Count, median and mean of absolute errors."""
    if not errors:
        return {"n": 0, "median": None, "mean": None}
    return {"n": len(errors), "median": float(np.median(errors)), "mean": float(np.mean(errors))}


# ----------------------------------------------------------------- contacts

def match_contacts(label_frames: list[int], predicted_frames: list[int],
                   tolerance: int = CONTACT_TOLERANCE_FRAMES) -> list[tuple[int, int]]:
    """(label index, prediction index) pairs: minimum total frame difference, none over tolerance."""
    if not label_frames or not predicted_frames:
        return []
    cost = np.abs(np.subtract.outer(np.array(label_frames), np.array(predicted_frames))).astype(float)
    cost[cost > tolerance] = NO_MATCH_COST
    rows, cols = linear_sum_assignment(cost)
    return [(int(r), int(c)) for r, c in zip(rows, cols) if cost[r, c] <= tolerance]


def contacts_in_span(log_list: list[RallyLog], start: int, end: int) -> list:
    """Predicted contact events (from any rally log) within [start - tol, end + tol)."""
    low, high = start - CONTACT_TOLERANCE_FRAMES, end + CONTACT_TOLERANCE_FRAMES
    return sorted((e for log in log_list for e in log.contacts() if low <= e.frame < high), key=lambda e: e.frame)


def without_unsure(labels: list[dict], events: list) -> tuple[list[dict], list, int]:
    """One rally's labels and predicted events without the unsure labels (UNSURE_TYPE) and the predictions
    matched to them; also how many predictions were dropped.

    Every label is matched to every prediction first (as contact_pairs does),
    so a prediction counts as "matched to" an unsure label only if the
    one-to-one matching gave it to that label.
    """
    pairs = match_contacts([c["frame"] for c in labels], [e.frame for e in events])
    dropped = {j for i, j in pairs if labels[i]["type"] == UNSURE_TYPE}
    kept = [e for j, e in enumerate(events) if j not in dropped]
    return [c for c in labels if c["type"] != UNSURE_TYPE], kept, len(dropped)


def without_added(contacts: list[dict]) -> list[dict]:
    """A rally's contacts without those added by hand (source "added"): the labels before the second look."""
    return [c for c in contacts if c.get("source") != ADDED_SOURCE]


def without_double_added(contacts: list[dict], tolerance: int = CONTACT_TOLERANCE_FRAMES) -> list[dict]:
    """A rally's contacts without the added ones that lie within tolerance frames of a kept contact of the same
    type: one event labelled twice, as a confirmed proposal and again on the second look (or added twice).
    Within the scorer's tolerance one prediction can match only one of the two, so the other would count as a
    miss. Proposals are always kept; added contacts are kept in frame order."""
    kept = without_added(contacts)
    for c in sorted((c for c in contacts if c.get("source") == ADDED_SOURCE), key=lambda c: c["frame"]):
        if not any(k["type"] == c["type"] and abs(k["frame"] - c["frame"]) <= tolerance for k in kept):
            kept.append(c)
    return sorted(kept, key=lambda c: c["frame"])


def contact_pairs(labelled: list[dict], predicted: list[RallyLog]) -> tuple[list[tuple[dict, object]], int, list]:
    """Matched (label contact, predicted event) pairs over all labelled rallies,
    the number of labelled contacts, and every predicted contact considered.
    Unsure labels and the predictions matched to them are left out (without_unsure)."""
    pairs, label_count, considered = [], 0, []
    for rally in labelled:
        events = contacts_in_span(predicted, rally["start_frame"], rally["end_frame"])
        labels, events, _ = without_unsure(rally["contacts"], events)
        label_count += len(labels)
        considered += events
        for i, j in match_contacts([c["frame"] for c in labels], [e.frame for e in events]):
            pairs.append((labels[i], events[j]))
    return pairs, label_count, considered


def f1_score(precision: float | None, recall: float | None) -> float | None:
    """Harmonic mean; None if either is undefined, 0.0 if both are 0 (a total miss must show as 0, not n/a)."""
    if precision is None or recall is None:
        return None
    return 2 * precision * recall / (precision + recall) if precision + recall else 0.0


def surface_scores(pairs: list[tuple[dict, object]], labelled_types: list[str], predicted_types: list[str]) -> dict:
    """Per surface: labelled and predicted counts, true positives, precision, recall, F1; plus the confusion."""
    per_surface = {}
    for surface in SURFACES:
        hits = sum(label["type"] == event.surface == surface for label, event in pairs)
        n_label, n_pred = labelled_types.count(surface), predicted_types.count(surface)
        precision = hits / n_pred if n_pred else None
        recall = hits / n_label if n_label else None
        per_surface[surface] = {"labelled": n_label, "predicted": n_pred, "true_positives": hits,
                                "precision": precision, "recall": recall, "f1": f1_score(precision, recall)}
    confusion = [[sum(label["type"] == t and event.surface == p for label, event in pairs) for p in SURFACES]
                 for t in SURFACES]
    return {"per_surface": per_surface, "confusion": {"rows_labelled": list(SURFACES),
                                                      "columns_predicted": list(SURFACES), "counts": confusion}}


def detection_scores(pairs: list, label_count: int, predicted_count: int) -> dict:
    """Contact detection whatever the surface: precision, recall, F1."""
    precision = len(pairs) / predicted_count if predicted_count else None
    recall = len(pairs) / label_count if label_count else None
    return {"labelled": label_count, "predicted": predicted_count, "matched": len(pairs),
            "precision": precision, "recall": recall, "f1": f1_score(precision, recall)}


# -------------------------------------------------------------------- calls

def call_scores(calls: list, truths: list[str], positive: str) -> dict:
    """Accuracy on calls made, abstain rate, forced accuracy and calibration for two-answer calls.

    calls: Call objects; truths: the labelled answer for each; positive: the
    answer that p is the probability of ("in", "yes", "legal").
    """
    made = [(c, t) for c, t in zip(calls, truths) if c.decision != ABSTAIN]
    correct = [c.decision == t for c, t in made]
    forced = [(c.p >= 0.5) == (t == positive) for c, t in zip(calls, truths)]
    return {"n": len(calls), "calls_made": len(made),
            "accuracy_on_calls_made": float(np.mean(correct)) if made else None,
            "abstain_rate": 1 - len(made) / len(calls) if calls else None,
            "accuracy_if_forced": float(np.mean(forced)) if calls else None,
            "calibration": calibration_summary([c.p for c in calls], [t == positive for t in truths])}


def calibration_summary(p_positive: list[float], is_positive: list[bool]) -> dict:
    """ECE (10 bins of the leading answer's confidence), Brier score and reliability bins."""
    if not p_positive:
        return {"ece": None, "brier": None, "bins": []}
    p, y = np.array(p_positive, dtype=float), np.array(is_positive, dtype=float)
    confidence = np.maximum(p, 1 - p)
    correct = ((p >= 0.5) == (y == 1)).astype(float)
    edges = np.linspace(0.5, 1.0, ECE_BINS + 1)
    bins, ece = [], 0.0
    for low, high in zip(edges[:-1], edges[1:]):
        inside = (confidence >= low) & ((confidence < high) | (high == 1.0))
        if inside.any():
            gap = abs(confidence[inside].mean() - correct[inside].mean())
            ece += inside.mean() * gap
            bins.append({"low": float(low), "high": float(high), "n": int(inside.sum()),
                         "mean_confidence": float(confidence[inside].mean()), "accuracy": float(correct[inside].mean())})
    return {"ece": float(ece), "brier": float(np.mean((p - y) ** 2)), "bins": bins}


def in_out_scores(pairs: list[tuple[dict, object]]) -> dict:
    """In/out on matched floor contacts whose label is in or out (unclear is skipped)."""
    usable = [(label, event.call("in_out")) for label, event in pairs
              if label["type"] == "floor" and label.get("in_out") in ("in", "out") and event.call("in_out")]
    return call_scores([call for _, call in usable], [label["in_out"] for label, _ in usable], "in")


def serve_label_legality(checks: dict) -> str | None:
    """legal if all four labelled checks are yes, fault if any is no, None if unclear."""
    answers = [checks[name] for name in SERVE_CHECKS]
    if "no" in answers:
        return "fault"
    return "legal" if all(a == "yes" for a in answers) else None


def serve_scores(rally_pairs: list[tuple[dict, RallyLog]]) -> dict:
    """Each serve check and the overall verdict, on paired rallies where both sides have a serve.

    A predicted "let" counts as legal: the label has no let, and a let is a
    serve that met all four checks.
    """
    per_check = {name: ([], []) for name in SERVE_CHECKS}
    verdicts, truths = [], []
    for rally, log in rally_pairs:
        event = log.serve()
        if rally.get("serve") is None or event is None:
            continue
        for name in SERVE_CHECKS:
            call, truth = event.call(name), rally["serve"]["checks"][name]
            if call is not None and truth != "unclear":
                per_check[name][0].append(call)
                per_check[name][1].append(truth)
        verdict, truth = event.call("serve"), serve_label_legality(rally["serve"]["checks"])
        if verdict is not None and truth is not None:
            if verdict.decision == "let":
                verdict = replace(verdict, decision="legal")
            verdicts.append(verdict)
            truths.append(truth)
    result = {name: call_scores(calls, answers, "yes") for name, (calls, answers) in per_check.items()}
    result["legality"] = call_scores(verdicts, truths, "legal")
    return result


def outcome_scores(rally_pairs: list[tuple[dict, RallyLog]]) -> dict:
    """Who won the point, on paired rallies whose label names a winner."""
    usable = [(r, log.outcome) for r, log in rally_pairs if log.outcome and r["point_won_by"] in ("near", "far")]
    made = [(r, c) for r, c in usable if c.decision != ABSTAIN]
    correct = [c.decision == r["point_won_by"] for r, c in made]
    return {"n": len(usable), "calls_made": len(made),
            "accuracy_on_calls_made": float(np.mean(correct)) if made else None,
            "abstain_rate": 1 - len(made) / len(usable) if usable else None,
            "calibration": calibration_summary([c.confidence for _, c in made], correct)}
