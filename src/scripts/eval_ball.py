"""Score one model's ball candidates against hand ball labels and write a JSON report.

PRED is one candidate CSV in the shared format (frame,rank,x,y,score) or a
model folder of shot_<id>.csv files, such as data/derived/ball/wasb_tennis.
A detection is the rank-1 peak with score >= --threshold. Frames labelled
`unsure` are skipped. The report has the numbers at --threshold, a sweep over
0.1 to 0.9, the best sweep threshold (rule in padel.evaluation.ball), and
one row per labelled frame. If the folder holds a run.json, its contents
(model, weights hash, device, FPS) are copied into the report.

Usage:
    python src/scripts/eval_ball.py docs/labels/dev/ball_bakeoff.json data/derived/ball/wasb_tennis \
        --threshold 0.5 --out data/derived/ball/wasb_tennis/eval_ball_bakeoff.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation.ball import DEFAULT_THRESHOLD, candidate_files, evaluate
from padel.evaluation.meta import output_meta, sha256_of
from padel.io.labels import load_ball_labels, load_json


def run_info(pred_path: Path) -> dict | None:
    """The model folder's run.json (model, weights, device, FPS), if there is one."""
    folder = pred_path if pred_path.is_dir() else pred_path.parent
    run_path = folder / "run.json"
    return load_json(run_path) if run_path.exists() else None


def build_report(labels_path: Path, pred_path: Path, threshold: float) -> dict:
    """Evaluate and wrap the result with meta: inputs, their hashes, and the model's run.json."""
    files = candidate_files(pred_path)
    if not files:
        raise FileNotFoundError(f"no candidate CSVs at {pred_path}")
    result = evaluate(load_ball_labels(labels_path), files, threshold)
    meta = output_meta(labels={"path": str(labels_path), "sha256": sha256_of(labels_path)},
                       predictions=[{"path": str(path), "sha256": sha256_of(path)} for path in files],
                       run=run_info(pred_path))
    return {"meta": meta, **result}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("labels", type=Path, help="ball-label JSON, e.g. docs/labels/dev/ball_bakeoff.json")
    parser.add_argument("pred", type=Path, help="candidate CSV or model folder of shot_<id>.csv")
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD)
    parser.add_argument("--out", type=Path, help="report JSON to write (default: print only)")
    args = parser.parse_args()

    report = build_report(args.labels, args.pred, args.threshold)
    if report["shots_without_predictions"]:
        print(f"WARNING: labelled shots with no prediction file: {report['shots_without_predictions']}")
    print(json.dumps({"at_threshold": report["headline"], "best_in_sweep": report["best"]}, indent=1))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=1) + "\n")
        print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
