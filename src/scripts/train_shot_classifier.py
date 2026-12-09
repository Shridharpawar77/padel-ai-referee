"""Train the live-play shot classifier on dev shots and report it on held-out eval shots.

Features (data/derived/shot_features.npz, from session A): the averaged
CLIP embedding of 3 frames (L2-normalised here) and the motion feature. Model:
standardise, then multinomial logistic regression with balanced class
weights (live shots far outnumber graphics, and every class matters).

Uncertain threshold: a shot whose top-class probability is below the
threshold is "uncertain" and counts as not live. The threshold is picked on
out-of-fold dev predictions (never on eval), as the lowest value at which
dev live precision reaches LIVE_PRECISION_TARGET. Reason: a non-live shot
let through (a replay, a close-up) feeds wrong ball and player tracks into
every later stage and produces confident false calls, while a live shot held
back only loses one rally from the demo. So precision on "live" comes first,
and recall is kept as high as that allows.

Outputs: docs/results/shots.md (eval precision and recall per class, the
confusion matrix and links to error thumbnails), data/derived/shots_classified.json
(every shot's probabilities and decision) and data/derived/shot_errors/
(thumbnails of every eval error; not committed, they contain frames).

Usage:
    python src/scripts/train_shot_classifier.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from padel.evaluation.ball import wilson_interval
from padel.evaluation.meta import output_meta, sha256_of
from padel.evaluation.shots import confusion_matrix, per_class_scores
from padel.io.labels import load_json, load_shot_labels
from padel.io.video import read_frame
from padel.splits import split_for_span

SEED = 0
C_REGULARISATION = 1.0          # sklearn's default strength; the dev set is too small to tune it as well
MAX_ITERATIONS = 5000
CV_FOLDS = 5
LIVE_PRECISION_TARGET = 0.97
THRESHOLD_GRID = tuple(round(0.05 * i, 2) for i in range(20))     # 0.00 ... 0.95
UNCERTAIN = "uncertain"
LIVE = "live"
THUMB_SIZE = (320, 180)


def feature_matrix(features: dict, shot_ids: list[int]) -> np.ndarray:
    """Rows of [L2-normalised CLIP embedding, motion] for the given shots, in order."""
    row_of = {int(shot_id): i for i, shot_id in enumerate(features["shot_id"])}
    rows = [row_of[shot_id] for shot_id in shot_ids]
    clip = features["clip"][rows].astype(float)
    clip /= np.linalg.norm(clip, axis=1, keepdims=True)
    return np.hstack([clip, features["motion"][rows].astype(float)[:, None]])


def make_model():
    """Standardise features, then multinomial logistic regression with balanced class weights."""
    return make_pipeline(StandardScaler(), LogisticRegression(C=C_REGULARISATION, class_weight="balanced",
                                                              max_iter=MAX_ITERATIONS, random_state=SEED))


def out_of_fold_probabilities(features: np.ndarray, classes: list[str]) -> tuple[np.ndarray, list[str]]:
    """Dev-set class probabilities, each from a model that did not see that shot."""
    smallest_class = min(classes.count(name) for name in set(classes))
    folds = StratifiedKFold(n_splits=max(2, min(CV_FOLDS, smallest_class)), shuffle=True, random_state=SEED)
    probabilities = cross_val_predict(make_model(), features, classes, cv=folds, method="predict_proba")
    return probabilities, sorted(set(classes))


def decide(probabilities: np.ndarray, class_names: list[str], threshold: float) -> list[str]:
    """Top class per shot, or "uncertain" when its probability is below the threshold."""
    top = probabilities.argmax(axis=1)
    return [class_names[k] if probabilities[i, k] >= threshold else UNCERTAIN for i, k in enumerate(top)]


def live_precision_recall(true: list[str], decisions: list[str]) -> tuple[float | None, float | None]:
    """Precision and recall of the live-or-not decision (uncertain counts as not live)."""
    hits = sum(t == d == LIVE for t, d in zip(true, decisions))
    called, actual = decisions.count(LIVE), true.count(LIVE)
    return (hits / called if called else None, hits / actual if actual else None)


def pick_threshold(probabilities: np.ndarray, class_names: list[str], true: list[str]) -> tuple[float, list[dict]]:
    """Lowest grid threshold whose dev live precision reaches the target (else the most precise one)."""
    table = []
    for threshold in THRESHOLD_GRID:
        precision, recall = live_precision_recall(true, decide(probabilities, class_names, threshold))
        table.append({"threshold": threshold, "live_precision": precision, "live_recall": recall})
    meeting = [row for row in table if (row["live_precision"] or 0.0) >= LIVE_PRECISION_TARGET]
    chosen = meeting[0] if meeting else max(table, key=lambda row: (row["live_precision"] or 0.0, -row["threshold"]))
    return chosen["threshold"], table


def labelled_by_split(labels: dict, split: str) -> tuple[list[int], list[str]]:
    """Shot ids and classes of the labelled shots in one split (straddling shots are in neither)."""
    entries = [e for e in labels["shots"] if e["split"] == split]
    return [e["shot_id"] for e in entries], [e["class"] for e in entries]


def train(features: dict, labels: dict) -> dict:
    """Fit on labelled dev shots; pick the uncertain threshold on out-of-fold dev predictions."""
    dev_ids, dev_classes = labelled_by_split(labels, "dev")
    dev_features = feature_matrix(features, dev_ids)
    probabilities, class_names = out_of_fold_probabilities(dev_features, dev_classes)
    threshold, table = pick_threshold(probabilities, class_names, dev_classes)
    precision, recall = live_precision_recall(dev_classes, decide(probabilities, class_names, threshold))
    return {"model": make_model().fit(dev_features, dev_classes), "threshold": threshold,
            "threshold_table": table, "dev_shots": len(dev_ids),
            "dev_out_of_fold": {"live_precision": precision, "live_recall": recall}}


def evaluate_on_eval(model, threshold: float, features: dict, labels: dict) -> dict:
    """Per-class scores, confusion matrix and live precision and recall on labelled eval shots."""
    ids, true = labelled_by_split(labels, "eval")
    probabilities = model.predict_proba(feature_matrix(features, ids))
    decisions = decide(probabilities, list(model.classes_), threshold)
    classes = sorted(set(true) | set(model.classes_))
    hits = sum(t == d == LIVE for t, d in zip(true, decisions))
    precision, recall = live_precision_recall(true, decisions)
    return {
        "shots": ids, "true": true, "decisions": decisions, "p_top": probabilities.max(axis=1).tolist(),
        "classes": classes, "per_class": per_class_scores(true, decisions, classes),
        "confusion": confusion_matrix(true, decisions, classes, classes + [UNCERTAIN]),
        "uncertain_share": decisions.count(UNCERTAIN) / len(decisions) if decisions else None,
        "live_precision": precision, "live_precision_ci95": wilson_interval(hits, decisions.count(LIVE)),
        "live_recall": recall, "live_recall_ci95": wilson_interval(hits, true.count(LIVE)),
    }


def classify_all(model, threshold: float, features: dict, shots: list[dict], labels: dict) -> list[dict]:
    """Every shot that has features: probabilities, decision, live flag, and its label if any."""
    label_of = {e["shot_id"]: e for e in labels["shots"]}
    have_features = {int(shot_id) for shot_id in features["shot_id"]}
    shots = [shot for shot in shots if shot["shot_id"] in have_features]
    probabilities = model.predict_proba(feature_matrix(features, [shot["shot_id"] for shot in shots]))
    decisions = decide(probabilities, list(model.classes_), threshold)
    rows = []
    for shot, probs, decision in zip(shots, probabilities, decisions):
        label = label_of.get(shot["shot_id"])
        rows.append({"shot_id": shot["shot_id"], "start_frame": shot["start_frame"], "end_frame": shot["end_frame"],
                     "split": split_for_span(shot["start_frame"], shot["end_frame"]),
                     "probabilities": {name: round(float(p), 4) for name, p in zip(model.classes_, probs)},
                     "decision": decision, "live": decision == LIVE,
                     "label": label["class"] if label else None,
                     "in_training": bool(label and label["split"] == "dev")})
    return rows


def save_error_thumbnails(video: Path, shots: list[dict], result: dict, out_dir: Path) -> list[Path]:
    """A captioned middle-frame thumbnail of every eval shot the classifier got wrong."""
    shot_of = {shot["shot_id"]: shot for shot in shots}
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for shot_id, true, decision, p_top in zip(result["shots"], result["true"], result["decisions"], result["p_top"]):
        if true == decision:
            continue
        shot = shot_of[shot_id]
        middle = (shot["start_frame"] + shot["end_frame"] - 1) // 2
        thumb = cv2.resize(read_frame(video, middle), THUMB_SIZE, interpolation=cv2.INTER_AREA)
        caption = f"shot {shot_id}: true {true}, pred {decision} ({p_top:.2f})"
        cv2.putText(thumb, caption, (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
        paths.append(out_dir / f"shot_{shot_id}.png")
        cv2.imwrite(str(paths[-1]), thumb)
    return paths


def percent(value: float | None, ci=None) -> str:
    """0.912 -> "91%", with " (84–95)" when an interval is given; None -> "n/a"."""
    if value is None:
        return "n/a"
    return f"{100 * value:.0f}%" + (f" ({100 * ci[0]:.0f}–{100 * ci[1]:.0f})" if ci else "")


def markdown(trained: dict, result: dict, error_paths: list[Path], meta: dict) -> str:
    """docs/results/shots.md: the threshold and its reason, eval scores, confusion matrix, error links."""
    lines = [
        "# Shot classifier: live play vs everything else", "",
        f"Generated by `src/scripts/train_shot_classifier.py` at {meta['created_utc']}, commit `{meta['code_commit']}`.", "",
        f"Trained on {trained['dev_shots']} labelled dev shots; scored on {len(result['shots'])} labelled eval "
        "shots it never saw. Shots that straddle a dev/eval block edge are in neither.", "",
        f"**Uncertain threshold: {trained['threshold']:.2f}** on the top-class probability, picked on out-of-fold "
        f"dev predictions as the lowest threshold reaching {percent(LIVE_PRECISION_TARGET)} live precision "
        f"(dev out-of-fold: live precision {percent(trained['dev_out_of_fold']['live_precision'])}, "
        f"recall {percent(trained['dev_out_of_fold']['live_recall'])}). A non-live shot let through produces "
        "confident false calls downstream; a live shot held back only loses a rally. Uncertain shots count as not live.", "",
        "## Eval: the live filter", "",
        f"- Live precision: {percent(result['live_precision'], result['live_precision_ci95'])}",
        f"- Live recall: {percent(result['live_recall'], result['live_recall_ci95'])}",
        f"- Uncertain (abstained): {percent(result['uncertain_share'])} of eval shots", "",
        "## Eval: per class", "", "| Class | Shots | Predicted | Precision | Recall |", "| --- | --- | --- | --- | --- |",
        *[f"| {name} | {s['support']} | {s['predicted']} | {percent(s['precision'])} | {percent(s['recall'])} |"
          for name, s in result["per_class"].items()], "",
        "## Eval: confusion matrix (rows true, columns predicted)", "",
        "| | " + " | ".join(result["classes"] + [UNCERTAIN]) + " |",
        "| --- " * (len(result["classes"]) + 2) + "|",
        *[f"| {name} | " + " | ".join(str(n) for n in row) + " |"
          for name, row in zip(result["classes"], result["confusion"])], "",
        "## Eval errors", "",
        "Thumbnails contain video frames, so they are not committed; the script writes them to:", "",
        *[f"- `{path}`" for path in error_paths], "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--features", type=Path, default=Path("data/derived/shot_features.npz"))
    parser.add_argument("--labels", type=Path, default=Path("docs/labels/shots_rotterdam.json"))
    parser.add_argument("--shots", type=Path, default=Path("data/derived/shots.json"))
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--out-json", type=Path, default=Path("data/derived/shots_classified.json"))
    parser.add_argument("--out-md", type=Path, default=Path("docs/results/shots.md"))
    parser.add_argument("--errors-dir", type=Path, default=Path("data/derived/shot_errors"))
    args = parser.parse_args()

    features, labels = dict(np.load(args.features)), load_shot_labels(args.labels)
    shots = load_json(args.shots)["shots"]
    trained = train(features, labels)
    result = evaluate_on_eval(trained["model"], trained["threshold"], features, labels)
    error_paths = save_error_thumbnails(args.video, shots, result, args.errors_dir)
    meta = output_meta(features={"path": str(args.features), "sha256": sha256_of(args.features)},
                       labels={"path": str(args.labels), "sha256": sha256_of(args.labels)},
                       model="StandardScaler + LogisticRegression (multinomial, balanced)", C=C_REGULARISATION,
                       seed=SEED, threshold=trained["threshold"], threshold_table=trained["threshold_table"])
    classified = classify_all(trained["model"], trained["threshold"], features, shots, labels)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.write_text(json.dumps({"meta": meta, "eval": result, "shots": classified}, indent=1) + "\n")
    args.out_md.parent.mkdir(parents=True, exist_ok=True)
    args.out_md.write_text(markdown(trained, result, error_paths, meta))
    print(f"threshold {trained['threshold']:.2f}; eval live precision {percent(result['live_precision'])}, "
          f"recall {percent(result['live_recall'])}; wrote {args.out_json} and {args.out_md}")


if __name__ == "__main__":
    main()
