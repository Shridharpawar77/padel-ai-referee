"""Score predicted rally logs against the hand-labelled rallies of one split.

Reads every RallyLog JSON in --pred (one file per rally, padel.io.event_log)
and labels/<split>/rallies.json, and reports: rally segmentation (start and
end frame error), contact detection and surface (precision, recall, F1 per
surface, confusion matrix), in/out, the four serve checks and legality, the
rally outcome, and calibration (ECE, Brier, reliability bins) per call type.
Every accuracy is on calls made, with the abstain rate beside it. Matching
rules are in padel.evaluation.events.

Scoring on eval is allowed; tuning on it is not. Nothing here feeds back
into a threshold or a model.

Usage:
    python scripts/score_eval.py --split eval [--pred data/derived/events/rallies] [--write-md]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation import events as score
from padel.evaluation.meta import output_meta, sha256_of
from padel.io.event_log import RallyLog
from padel.io.labels import load_rallies


def load_logs(pred_dir: Path) -> tuple[list[RallyLog], list[str]]:
    """Every valid RallyLog in a folder, and a note for each file that failed validation."""
    logs, rejected = [], []
    for path in sorted(Path(pred_dir).glob("*.json")):
        log = RallyLog.from_json(path.read_text())
        problems = log.validate()
        if problems:
            rejected.append(f"{path.name}: {problems[0]}" + (f" (+{len(problems) - 1} more)" if len(problems) > 1 else ""))
        else:
            logs.append(log)
    return logs, rejected


def evaluate(labelled: list[dict], logs: list[RallyLog]) -> dict:
    """All the scores, from finished labelled rallies and predicted logs."""
    rally_pairs = score.match_rallies(labelled, logs)
    pairs, label_count, considered = score.contact_pairs(labelled, logs)
    label_types = [c["type"] for r in labelled for c in r["contacts"]]
    return {
        "rallies": score.segmentation_scores(rally_pairs, labelled),
        "contacts": score.detection_scores(pairs, label_count, len(considered)),
        "surfaces": score.surface_scores(pairs, label_types, [e.surface for e in considered]),
        "in_out": score.in_out_scores(pairs),
        "serve": score.serve_scores(rally_pairs),
        "outcome": score.outcome_scores(rally_pairs),
    }


def share(value: float | None) -> str:
    """0.873 -> "87.3%"; None -> "n/a"."""
    return "n/a" if value is None else f"{100 * value:.1f}%"


def call_row(name: str, s: dict) -> str:
    """Markdown row: n, calls made, accuracy, abstain rate, forced accuracy, ECE, Brier."""
    cal = s.get("calibration", {})
    ece = "n/a" if cal.get("ece") is None else f"{cal['ece']:.3f}"
    brier = "n/a" if cal.get("brier") is None else f"{cal['brier']:.3f}"
    return (f"| {name} | {s['n']} | {s['calls_made']} | {share(s['accuracy_on_calls_made'])} | "
            f"{share(s['abstain_rate'])} | {share(s.get('accuracy_if_forced'))} | {ece} | {brier} |")


def markdown(result: dict, split: str, meta: dict) -> str:
    """docs/results/eval_<split>.md."""
    seg, det = result["rallies"], result["contacts"]
    lines = [
        f"# Event scores on the {split} split", "",
        f"`scripts/score_eval.py` at {meta['created_utc']}, commit `{meta['code_commit']}`; "
        f"{meta['predicted_logs']} predicted rally logs, {seg['labelled_rallies']} labelled rallies "
        f"({meta['unfinished_labelled_rallies']} unfinished labels skipped).", "",
        "## Rally segmentation", "",
        f"Matched {seg['matched']} of {seg['labelled_rallies']} labelled rallies. Start error (frames): median "
        f"{seg['start_error_frames']['median']}, mean {seg['start_error_frames']['mean']} (n={seg['start_error_frames']['n']}). "
        f"End error: median {seg['end_error_frames']['median']}, mean {seg['end_error_frames']['mean']} "
        f"(n={seg['end_error_frames']['n']}).", "",
        f"## Contacts (matched within ±{score.CONTACT_TOLERANCE_FRAMES} frames)", "",
        f"Any surface: precision {share(det['precision'])}, recall {share(det['recall'])}, F1 {share(det['f1'])} "
        f"({det['matched']} matched, {det['labelled']} labelled, {det['predicted']} predicted).", "",
        "| Surface | Labelled | Predicted | TP | Precision | Recall | F1 |", "| --- | --- | --- | --- | --- | --- | --- |",
        *[f"| {name} | {s['labelled']} | {s['predicted']} | {s['true_positives']} | {share(s['precision'])} | "
          f"{share(s['recall'])} | {share(s['f1'])} |" for name, s in result["surfaces"]["per_surface"].items()], "",
        "## Calls", "",
        "| Call | n | Made | Accuracy on calls made | Abstain rate | Accuracy if forced | ECE | Brier |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        call_row("in/out", result["in_out"]),
        *[call_row(f"serve: {name}", s) for name, s in result["serve"].items()],
        call_row("rally outcome", {**result["outcome"], "accuracy_if_forced": None}), "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    # Rally logs only: other event outputs (scouting.json...) sit one folder up.
    parser.add_argument("--pred", type=Path, default=Path("data/derived/events/rallies"))
    parser.add_argument("--labels-dir", type=Path, default=Path("labels"))
    parser.add_argument("--out", type=Path, help="JSON to write (default docs/results/eval_<split>.json)")
    parser.add_argument("--write-md", action="store_true", help="also write docs/results/eval_<split>.md")
    args = parser.parse_args()

    labels_path = args.labels_dir / args.split / "rallies.json"
    rallies = load_rallies(labels_path)["rallies"]
    finished = [r for r in rallies if r["end_frame"] is not None]
    logs, rejected = load_logs(args.pred)
    for note in rejected:
        print(f"WARNING: skipped invalid log {note}")
    result = evaluate(finished, logs)
    meta = output_meta(labels={"path": str(labels_path), "sha256": sha256_of(labels_path)},
                       predicted_logs=len(logs), rejected_logs=rejected,
                       unfinished_labelled_rallies=len(rallies) - len(finished),
                       prediction_meta=logs[0].meta if logs else None)
    out = args.out or Path("docs/results") / f"eval_{args.split}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"meta": meta, **result}, indent=1) + "\n")
    print(f"wrote {out}")
    if args.write_md:
        md_path = out.with_suffix(".md")
        md_path.write_text(markdown(result, args.split, meta))
        print(f"wrote {md_path}")


if __name__ == "__main__":
    main()
