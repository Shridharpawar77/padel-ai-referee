"""Apply the visual court verdicts (configs/court_visual_verdicts.yaml) to the court outputs.

Fills the visual_verdict and note columns of data/derived/court/summary.csv.
For shots judged not ok, sets every sample's ok to false in
data/derived/court/shot_<id>.json and records the verdict there, so the
player stage treats the shot as having no homography. Line errors are kept.

Usage:
    python scripts/apply_court_verdicts.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
COURT_DIR = REPO_ROOT / "data" / "derived" / "court"
VERDICTS = REPO_ROOT / "configs" / "court_visual_verdicts.yaml"
MIN_OK_SHARE_FOR_MONTAGE_OK = 0.9   # an unlisted shot is "ok (montage)" only if most samples passed


def verdict_for(row: dict, verdicts: dict) -> tuple[str, str]:
    """(visual_verdict, note) for one summary row."""
    shot_id = int(row["shot_id"])
    if shot_id in verdicts["not_ok"]:
        return "not ok", verdicts["not_ok"][shot_id]
    if shot_id in verdicts["checked_single_image"]:
        return "ok", "checked on the full 720p QA image"
    if float(row["ok_share"]) >= MIN_OK_SHARE_FOR_MONTAGE_OK:
        return "ok (montage)", row["note"]
    return "unchecked", row["note"] or "computed ok share is low; look at data/qa/court/"


def mark_not_ok(shot_id: int, reason: str) -> None:
    """Set every sample's ok to false and record the visual verdict in the shot's JSON."""
    path = COURT_DIR / f"shot_{shot_id:03d}.json"
    doc = json.loads(path.read_text())
    for sample in doc["samples"]:
        sample["ok"] = False
    doc["visual_verdict"] = {"verdict": "not ok", "reason": reason}
    path.write_text(json.dumps(doc) + "\n")


def main() -> None:
    verdicts = yaml.safe_load(VERDICTS.read_text())
    with (COURT_DIR / "summary.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["visual_verdict"], row["note"] = verdict_for(row, verdicts)
        if row["visual_verdict"] == "not ok":
            mark_not_ok(int(row["shot_id"]), row["note"])
    with (COURT_DIR / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print({v: sum(r["visual_verdict"] == v for r in rows) for v in {r["visual_verdict"] for r in rows}})


if __name__ == "__main__":
    main()
