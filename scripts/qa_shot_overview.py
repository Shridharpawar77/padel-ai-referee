"""QA: one image with the middle thumbnail of every shot's contact sheet, captioned.

Reads data/derived/shot_sheets/ and writes data/qa/shots_overview.jpg
(10 columns of 192x108 tiles). Optional pre-labels from shot_prelabels.json
are written under each tile.

Usage:
    python scripts/qa_shot_overview.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
DERIVED = REPO_ROOT / "data" / "derived"
OUT = REPO_ROOT / "data" / "qa" / "shots_overview.jpg"
COLUMNS = 10
TILE = (192, 108)                 # width, height in pixels
SHEET_TILE = (320, 180)           # tile size inside a contact sheet (scripts/detect_shots.py)
SHEET_CAPTION = 28                # caption bar height of a contact sheet


def middle_tile(sheet: np.ndarray) -> np.ndarray:
    """The second tile of the first row (an early-middle frame) of a contact sheet."""
    x0, y0 = SHEET_TILE[0], SHEET_CAPTION
    return sheet[y0:y0 + SHEET_TILE[1], x0:x0 + SHEET_TILE[0]]


def main() -> None:
    shots = json.loads((DERIVED / "shots.json").read_text())["shots"]
    prelabel_path = DERIVED / "shot_prelabels.json"
    prelabels = ({p["shot_id"]: p for p in json.loads(prelabel_path.read_text())["shots"]}
                 if prelabel_path.exists() else {})
    tiles = []
    for shot in shots:
        sheet = cv2.imread(str(DERIVED / "shot_sheets" / f"shot_{shot['shot_id']:03d}.jpg"))
        tile = cv2.resize(middle_tile(sheet), TILE, interpolation=cv2.INTER_AREA)
        text = f"{shot['shot_id']} {shot['end_s'] - shot['start_s']:.1f}s"
        if shot["shot_id"] in prelabels:
            p = prelabels[shot["shot_id"]]
            text += f" {p['prelabel'][:4]} {p['p_live']:.2f}"
        cv2.rectangle(tile, (0, 0), (TILE[0], 16), (0, 0, 0), -1)
        cv2.putText(tile, text, (3, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)
        tiles.append(tile)
    while len(tiles) % COLUMNS:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT), np.vstack(rows))


if __name__ == "__main__":
    main()
