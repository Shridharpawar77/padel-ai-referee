"""Score ball predictions against hand labels.

All distances are reported in pixels at 1080p: an error measured in a video
of another height is scaled by 1080 / height. On the Rotterdam clip
(1920x1080) the scale is 1.
"""

from __future__ import annotations

import math
import statistics

# Distance thresholds, in pixels at 1080p. 15 px is TrackNetV3's own tolerance
# (4 px at its 512x288 input, x 3.75). 30 px is a looser bar that still puts
# the ball within about two ball widths of the truth at broadcast zoom.
WITHIN_PX_1080P = (15.0, 30.0)
REFERENCE_HEIGHT_PX = 1080


def match_frames(labels: list[dict], predictions: dict[int, dict], frame_height: int) -> list[dict]:
    """Pair every labelled frame with the prediction for the same frame.

    Inputs: labels as {"frame", "visible": bool, "x": px, "y": px}, built
    from a padel.io.labels ball file by padel.evaluation.ball.scorable_labels;
    predictions keyed by source frame index, each {"visible": bool, "x": px,
    "y": px}; frame height in px.
    Output: one row per labelled frame. A labelled frame with no prediction
    row counts as "no ball predicted" and is flagged `has_prediction=False`.
    `error_px` is the distance at 1080p, set only when both say visible.
    """
    scale = REFERENCE_HEIGHT_PX / frame_height
    rows = []
    for label in labels:
        prediction = predictions.get(label["frame"])
        pred_visible = bool(prediction and prediction["visible"])
        error = None
        if label["visible"] and pred_visible:
            error = scale * math.hypot(prediction["x"] - label["x"], prediction["y"] - label["y"])
        rows.append({
            "frame": label["frame"],
            "label_visible": label["visible"],
            "pred_visible": pred_visible,
            "has_prediction": prediction is not None,
            "error_px": error,
        })
    return rows


def share(count: int, total: int) -> float | None:
    """count / total, or None when there is nothing to divide by."""
    return count / total if total else None


def worst_frames(rows: list[dict], count: int) -> list[dict]:
    """The `count` worst frames from match_frames, for looking at failures.

    Order: first the outright failures, then the largest distance errors.
    The outright failures are misses (ball visible, none predicted) and false
    detections (ball not visible, one predicted); they come in frame order.
    Correct "no ball" frames never appear.
    """
    def badness(row: dict) -> float:
        if row["label_visible"] != row["pred_visible"]:
            return math.inf
        return row["error_px"] if row["error_px"] is not None else -1.0
    failures = [row for row in rows if badness(row) >= 0]
    return sorted(failures, key=lambda row: (-badness(row), row["frame"]))[:count]


def summarise(rows: list[dict]) -> dict:
    """Turn per-frame rows from match_frames into the headline numbers.

    - visible frames: how many got any predicted ball, and how many got one
      within each WITHIN_PX_1080P threshold (misses count as failures);
      median error over the visible frames that got a predicted ball.
    - not-visible frames: how many got a predicted ball (false detections).
    """
    visible = [row for row in rows if row["label_visible"]]
    not_visible = [row for row in rows if not row["label_visible"]]
    errors = [row["error_px"] for row in visible if row["error_px"] is not None]
    false_detections = sum(row["pred_visible"] for row in not_visible)

    visible_summary = {"frames": len(visible), "detected": len(errors),
                       "detected_share": share(len(errors), len(visible))}
    for threshold in WITHIN_PX_1080P:
        within = sum(error <= threshold for error in errors)
        visible_summary[f"within_{threshold:g}px"] = within
        visible_summary[f"within_{threshold:g}px_share"] = share(within, len(visible))
    visible_summary["median_error_px"] = statistics.median(errors) if errors else None

    return {
        "labelled_frames": len(rows),
        "frames_without_prediction_row": sum(not row["has_prediction"] for row in rows),
        "visible": visible_summary,
        "not_visible": {"frames": len(not_visible), "false_detections": false_detections,
                        "false_detection_share": share(false_detections, len(not_visible))},
    }
