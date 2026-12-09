"""QA for rejected reflections, dev shots only: a strip of crops per shot and the count per shot.

For every dev shot with a rejected reflection (data/derived/events/flights/):
- data/qa/events/c3/reflections_shot_NNN.jpg: per rejected candidate, a crop
  around the ball and the candidate (green ring: the flight's ball; red ring:
  the rejected candidate; yellow cross: the ball's mirror image), captioned
  with the frame, the wall and the rank.
- data/qa/events/c3/reflections_per_shot.csv: the count per shot, every split
  (counts are not an accuracy number: nobody has checked which are real).

Usage:
    python src/scripts/qa_reflections.py
"""

from __future__ import annotations

import csv
import json

import cv2
import numpy as np

from padel.io.derived import REPO_ROOT, events_dir, load_shots, source_video
from padel.io.video import read_frame
from padel.qa import GREEN, RED, YELLOW, caption, crop, montage
from padel.splits import split_for_span

QA_DIR = REPO_ROOT / "data" / "qa" / "events" / "c3"
TILE_PX = 320                 # each crop is shown at 320 x 320
MIN_CROP_PX = 160             # source pixels around the pair, at least


def tile(r: dict) -> np.ndarray:
    """One rejected candidate: a crop holding the ball and the candidate, marked and captioned."""
    image = read_frame(source_video(), r["frame"])
    ball = np.array(r.get("ball_px", [r["x"], r["y"]]))
    candidate = np.array([r["x"], r["y"]])
    centre = (ball + candidate) / 2
    size = int(max(MIN_CROP_PX, 2.5 * np.linalg.norm(ball - candidate)))
    piece = crop(image, centre, size)
    offset = centre - size // 2
    scale = TILE_PX / size
    piece = cv2.resize(piece, (TILE_PX, TILE_PX), interpolation=cv2.INTER_AREA)

    def at(point) -> tuple[int, int]:
        return tuple(int(v) for v in np.round((np.asarray(point) - offset) * scale))
    cv2.circle(piece, at(candidate), 12, RED, 2, cv2.LINE_AA)
    if "ball_px" in r:
        cv2.circle(piece, at(ball), 12, GREEN, 2, cv2.LINE_AA)
    if "mirror_px" in r:
        cv2.drawMarker(piece, at(r["mirror_px"]), YELLOW, cv2.MARKER_CROSS, 14, 1)
    caption(piece, f"{r['frame']} {r['wall']} rank {r.get('rank', '-')} {r['found_by']}", (4, 18), 0.45)
    return piece


def main() -> None:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for old in QA_DIR.glob("reflections_shot_*.jpg"):      # sheets of an earlier run may no longer apply
        old.unlink()
    shots, rows = load_shots(), []
    for path in sorted((events_dir() / "flights").glob("shot_*.json")):
        flights = json.loads(path.read_text())
        shot = shots[flights["shot_id"]]
        split = split_for_span(shot["start_frame"], shot["end_frame"])
        rows.append({"shot_id": shot["shot_id"], "split": split, "reflections": len(flights["reflections"])})
        if split == "dev" and flights["reflections"]:
            sheet = montage([tile(r) for r in flights["reflections"]], columns=4)
            cv2.imwrite(str(QA_DIR / f"reflections_{path.stem}.jpg"), sheet)
    with (QA_DIR / "reflections_per_shot.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["shot_id", "split", "reflections"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{sum(r['reflections'] for r in rows)} rejected over {len(rows)} shots; "
          f"dev sheets for {sum(1 for r in rows if r['split'] == 'dev' and r['reflections'])} shots")


if __name__ == "__main__":
    main()
