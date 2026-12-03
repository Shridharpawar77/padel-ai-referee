"""Session G's QA of the side view: per demo clip, flights drawn, hidden (by check) and inferred; before/after stills.

Reads demo/data/<clip>/overlay.json (its "side_view" block, padel.viz.side_view)
and, for the stills, session F's copy in data/demo_data_before_g/. Writes
demo/qa/g/side_<clip>_before.png and _after.png for the --stills clips and
demo/qa/g/side_view_qa.json with every clip's counts.

Usage:
    python scripts/qa_side_view.py [--stills shot_020 shot_018 shot_067]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.viz.side_figure import side_still

REPO = Path(__file__).resolve().parents[1]
AFTER = REPO / "demo" / "data"
BEFORE = REPO / "data" / "demo_data_before_g"
QA = REPO / "demo" / "qa" / "g"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stills", nargs="*", default=[], help="clip ids to draw before/after stills for")
    args = parser.parse_args()
    QA.mkdir(parents=True, exist_ok=True)
    clips = json.loads((AFTER / "clips.json").read_text())["clips"]
    report = {}
    for clip in clips:
        overlay = json.loads((AFTER / clip["id"] / "overlay.json").read_text())
        rows = json.loads((AFTER / clip["id"] / "events.json").read_text())["rows"]
        report[clip["id"]] = overlay["side_view"]["counts"]
        print(clip["id"], json.dumps(report[clip["id"]]))
        if clip["id"] in args.stills:
            before = json.loads((BEFORE / clip["id"] / "overlay.json").read_text())
            label = clip.get("split_label", clip["split"])
            side_still(before, rows, f"Before (session F): every fitted flight, {clip['id']} ({label}); "
                       "band = 0.8 m depth uncertainty", QA / f"side_{clip['id']}_before.png", checked=False)
            counts = report[clip["id"]]
            side_still(overlay, rows, f"After (session G): {counts['drawn']} of {counts['flights']} flights pass the "
                       f"physics checks, {counts['hidden']} hidden; {counts['inferred']} inferred arcs dashed, "
                       f"{clip['id']} ({label})", QA / f"side_{clip['id']}_after.png", checked=True)
    (QA / "side_view_qa.json").write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
