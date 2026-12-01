"""Score one model's ball predictions against hand labels and write a JSON report.

Works for any model, as long as its predictions are a CSV with the columns
    Frame       0-based source frame index (same numbering as the labels)
    Visibility  1 if the model reports a ball in that frame, else 0
    X, Y        ball centre in source pixels (ignored when Visibility is 0)
Other columns are ignored. TrackNetV3's predict.py writes this format, but
with Frame counted from the start of the clip it was given, so add the clip's
first source frame before scoring.

If a file `<predictions stem>.meta.json` sits next to the CSV (model name,
weights hash, device...), it is copied into the report under "model".

Usage:
    python scripts/eval_ball.py --pred data/bakeoff/preds/wasb.csv \
        --labels labels/dev/ball_bakeoff.json --out data/bakeoff/results/wasb.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from padel.ball.scoring import match_frames, summarise
from padel.io.ball_labels import load_ball_labels
from padel.splits import split_for_frame


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_predictions(path: Path) -> dict[int, dict]:
    """Read a prediction CSV into {frame: {"visible", "x", "y"}}; frames must be unique."""
    predictions: dict[int, dict] = {}
    with Path(path).open(newline="") as f:
        for row in csv.DictReader(f):
            frame = int(row["Frame"])
            if frame in predictions:
                raise ValueError(f"{path}: frame {frame} appears twice")
            predictions[frame] = {"visible": int(row["Visibility"]) == 1,
                                  "x": float(row["X"]), "y": float(row["Y"])}
    return predictions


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
    rows = match_frames(labels["labels"], read_predictions(args.pred), frame_height)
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
