"""QA of the far-bounce search (session C4), dev shots only: counts, top views and crops.

Writes to data/qa/events/c4/:
- counts_per_half.csv: per dev rally, before and after, racket hits and floor
  bounces per half, contacts, contacts per minute and whether a serve is proposed;
- topview_dev.jpg: per dev rally, the floor bounces on the court seen from
  above, before (left) and after (right); near-half bounces blue, far-half
  orange, bounces from the rally's structure ringed white;
- far_bounces_dev.jpg: crops 4 and 2 frames before, at, and 2 and 4 frames
  after every far bounce found from the rally's structure, with the kick.
"Before" is the copy of the logs taken at the start of the session
(data/derived/events/c4_before/). Nothing here is an accuracy number.

Usage:
    python src/scripts/qa_far_bounces.py [--before data/derived/events/c4_before]
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np

from padel.io.derived import events_dir, source_video
from padel.io.video import read_frame
from padel.qa import caption, crop, montage

OUT = Path("data/qa/events/c4")
PX_PER_M = 12                 # top view scale
MARGIN_PX = 12
CROP_PX = 120
CROP_OFFSETS = (-4, -2, 0, 2, 4)
NEAR, FAR, LINE = (255, 140, 0), (0, 140, 255), (255, 255, 255)


def rally_counts(log: dict) -> dict:
    """Hits and floor bounces per half, contacts, contacts per minute and the serve, from one rally log."""
    contacts = [e for e in log["events"] if e["type"] == "contact"]
    minutes = max(log["end_s"] - log["start_s"], 1e-6) / 60
    count = lambda kinds, side: sum(e["surface"] in kinds and e["side"] == side for e in contacts)
    return {"hits_near": count(("racket", "player"), "near"), "hits_far": count(("racket", "player"), "far"),
            "floor_near": count(("floor",), "near"), "floor_far": count(("floor",), "far"),
            "contacts": len(contacts), "contacts_per_min": round(len(contacts) / minutes, 1),
            "serve": any(e["type"] == "serve" for e in log["events"])}


def floor_points(log: dict) -> list[tuple[list[float], bool]]:
    """(court point, from the rally's structure) of every floor bounce in a log."""
    return [(e["court_m"][:2], any(c["evidence"].get("found_by") == "rally structure" for c in e["calls"]))
            for e in log["events"] if e["type"] == "contact" and e["surface"] == "floor" and e["court_m"]]


def court_panel(points: list[tuple[list[float], bool]], title: str) -> np.ndarray:
    """The court from above (near baseline at the bottom) with the bounces drawn."""
    w, h = 10 * PX_PER_M + 2 * MARGIN_PX, 20 * PX_PER_M + 2 * MARGIN_PX + 16
    panel = np.full((h, w, 3), 60, np.uint8)
    to_px = lambda x, y: (int(MARGIN_PX + x * PX_PER_M), int(16 + MARGIN_PX + (20 - y) * PX_PER_M))
    cv2.rectangle(panel, to_px(0, 20), to_px(10, 0), LINE, 1)
    for y in (3.05, 10.0, 16.95):
        cv2.line(panel, to_px(0, y), to_px(10, y), LINE, 1 if y != 10.0 else 2)
    cv2.line(panel, to_px(5, 3.05), to_px(5, 16.95), LINE, 1)
    for (x, y), structure in points:
        p = to_px(float(np.clip(x, -0.8, 10.8)), float(np.clip(y, -0.8, 20.8)))
        cv2.circle(panel, p, 3, NEAR if y < 10 else FAR, -1)
        if structure:
            cv2.circle(panel, p, 6, LINE, 1)
    caption(panel, title, (3, 12), 0.38)
    return panel


def far_bounce_tiles(shot_id: int, contacts: list[dict]) -> list[np.ndarray]:
    """One row of crops per far bounce from the rally's structure in a contacts file."""
    tiles = []
    for c in (c for c in contacts if c.get("rally_structure")):
        for offset in CROP_OFFSETS:
            tile = crop(read_frame(source_video(), c["frame"] + offset), c["ball_px"], CROP_PX)
            if offset == 0:
                cv2.circle(tile, (CROP_PX // 2, CROP_PX // 2), 10, (0, 255, 255), 1)
            text = f"{shot_id}:{c['frame'] + offset}" + (f" {c['rally_structure']['kick_mps']:.0f}m/s" if offset == 0 else "")
            caption(tile, text, (2, 11), 0.33)
            tiles.append(tile)
    return tiles


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--before", type=Path, default=events_dir() / "c4_before")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    rows, panels, crops = [], [], []
    for path in sorted((events_dir() / "rallies").glob("shot_*.json")):
        after = json.loads(path.read_text())
        before_path = args.before / "rallies" / path.name
        if after["meta"]["split"] != "dev" or not before_path.exists():
            continue
        before = json.loads(before_path.read_text())
        rows += [{"shot_id": after["shot_id"], "version": name, **rally_counts(log)}
                 for name, log in (("before", before), ("after", after))]
        panels.append(np.hstack([court_panel(floor_points(before), f"{after['shot_id']} before"),
                                 court_panel(floor_points(after), "after")]))
        contacts = json.loads((events_dir() / "contacts" / path.name).read_text())["contacts"]
        crops += far_bounce_tiles(after["shot_id"], contacts)
    with (OUT / "counts_per_half.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    cv2.imwrite(str(OUT / "topview_dev.jpg"), montage(panels, 6))
    if crops:
        cv2.imwrite(str(OUT / "far_bounces_dev.jpg"), montage(crops, len(CROP_OFFSETS)))
    print(f"{len(panels)} dev rallies, {len(crops) // len(CROP_OFFSETS)} far bounces from the rally's structure")


if __name__ == "__main__":
    main()
