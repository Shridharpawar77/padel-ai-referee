"""Score one model's ball predictions against hand labels and write a JSON report.

Works for any model, as long as its predictions are a CSV with the columns
Frame (0-based source frame index), Visibility, X, Y; see
padel.io.ball_predictions. TrackNetV3's predict.py writes these columns but
counts Frame from the start of the clip it was given, so add the clip's first
source frame before scoring (scripts/run_ball_bakeoff.py does).

If a file `<predictions stem>.meta.json` sits next to the CSV (model name,
weights hash, device...), it is copied into the report under "model".

Usage:
    python scripts/eval_ball.py --pred data/bakeoff/preds/wasb.csv \
        --labels labels/dev/ball_bakeoff.json --out data/bakeoff/results/wasb.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from padel.ball.scoring import match_frames, summarise
from padel.io.ball_labels import load_ball_labels
from padel.io.ball_predictions import read_ball_predictions
from padel.splits import split_for_frame


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_model_info(pred_path: Path) -> dict | None:
    """Return the sidecar <stem>.meta.json next to the predictions, if any."""
    meta_path = Path(pred_path).with_suffix(".meta.json")
    return json.loads(meta_path.read_text()) if meta_path.exists() else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pred", type=Path, required=True, help="prediction CSV")
    parser.add_argument("--labels", type=Path, required=True, help="ball-label JSON")
    parser.add_argument("--out", type=Path, required=True, help="report JSON to write")
    args = parser.parse_args()

    labels = load_ball_labels(args.labels)
    frame_height = labels["frame_size"][1]
    rows = match_frames(labels["labels"], read_ball_predictions(args.pred), frame_height)
    report = {
        "predictions": {"path": str(args.pred), "sha256": sha256_of(args.pred)},
        "labels": {"path": str(args.labels), "sha256": sha256_of(args.labels)},
        "model": read_model_info(args.pred),
        "splits_scored": dict(Counter(split_for_frame(row["frame"]) for row in rows)),
        "summary": summarise(rows),
        "per_frame": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report["summary"], indent=1))


if __name__ == "__main__":
    main()
