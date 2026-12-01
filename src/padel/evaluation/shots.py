"""Shot scoring: cut-detection precision and recall from the labelling flags, and class metrics.

Cuts, from labels/shots_rotterdam.json (only labelled shots count):
- every labelled shot that does not start at frame 0 begins with a detected
  cut; `false_cut` says that cut is not real;
- `missed_cuts` counts real cuts inside the shot that the detector missed.
precision = real detected cuts / detected cuts
recall    = real detected cuts / (real detected cuts + missed cuts)
A detected cut takes the split of the frame it sits on. Missed cuts take
the split of their shot; those in straddling shots count in neither split,
because where the missed cut falls is not recorded.
"""

from __future__ import annotations

from padel.evaluation.ball import wilson_interval
from padel.splits import split_for_frame

SCORED_SPLITS = ("dev", "eval")


def boundary_counts(shot_labels: list[dict]) -> dict[str, dict]:
    """Per split: labelled shots, detected cuts, false cuts and missed cuts."""
    counts = {split: {"shots": 0, "detected": 0, "false": 0, "missed": 0} for split in SCORED_SPLITS}
    for entry in shot_labels:
        if entry["start_frame"] > 0:
            cut = counts[split_for_frame(entry["start_frame"])]
            cut["detected"] += 1
            cut["false"] += int(entry["false_cut"])
        if entry["split"] in counts:
            counts[entry["split"]]["shots"] += 1
            counts[entry["split"]]["missed"] += entry["missed_cuts"]
    return counts


def boundary_scores(counts: dict) -> dict:
    """Precision and recall (with 95% Wilson intervals) from one split's counts."""
    true_cuts = counts["detected"] - counts["false"]
    real_cuts = true_cuts + counts["missed"]
    return {
        **counts,
        "precision": true_cuts / counts["detected"] if counts["detected"] else None,
        "precision_ci95": wilson_interval(true_cuts, counts["detected"]),
        "recall": true_cuts / real_cuts if real_cuts else None,
        "recall_ci95": wilson_interval(true_cuts, real_cuts),
    }


def confusion_matrix(true: list[str], predicted: list[str], true_classes: list[str],
                     predicted_classes: list[str]) -> list[list[int]]:
    """Counts with rows = true class, columns = predicted class (which may include "uncertain")."""
    matrix = [[0] * len(predicted_classes) for _ in true_classes]
    for t, p in zip(true, predicted):
        matrix[true_classes.index(t)][predicted_classes.index(p)] += 1
    return matrix


def per_class_scores(true: list[str], predicted: list[str], classes: list[str]) -> dict[str, dict]:
    """Precision and recall of each class; None where there is nothing to divide by."""
    scores = {}
    for name in classes:
        hits = sum(t == p == name for t, p in zip(true, predicted))
        support, chosen = true.count(name), predicted.count(name)
        scores[name] = {"support": support, "predicted": chosen,
                        "precision": hits / chosen if chosen else None,
                        "recall": hits / support if support else None}
    return scores
