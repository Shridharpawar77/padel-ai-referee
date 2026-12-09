"""Run once the reviewed labels exist: dev-only training and calibration, new logs, dev scores.

1. Train the shot classifier on the DEV shot labels (docs/labels/shots_rotterdam.json,
   eval entries dropped on load) and classify every shot.
2. Fit the calibration on DEV rallies only (docs/labels/dev/rallies.json): the
   contact model, the learned type step (with its leave-one-rally-out
   decision, padel.events.type_model) and the position sigma multiplier;
   write src/configs/calibration.yaml.
3. Re-run contact detection and rewrite every rally log with the calibrated
   confidences, for the shots the classifier calls live (and that have
   perception data).
4. Score the logs on DEV with src/scripts/score_eval.py: the same rules as on
   eval (unfinished rallies left out, bounce surfaces only, racket and
   player precision as a lower bound, intervals over rallies).

It never opens docs/labels/eval/. Scoring eval stays a separate command, run once
with the pipeline frozen:  python src/scripts/score_eval.py --split eval --write-md

Usage:
    python src/scripts/after_review.py [--labels-dir labels] [--derived data/derived]
                                   [--calibration src/configs/calibration.yaml] [--results docs/results]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml

from padel import paths
from padel.evaluation.meta import output_meta, sha256_of
from padel.events.decision import load_events_config
from padel.events.review_fit import fit_contact_model, fit_sigma, fit_type_model
from padel.events.shot_contacts import detect_all
from padel.events.write_rallies import write_all
from padel.io.derived import (REPO_ROOT, ball_model_name, candidate_live_shot_ids, derived_dir, events_dir,
                              load_shots, set_derived_dir)
from padel.io.labels import load_json, load_rallies, validate_shot_labels

sys.path.insert(0, str(paths.SCRIPTS))
import train_shot_classifier as shot_classifier  # noqa: E402  (src/scripts/ is not a package)


def dev_shot_labels(path: Path) -> dict:
    """The shot labels with every non-dev entry dropped on load (eval shot labels are never used here)."""
    data = load_json(path)
    problems = validate_shot_labels(data)
    if problems:
        raise ValueError(f"{path}: {problems[:3]}")
    return {"meta": data["meta"], "shots": [s for s in data["shots"] if s["split"] == "dev"]}


def classify_shots(labels_path: Path) -> list[int]:
    """Train on dev shot labels, classify every shot, write shots_classified_dev.json; returns live shot ids."""
    features = dict(np.load(derived_dir() / "shot_features.npz"))
    labels = dev_shot_labels(labels_path)
    trained = shot_classifier.train(features, labels)
    rows = shot_classifier.classify_all(trained["model"], trained["threshold"], features,
                                        list(load_shots().values()), labels)
    meta = output_meta(labels={"path": str(labels_path), "used": "dev entries only"}, threshold=trained["threshold"],
                       dev_out_of_fold=trained["dev_out_of_fold"])
    (derived_dir() / "shots_classified_dev.json").write_text(json.dumps({"meta": meta, "shots": rows}, indent=1) + "\n")
    return [r["shot_id"] for r in rows if r["live"]]


def fit_calibration(dev_rallies_path: Path, out: Path) -> dict:
    """Fit both calibration steps on dev rallies and write them to `out`; returns the calibration dict."""
    rallies = load_rallies(dev_rallies_path)["rallies"]
    model, model_note = fit_contact_model(rallies)
    type_model, type_note = fit_type_model(rallies)
    base_sigma = load_events_config()["position"]["ball_sigma_px"]
    multiplier, sigma_note = fit_sigma(rallies, base_sigma)
    calibration = {"meta": output_meta(labels={"path": str(dev_rallies_path), "sha256": sha256_of(dev_rallies_path)},
                                       note="fitted on dev rallies only (src/scripts/after_review.py)"),
                   "contact_model_note": model_note, "type_model_note": type_note,
                   "sigma_multiplier_note": sigma_note}
    if model is not None:
        calibration["contact_model"] = model
    if type_model is not None:
        calibration["type_model"] = type_model
    if multiplier is not None:
        calibration["sigma_multiplier"] = multiplier
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(yaml.safe_dump(calibration, sort_keys=False))
    return calibration


def score_dev(labels_dir: Path, results: Path) -> Path:
    """Run src/scripts/score_eval.py on the dev split; returns the JSON it wrote."""
    out = results / "eval_dev.json"
    subprocess.run([sys.executable, str(paths.SCRIPTS / "score_eval.py"), "--split", "dev",
                    "--rallies", str(events_dir() / "rallies"), "--labels-dir", str(labels_dir),
                    "--shots-pred", str(derived_dir() / "shots_classified_dev.json"), "--out", str(out),
                    "--write-md"], check=True)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels-dir", type=Path, default=paths.LABELS)
    parser.add_argument("--derived", type=Path, default=REPO_ROOT / "data" / "derived")
    parser.add_argument("--calibration", type=Path, default=paths.CONFIGS / "calibration.yaml")
    parser.add_argument("--results", type=Path, default=REPO_ROOT / "docs" / "results")
    args = parser.parse_args()
    set_derived_dir(args.derived)

    live = classify_shots(args.labels_dir / "shots_rotterdam.json")
    with_data = set(candidate_live_shot_ids())
    shot_ids = [s for s in live if s in with_data]
    print(f"1. shot classifier (dev labels): {len(live)} shots live, {len(shot_ids)} with perception data")
    ball_model = ball_model_name()
    detect_all(sorted(with_data), ball_model, None)          # fresh candidates to fit on (p does not matter yet)
    calibration = fit_calibration(args.labels_dir / "dev" / "rallies.json", args.calibration)
    print(f"2. calibration: {calibration['contact_model_note']}; sigma: {calibration['sigma_multiplier_note']}")
    print(f"   type step: {calibration['type_model_note']}")
    detect_all(shot_ids, ball_model, calibration.get("contact_model"), calibration.get("sigma_multiplier", 1.0),
               calibration.get("type_model"))
    run = write_all(shot_ids, ball_model, calibration)
    print(f"3. rewrote {run['rally_logs']} rally logs")
    print(f"4. dev scores: {score_dev(args.labels_dir, args.results)}")


if __name__ == "__main__":
    main()
