"""The bounces added on the second look (3 Dec): counts per split, surface and half, and a list per rally.

The second look reopened every finished rally of the review at its misses
step; the reviewer added the floor, glass, mesh and net contacts the
pipeline had not proposed (never racket or player hits). Those carry
`"source": "added"` in docs/labels/{dev,eval}/rallies.json.

A bounce's half comes from its labelled pixel through the shot's nearest
homography (padel.evaluation.bounce_funnel.labelled_half), as in the funnel.

Added bounces outside their rally's labelled span (before the serve hit, or
at or after the end) never reach the label files (labels_from_answers keeps
contacts inside [start, end)). They are listed from data/review/answers.json
when that file is present; the label counts do not depend on it.

Writes docs/results/second_look.md and .json. Changes nothing.

Usage:
    python src/scripts/second_look_report.py [--labels-dir labels] [--answers data/review/answers.json]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from padel.evaluation.bounce_funnel import labelled_half
from padel.evaluation.rally_scores import BOUNCE_SURFACES
from padel.io.derived import load_court_samples
from padel.io.labels import load_rallies

SPLITS = ("dev", "eval")
HALVES = ("near", "far", "net", "unplaced")


def added_rows(rallies: list[dict], split: str) -> list[dict]:
    """Every added contact of the split's finished rallies, with its half from the labelled pixel."""
    rows = []
    for rally in rallies:
        if rally["end_frame"] is None:
            continue
        court = load_court_samples(rally["shot_id"])
        for c in rally["contacts"]:
            if c.get("source") == "added":
                rows.append({"split": split, "shot_id": rally["shot_id"], "frame": c["frame"], "type": c["type"],
                             "in_out": c.get("in_out"), "half": labelled_half(c, court)})
    return rows


def outside_span(answers: dict, rallies: dict[int, dict]) -> list[dict]:
    """Added bounces in the answers whose frame lies outside their rally's labelled [start, end)."""
    rows = []
    for key, answer in sorted(answers.items()):
        shot = int(key.split(":")[1]) if key.startswith("rally:") else None
        if shot not in rallies:
            continue
        start, end = rallies[shot]["start_frame"], rallies[shot]["end_frame"]
        for a in answer.get("added") or []:
            if a["frame"] < start or (end is not None and a["frame"] >= end):
                rows.append({"shot_id": shot, "frame": a["frame"], "type": a["type"], "in_out": a.get("in_out"),
                             "where": "before the serve hit (rally start)" if a["frame"] < start
                             else "at or after the rally end"})
    return sorted(rows, key=lambda r: (r["shot_id"], r["frame"]))


def count_table(rows: list[dict]) -> list[str]:
    """Markdown: per split and surface, the added bounces per half."""
    lines = ["| Split | Surface | " + " | ".join(HALVES) + " | All |", "| --- " * (len(HALVES) + 3) + "|"]
    for split in SPLITS:
        for surface in (*BOUNCE_SURFACES, "all"):
            group = [r for r in rows if r["split"] == split and surface in ("all", r["type"])]
            halves = Counter(r["half"] for r in group)
            lines.append(f"| {split} | {surface} | " + " | ".join(str(halves[h]) for h in HALVES) + f" | {len(group)} |")
    return lines


def per_rally_lines(rows: list[dict]) -> list[str]:
    """Markdown: one line per rally, each added bounce as frame type (half, in/out)."""
    lines = ["| Split | Shot | Added | Frames: type, half, in/out label |", "| --- | --- | --- | --- |"]
    for split, shot in sorted({(r["split"], r["shot_id"]) for r in rows}):
        mine = sorted((r for r in rows if r["shot_id"] == shot), key=lambda r: r["frame"])
        cells = "; ".join(f"{r['frame']} {r['type']}, {r['half']}" + (f", {r['in_out']}" if r["in_out"] else "")
                          for r in mine)
        lines.append(f"| {split} | {shot} | {len(mine)} | {cells} |")
    return lines


def markdown(rows: list[dict], outside: list[dict] | None, rally_counts: dict) -> str:
    """docs/results/second_look.md."""
    lines = ["# The second look: bounces the pipeline missed, added by hand (3 Dec)", "",
             "After the first eval score the reviewer reopened every finished rally of the review at its misses "
             "step (about 16:45 to 17:35 on 3 Dec, on a copy of the review page) and added the floor, glass, mesh "
             "and net contacts the pipeline had not proposed; never racket or player hits. The pipeline did not "
             "change. Written by `src/scripts/second_look_report.py` from the label files.", "",
             f"Rallies reopened: {rally_counts['dev']} dev and {rally_counts['eval']} eval, all finished again on the "
             "second look. Added bounces inside the labelled rallies: "
             f"{sum(r['split'] == 'dev' for r in rows)} dev and {sum(r['split'] == 'eval' for r in rows)} eval.", "",
             "A bounce's half is its labelled pixel through the shot's nearest homography; \"net\" for a net "
             "contact; \"unplaced\" when the shot has no court fit within 30 frames.", "", *count_table(rows), "",
             "## Per rally", "", *per_rally_lines(rows), ""]
    if outside is not None:
        where = Counter(r["where"] for r in outside)
        lines += ["## Added, but outside the labelled rally (not in the label files, not scored)", "",
                  f"{len(outside)} added bounces lie outside their rally's labelled span: "
                  + ", ".join(f"{n} {w}" for w, n in where.items()) + ". The label files keep contacts inside "
                  "[start, end) only, by the rule in `src/padel/review/labels_from_answers.py`. Many of those "
                  "before the start are floor bounces labelled \"out\" just before the serve hit: most likely the "
                  "server's own bounce before serving, which in padel happens behind the service line.", "",
                  "| Shot | Frame | Type | In/out label | Where |", "| --- | --- | --- | --- | --- |",
                  *[f"| {r['shot_id']} | {r['frame']} | {r['type']} | {r['in_out'] or ''} | {r['where']} |"
                    for r in outside], ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--answers", type=Path, default=Path("data/review/answers.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/second_look"))
    args = parser.parse_args()
    rows, by_shot, rally_counts = [], {}, {}
    for split in SPLITS:
        rallies = load_rallies(args.labels_dir / split / "rallies.json")["rallies"]
        rows += added_rows(rallies, split)
        by_shot.update({r["shot_id"]: r for r in rallies})
        rally_counts[split] = len(rallies)
    answers = json.loads(args.answers.read_text())["answers"] if args.answers.exists() else None
    outside = outside_span(answers, by_shot) if answers is not None else None
    args.out.with_suffix(".json").write_text(json.dumps({"added": rows, "outside_span": outside}, indent=1) + "\n")
    args.out.with_suffix(".md").write_text(markdown(rows, outside, rally_counts))
    print(f"{len(rows)} added bounces in the labels, {len(outside or [])} outside the spans; wrote {args.out}.md")


if __name__ == "__main__":
    main()
