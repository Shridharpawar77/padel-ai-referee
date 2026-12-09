"""Compare every ball model on the bake-off labels and write docs/results/ball_bakeoff.md.

For each model folder in --ball-dir (data/derived/ball/<model>/shot_<id>.csv
plus run.json), scores the candidates at --threshold and at the model's best
sweep threshold, adds FPS and device from run.json, applies the zero-shot
bar, and saves 160x160 crops of the model's 10 worst frames to --crops-dir.

The bake-off labels are dev data. They choose the model and its threshold
and nothing else; numbers at the best threshold are tuned on these same
frames, so they are optimistic.

Usage:
    python src/scripts/bakeoff_report.py --threshold 0.5
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2

from padel.ball.scoring import worst_frames
from padel.evaluation.ball import (DEFAULT_THRESHOLD, MAX_FALSE_DETECTION_SHARE, MIN_WITHIN_15PX_SHARE,
                                   candidate_files, detections_at, evaluate, meets_bar, read_candidates,
                                   score_at, scorable_labels)
from padel.evaluation.ball_crops import ball_crop, montage
from padel.evaluation.meta import output_meta, sha256_of
from padel.io.labels import load_ball_labels, load_json
from padel.io.video import read_frame

WORST_FRAME_COUNT = 10


def model_folders(ball_dir: Path) -> list[Path]:
    """Subfolders of ball_dir that hold at least one shot_<id>.csv, by name."""
    return sorted(folder for folder in Path(ball_dir).iterdir()
                  if folder.is_dir() and any(folder.glob("shot_*.csv")))


def evaluate_model(labels: dict, folder: Path, threshold: float) -> dict:
    """Scores for one model folder, plus its run.json. Refuses a model that missed a labelled shot."""
    result = evaluate(labels, candidate_files(folder), threshold)
    if result["shots_without_predictions"]:
        raise ValueError(f"{folder.name} has no CSV for labelled shots {result['shots_without_predictions']}; "
                         "comparing it would count it blind on frames it never saw")
    run_path = folder / "run.json"
    result["run"] = load_json(run_path) if run_path.exists() else {}
    return result


def pick_winner(results: dict[str, dict]) -> str:
    """The model with the most visible frames within 15 px at its best threshold (lower median error on a tie)."""
    def key(name: str) -> tuple:
        best = results[name]["best"]
        return (best["within_15px_share"] or 0.0, -(best["median_error_px"] or float("inf")))
    return max(results, key=key)


def percent(value: float | None) -> str:
    """0.834 -> "83%"; None -> "n/a"."""
    return "n/a" if value is None else f"{100 * value:.0f}%"


def interval(ci: list | tuple | None) -> str:
    """(0.71, 0.9) -> " (71–90)"; None -> ""."""
    return "" if ci is None else f" ({100 * ci[0]:.0f}–{100 * ci[1]:.0f})"


def table_row(name: str, numbers: dict, run: dict) -> str:
    """One markdown table row for a model at one threshold."""
    median = "n/a" if numbers["median_error_px"] is None else f"{numbers['median_error_px']:.1f}"
    fps = run.get("fps")
    return (f"| {name} | {numbers['threshold']:.1f} | {numbers['visible_frames']} / {numbers['not_visible_frames']} "
            f"| {percent(numbers['within_15px_share'])}{interval(numbers['within_15px_ci95'])} "
            f"| {percent(numbers['within_30px_share'])} | {median} "
            f"| {percent(numbers['false_detection_share'])}{interval(numbers['false_detection_ci95'])} "
            f"| {'n/a' if fps is None else f'{fps:.1f}'} | {run.get('device', 'n/a')} {run.get('cpu', '')} |")


TABLE_HEADER = ("| Model | Threshold | Labelled frames (visible / not visible) | Within 15 px (95% CI) "
                "| Within 30 px | Median error (px) | False detections (95% CI) | FPS | Device |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |")


def verdict(results: dict[str, dict]) -> str:
    """The zero-shot or fine-tune decision, by the bar in padel.evaluation.ball, in words."""
    winner = pick_winner(results)
    best = results[winner]["best"]
    within, false_share = best["within_15px_share"] or 0.0, best["false_detection_share"] or 0.0
    decision = "**use it zero-shot**" if meets_bar(best) else "**fine-tune it** on our own labelled dev frames"
    text = (f"Best model: **{winner}** at threshold {best['threshold']:.1f}: within 15 px on "
            f"{percent(within)}{interval(best['within_15px_ci95'])} of visible frames, false detections on "
            f"{percent(false_share)}{interval(best['false_detection_ci95'])} of not-visible frames. "
            f"Verdict: {decision}.")
    ci_low, ci_high = best["within_15px_ci95"] or (within, within)
    if ci_low < MIN_WITHIN_15PX_SHARE <= ci_high:
        text += (f" The 95% interval of the within-15-px share contains the {percent(MIN_WITHIN_15PX_SHARE)} bar, "
                 "so with this many frames the verdict could go either way; label more frames before relying on it.")
    return text


def save_worst_crops(name: str, labels: dict, folder: Path, threshold: float, video: Path, out_dir: Path) -> Path:
    """Crops of a model's worst frames at `threshold`, saved one by one and as a montage. Returns the montage."""
    candidates = read_candidates(candidate_files(folder))
    rows, _ = score_at(scorable_labels(labels), candidates, threshold)
    detections = detections_at(candidates, threshold)
    by_frame = {label["frame"]: label for label in labels["frames"]}
    crops = []
    for row in worst_frames(rows, WORST_FRAME_COUNT):
        label = by_frame[row["frame"]]
        label_xy = (label["x"], label["y"]) if label["status"] == "visible" else None
        detection = detections.get(row["frame"])
        pred_xy = (detection["x"], detection["y"]) if detection and detection["visible"] else None
        error = "miss" if pred_xy is None else ("false" if label_xy is None else f"{row['error_px']:.0f}px")
        crop = ball_crop(read_frame(video, row["frame"]), label_xy, pred_xy, f"f{row['frame']} {error}")
        (out_dir / name).mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out_dir / name / f"frame_{row['frame']}.png"), crop)
        crops.append(crop)
    montage_path = out_dir / f"worst_{name}.png"
    if crops:
        cv2.imwrite(str(montage_path), montage(crops))
    return montage_path


def markdown(labels_path: Path, labels: dict, results: dict[str, dict], threshold: float,
             montages: dict[str, Path], meta: dict) -> str:
    """The whole report page."""
    statuses = [frame["status"] for frame in labels["frames"]]
    lines = [
        "# Ball bake-off: zero-shot ball models on our own labels", "",
        f"Generated by `src/scripts/bakeoff_report.py` at {meta['created_utc']}, commit `{meta['code_commit']}`.", "",
        f"**These labels are dev data** (`{labels_path}`: {statuses.count('visible')} visible, "
        f"{statuses.count('not_visible')} not visible and {statuses.count('unsure')} unsure frames from "
        f"{len(labels['stretches'])} stretches; {len(labels.get('rejected_stretches', []))} stretches rejected). "
        "They are used for model selection only. The best-threshold rows are tuned on these same frames, "
        "so they are optimistic; held-out ball accuracy comes from the eval labels.", "",
        f"A detection is a model's rank-1 peak with score at or above the threshold. Unsure frames are not scored. "
        "Intervals are 95% Wilson intervals.", "",
        f"## At the given threshold ({threshold:.1f})", "", TABLE_HEADER,
        *[table_row(name, result["headline"], result["run"]) for name, result in results.items()], "",
        "## At each model's best sweep threshold", "",
        f"Best = most visible frames within 15 px among thresholds with under "
        f"{percent(MAX_FALSE_DETECTION_SHARE)} false detections.", "", TABLE_HEADER,
        *[table_row(name, result["best"], result["run"]) for name, result in results.items()], "",
        "## Verdict", "",
        f"Rule: if the best model is within 15 px on at least {percent(MIN_WITHIN_15PX_SHARE)} of visible frames, "
        f"with under {percent(MAX_FALSE_DETECTION_SHARE)} false detections on not-visible frames, we use it "
        "zero-shot. Otherwise we fine-tune it.", "", verdict(results), "",
        "## Threshold sweep", "", TABLE_HEADER,
        *[table_row(name, numbers, result["run"]) for name, result in results.items() for numbers in result["sweep"]],
        "", "## Worst frames", "",
        "Green circle: hand label. Red cross: the model's detection (an arrow at the edge if it is off the crop). "
        "These images contain video frames, so they are **not committed** (CLAUDE.md, frames rule); "
        "run this script to make them.", "",
        *[f"- {name}: `{path}`" for name, path in montages.items()], "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels", type=Path, default=Path("docs/labels/dev/ball_bakeoff.json"))
    parser.add_argument("--ball-dir", type=Path, default=Path("data/derived/ball"))
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--crops-dir", type=Path, default=Path("data/bakeoff"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/ball_bakeoff.md"))
    parser.add_argument("--no-crops", action="store_true", help="skip the crops (no video needed)")
    args = parser.parse_args()

    labels = load_ball_labels(args.labels)
    results = {folder.name: evaluate_model(labels, folder, args.threshold) for folder in model_folders(args.ball_dir)}
    if not results:
        raise FileNotFoundError(f"no model folders with shot_<id>.csv in {args.ball_dir}")
    montages = {}
    if not args.no_crops:
        for name, result in results.items():
            montages[name] = save_worst_crops(name, labels, args.ball_dir / name, result["best"]["threshold"],
                                              args.video, args.crops_dir)
    meta = output_meta(labels={"path": str(args.labels), "sha256": sha256_of(args.labels)},
                       runs={name: result["run"] for name, result in results.items()})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown(args.labels, labels, results, args.threshold, montages, meta))
    summary = {"meta": meta, "winner": pick_winner(results),
               "models": {name: {key: result[key] for key in ("headline", "best", "sweep")}
                          for name, result in results.items()}}
    args.out.with_suffix(".json").write_text(json.dumps(summary, indent=1) + "\n")
    print(verdict(results))
    print(f"wrote {args.out} and {args.out.with_suffix('.json')}")


if __name__ == "__main__":
    main()
