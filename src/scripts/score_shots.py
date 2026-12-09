"""Score the shot-boundary detector from the cut flags in docs/labels/shots_rotterdam.json.

Precision comes from the false-cut flags (m) and recall from the missed-cut
counts (x), separately for dev and eval; see padel.evaluation.shots for the
exact definitions. Only labelled shots count, and the coverage is printed.

Usage:
    python src/scripts/score_shots.py [--labels docs/labels/shots_rotterdam.json]
        [--shots data/derived/shots.json] [--out docs/results/shot_boundaries.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation.meta import output_meta, sha256_of
from padel.evaluation.shots import SCORED_SPLITS, boundary_counts, boundary_scores
from padel.io.labels import load_json, load_shot_labels


def score(labels: dict) -> dict[str, dict]:
    """Boundary precision and recall per split."""
    counts = boundary_counts(labels["shots"])
    return {split: boundary_scores(counts[split]) for split in SCORED_SPLITS}


def format_row(split: str, result: dict) -> str:
    """One printed line per split."""
    def share(value, ci):
        return "n/a" if value is None else f"{100 * value:.1f}% ({100 * ci[0]:.0f}-{100 * ci[1]:.0f})"
    return (f"{split:5s} shots {result['shots']:4d}  detected cuts {result['detected']:4d}  "
            f"false {result['false']:3d}  missed {result['missed']:3d}  "
            f"precision {share(result['precision'], result['precision_ci95'])}  "
            f"recall {share(result['recall'], result['recall_ci95'])}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels", type=Path, default=Path("docs/labels/shots_rotterdam.json"))
    parser.add_argument("--shots", type=Path, default=Path("data/derived/shots.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/shot_boundaries.json"))
    args = parser.parse_args()

    labels = load_shot_labels(args.labels)
    results = score(labels)
    total = len(load_json(args.shots)["shots"]) if args.shots.exists() else None
    print(f"labelled shots: {len(labels['shots'])}" + (f" of {total}" if total else ""))
    for split, result in results.items():
        print(format_row(split, result))
    meta = output_meta(labels={"path": str(args.labels), "sha256": sha256_of(args.labels)},
                       shots_total=total, shots_file_meta=labels["meta"])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"meta": meta, "splits": results}, indent=1) + "\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
