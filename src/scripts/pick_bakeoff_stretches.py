"""Pick the ball bake-off stretches by rule and save a QA contact sheet.

Reads data/derived/shots.json and shot_prelabels.json. Writes
data/derived/bakeoff_stretches.json ({meta, rule, stretches}) and
data/qa/bakeoff_stretches.jpg (first, middle and last frame of each stretch).

--exclude-shot drops a shot after a visual check showed it is not live
main-camera play; the next candidate takes its place. Every exclusion is
written into the JSON with its reason.

Usage:
    python src/scripts/pick_bakeoff_stretches.py [--exclude-shot ID "reason"]...
"""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from padel import paths
from padel.ball import stretches as rule
from padel.io.meta import make_meta
from padel.io.video import read_frame

REPO_ROOT = paths.ROOT
DERIVED = REPO_ROOT / "data" / "derived"
QA_SHEET = REPO_ROOT / "data" / "qa" / "bakeoff_stretches.jpg"
TILE_SIZE = (426, 240)   # width, height in pixels


def sheet_row(video: Path, stretch: dict) -> np.ndarray:
    """First, middle and last frame of a stretch side by side, captioned."""
    first, last = stretch["start_frame"], stretch["end_frame"] - 1
    tiles = []
    for index in (first, (first + last) // 2, last):
        tile = cv2.resize(read_frame(video, index), TILE_SIZE, interpolation=cv2.INTER_AREA)
        label = f"{stretch['stretch_id']} shot {stretch['shot_id']} f{index}" + (" BACKUP" if stretch["backup"] else "")
        cv2.putText(tile, label, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        tiles.append(tile)
    return np.hstack(tiles)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exclude-shot", nargs=2, action="append", default=[], metavar=("SHOT_ID", "REASON"))
    args = parser.parse_args()
    excluded = {int(shot_id): reason for shot_id, reason in args.exclude_shot}

    shots_doc = json.loads((DERIVED / "shots.json").read_text())
    prelabels = json.loads((DERIVED / "shot_prelabels.json").read_text())
    p_live = {s["shot_id"]: s["p_live"] for s in prelabels["shots"]}
    fps = Fraction(shots_doc["fps"])
    shots = [s for s in shots_doc["shots"] if s["shot_id"] not in excluded]
    picked = rule.pick_stretches(shots, p_live, fps)

    meta = make_meta(excluded_shots=[{"shot_id": k, "reason": v} for k, v in excluded.items()])
    doc = {"meta": meta, "rule": rule.RULE_TEXT, "stretches": picked}
    (DERIVED / "bakeoff_stretches.json").write_text(json.dumps(doc, indent=1) + "\n")
    video = REPO_ROOT / shots_doc["video"]
    QA_SHEET.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(QA_SHEET), np.vstack([sheet_row(video, s) for s in picked]))
    for s in picked:
        print(s["stretch_id"], "shot", s["shot_id"], "frames", s["start_frame"], "-", s["end_frame"] - 1,
              "block", s["dev_block"], "p_live", s["p_live"], "backup" if s["backup"] else "main")


if __name__ == "__main__":
    main()
