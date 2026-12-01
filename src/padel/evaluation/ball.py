"""Score ball candidates in the shared CSV format against hand-clicked ball labels.

Candidate CSV (data/derived/ball/<model>/shot_<id>.csv): columns
frame,rank,x,y,score. Up to 3 heatmap peaks per frame, rank 1 the strongest,
pixels at 1920x1080; a frame with no peak has no rows. A model's
*detection* in a frame is its rank-1 peak if that peak's score is at or above
the threshold; otherwise the model says "no ball".

Labels are padel.io.labels ball files. Frames labelled `unsure` are not
scored. The matching, distance thresholds (15 and 30 px) and summary come
from padel.ball.scoring, so every model is scored by the same code.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from padel.ball.scoring import match_frames, summarise

DEFAULT_THRESHOLD = 0.5
SWEEP_THRESHOLDS = tuple(round(0.1 * step, 1) for step in range(1, 10))   # 0.1 ... 0.9
FRAME_HEIGHT_PX = 1080
CANDIDATE_COLUMNS = ("frame", "rank", "x", "y", "score")

# The bake-off bar (overnight plan, item 2): a model is good enough to use
# zero-shot if, at its best threshold, at least 80% of visible-ball frames
# get a detection within 15 px and under 10% of no-ball frames get one.
MIN_WITHIN_15PX_SHARE = 0.80
MAX_FALSE_DETECTION_SHARE = 0.10

# z for a two-sided 95% interval, used for Wilson score intervals.
Z_95 = 1.96


def read_candidates(paths: list[Path]) -> dict[int, list[dict]]:
    """Read candidate CSVs into {frame: [peaks sorted by rank]}; each peak has rank, x, y, score."""
    candidates: dict[int, list[dict]] = {}
    for path in paths:
        with Path(path).open(newline="") as f:
            reader = csv.DictReader(f)
            if tuple(reader.fieldnames or ()) != CANDIDATE_COLUMNS:
                raise ValueError(f"{path}: columns {reader.fieldnames}, expected {CANDIDATE_COLUMNS}")
            for row in reader:
                peak = {"rank": int(row["rank"]), "x": float(row["x"]), "y": float(row["y"]),
                        "score": float(row["score"])}
                candidates.setdefault(int(row["frame"]), []).append(peak)
    for peaks in candidates.values():
        peaks.sort(key=lambda peak: peak["rank"])
    return candidates


def candidate_files(path: Path) -> list[Path]:
    """One CSV, or every shot_<id>.csv in a model folder."""
    path = Path(path)
    return sorted(path.glob("shot_*.csv")) if path.is_dir() else [path]


def shot_id_of_file(path: Path) -> int | None:
    """The shot id in a file name like shot_12.csv, or None for any other name."""
    stem = Path(path).stem
    return int(stem[len("shot_"):]) if stem.startswith("shot_") and stem[len("shot_"):].isdigit() else None


def detections_at(candidates: dict[int, list[dict]], threshold: float) -> dict[int, dict]:
    """{frame: {"visible", "x", "y"}}: the rank-1 peak counts as a ball if its score >= threshold."""
    detections = {}
    for frame, peaks in candidates.items():
        best = peaks[0]
        detections[frame] = {"visible": best["score"] >= threshold, "x": best["x"], "y": best["y"]}
    return detections


def scorable_labels(ball_labels: dict) -> list[dict]:
    """Labelled frames as padel.ball.scoring wants them: {frame, visible, x, y}; `unsure` dropped."""
    rows = []
    for label in ball_labels["frames"]:
        if label["status"] == "unsure":
            continue
        rows.append({"frame": label["frame"], "visible": label["status"] == "visible",
                     "x": label.get("x"), "y": label.get("y")})
    return rows


def score_at(labels: list[dict], candidates: dict[int, list[dict]], threshold: float) -> tuple[list[dict], dict]:
    """Per-frame rows and the summary at one threshold.

    A labelled frame with no candidate rows is a frame where the model found
    no peak at all, which the contract says is written as no rows.
    """
    rows = match_frames(labels, detections_at(candidates, threshold), FRAME_HEIGHT_PX)
    summary = summarise(rows)
    summary["threshold"] = threshold
    return rows, summary


def sweep(labels: list[dict], candidates: dict[int, list[dict]],
          thresholds: tuple[float, ...] = SWEEP_THRESHOLDS) -> list[dict]:
    """Summary at each threshold, in threshold order."""
    return [score_at(labels, candidates, threshold)[1] for threshold in thresholds]


def headline(summary: dict) -> dict:
    """The numbers the bake-off table shows, pulled out of a summary, with 95% intervals."""
    visible, not_visible = summary["visible"], summary["not_visible"]
    return {
        "threshold": summary["threshold"],
        "visible_frames": visible["frames"],
        "not_visible_frames": not_visible["frames"],
        "detected_share": visible["detected_share"],
        "within_15px_share": visible["within_15px_share"],
        "within_15px_ci95": wilson_interval(visible["within_15px"], visible["frames"]),
        "within_30px_share": visible["within_30px_share"],
        "median_error_px": visible["median_error_px"],
        "false_detection_share": not_visible["false_detection_share"],
        "false_detection_ci95": wilson_interval(not_visible["false_detections"], not_visible["frames"]),
    }


def evaluate(ball_labels: dict, files: list[Path], threshold: float = DEFAULT_THRESHOLD) -> dict:
    """Score candidate CSVs against a ball-label file at one threshold, plus the sweep.

    When every file is named shot_<id>.csv, only stretches of those shots are
    scored, and labelled shots with no file are listed in
    `shots_without_predictions` (scoring them would count the model as
    blind on frames it never saw). Any other file name scores every label.
    """
    file_shots = {shot_id_of_file(path) for path in files}
    shot_of_stretch = {s["stretch_id"]: s["shot_id"] for s in ball_labels["stretches"]}
    labels = scorable_labels(ball_labels)
    missing: list[int] = []
    if None not in file_shots:
        covered = {frame["frame"] for frame in ball_labels["frames"]
                   if shot_of_stretch[frame["stretch_id"]] in file_shots}
        labels = [label for label in labels if label["frame"] in covered]
        missing = sorted(set(shot_of_stretch.values()) - file_shots)
    candidates = read_candidates(files)
    rows, summary = score_at(labels, candidates, threshold)
    summaries = sweep(labels, candidates)
    return {"threshold": threshold, "summary": summary, "headline": headline(summary),
            "best": headline(best_threshold(summaries)), "sweep": [headline(s) for s in summaries],
            "shots_without_predictions": missing, "per_frame": rows}


def best_threshold(summaries: list[dict]) -> dict:
    """Pick the sweep threshold that best meets the bake-off bar.

    Rule: among thresholds with a false-detection share under
    MAX_FALSE_DETECTION_SHARE, the one with the most visible frames within
    15 px (on a tie, the higher threshold, which makes fewer false
    detections). If no threshold keeps false detections under the bar, the
    one with the largest (within-15-px share - false-detection share).
    A missing share (no frames of that kind) counts as 0.
    """
    def share(value: float | None) -> float:
        return value or 0.0

    allowed = [s for s in summaries if share(s["not_visible"]["false_detection_share"]) < MAX_FALSE_DETECTION_SHARE]
    if allowed:
        return max(allowed, key=lambda s: (share(s["visible"]["within_15px_share"]), s["threshold"]))
    return max(summaries, key=lambda s: (share(s["visible"]["within_15px_share"])
                                         - share(s["not_visible"]["false_detection_share"]), s["threshold"]))


def meets_bar(numbers: dict) -> bool:
    """True if headline numbers clear the zero-shot bar: enough within 15 px and few false detections."""
    within = numbers["within_15px_share"]
    false_share = numbers["false_detection_share"]
    return (within is not None and within >= MIN_WITHIN_15PX_SHARE
            and (false_share or 0.0) < MAX_FALSE_DETECTION_SHARE)


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float] | None:
    """95% Wilson score interval for a proportion; None when there are no trials.

    Used because the bake-off has only about a hundred visible frames, so a
    share like 0.80 is uncertain by several points either way.
    """
    if trials == 0:
        return None
    p = successes / trials
    centre = (p + z * z / (2 * trials)) / (1 + z * z / trials)
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / (1 + z * z / trials)
    return (max(0.0, centre - half), min(1.0, centre + half))
