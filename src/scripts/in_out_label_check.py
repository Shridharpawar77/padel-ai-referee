"""Do the in/out answers land on the side of the service line they say? A check of the court fit and the clicks.

The reviewer's in/out answer on a floor bounce means in front of the service
line (in) or behind it (out). Each labelled floor bounce answered in or out
is mapped from its labelled pixel through the shot's nearest homography
(padel.evaluation.in_out_checks.service_line_rows); the answer agrees when
"out" lands behind a service line and "in" in front of one. A disagreement
is a wrong click, a wrong answer, or a court fit that is off near that line:
this checks the labels and the court fit, not the pipeline's calls.

Reads labels only (no rally log); writes docs/results/in_out_labels.md and .json.

Usage:
    python src/scripts/in_out_label_check.py [--labels-dir labels] [--derived data/derived]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation.in_out_checks import service_line_rows
from padel.io.derived import load_court_samples, set_derived_dir
from padel.io.labels import load_rallies

SPLITS = ("dev", "eval")


def summary(rows: list[dict]) -> dict:
    """Agreement overall and for the bounces added on the second look."""
    added = [r for r in rows if r["source"] == "added"]
    return {"compared": len(rows), "agree": sum(r["agree"] for r in rows),
            "added_compared": len(added), "added_agree": sum(r["agree"] for r in added),
            "disagree": [r for r in rows if not r["agree"]]}


def markdown(results: dict) -> str:
    """docs/results/in_out_labels.md."""
    lines = ["# In/out answers against the service line, through the homography", "",
             "The reviewer's in/out answer on a floor bounce means in front of the service line (in) or behind it "
             "(out). Each finished rally's floor bounces answered in or out, with a labelled pixel and a court fit "
             "within 30 frames, are mapped through the shot's nearest homography: the answer agrees when \"out\" "
             "lands within 3.05 m of a back wall (behind a service line, 6.95 m from the net) and \"in\" does not. "
             "This checks the court fit and the clicks, not the pipeline. Written by "
             "`src/scripts/in_out_label_check.py`.", "",
             "| Split | Bounces compared | Agree | Of them added on the second look: agree |", "| --- | --- | --- | --- |"]
    for split, s in results.items():
        lines.append(f"| {split} | {s['compared']} | {s['agree']} ({100 * s['agree'] / max(s['compared'], 1):.0f}%) | "
                     f"{s['added_agree']} of {s['added_compared']} |")
    lines += ["", "## The bounces that disagree", "",
              "| Split | Shot | Frame | Answer | Court point (m) | Source |", "| --- | --- | --- | --- | --- | --- |"]
    for split, s in results.items():
        lines += [f"| {split} | {r['shot_id']} | {r['frame']} | {r['label']} | {r['court_m'][0]}, {r['court_m'][1]} | "
                  f"{r['source']} |" for r in s["disagree"]]
    return "\n".join(lines + [""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--derived", type=Path, default=Path("data/derived"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/in_out_labels"))
    args = parser.parse_args()
    set_derived_dir(args.derived)
    results, rows_by_split = {}, {}
    for split in SPLITS:
        rallies = [r for r in load_rallies(args.labels_dir / split / "rallies.json")["rallies"]
                   if r["end_frame"] is not None]
        rows_by_split[split] = service_line_rows(rallies, load_court_samples)
        results[split] = summary(rows_by_split[split])
    args.out.with_suffix(".json").write_text(json.dumps({"summary": results, "rows": rows_by_split}, indent=1) + "\n")
    args.out.with_suffix(".md").write_text(markdown(results))
    print({split: (s["agree"], s["compared"]) for split, s in results.items()})


if __name__ == "__main__":
    main()
