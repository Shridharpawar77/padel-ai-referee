"""Re-check the existing court files for fits that jump while the picture stays still (padel.court.jumps).

src/scripts/fit_court.py runs the check on every shot it fits; this script runs
it on court files that already exist, without refitting (the fit is slow and
summary.csv holds hand-entered visual verdicts). Each flagged sample falls
back to the last consistent sample's H, keeps its own fit as H_fit, and gets
a `jump` record. The check is idempotent: it always starts from each
sample's own fit.

Writes data/derived/court/shot_NNN.json in place (only files that change),
and for each flagged sample a 720p image with the rejected lines (red) and
the fallback (green) in data/qa/events/c4/court_jumps/. Prints the shots
that changed: re-run the camera and every later stage for them.

Usage:
    python src/scripts/check_court_jumps.py [--shots 30 25]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fit_court import check_jumps, jump_constants  # noqa: E402  (session A's court stage)

from padel.court import fit  # noqa: E402
from padel.court.model import model_lines, sample_segment  # noqa: E402
from padel.io.derived import (add_data_argument, candidate_live_shot_ids, derived_dir, qa_dir,  # noqa: E402
                              set_data_dir, source_video)
from padel.io.video import read_frame  # noqa: E402


def jump_qa_dir() -> Path:
    """data/qa/events/c4/court_jumps (or under --data): the rejected and fallback fits drawn."""
    return qa_dir() / "events" / "c4" / "court_jumps"


def draw_lines(image: np.ndarray, H: np.ndarray, colour: tuple[int, int, int]) -> None:
    """The court's model lines through H (image -> court), drawn on a full-resolution frame."""
    for start, end in model_lines().values():
        points = fit.court_to_image(H, sample_segment(start, end, 0.1)).round().astype(np.int32)
        cv2.polylines(image, [points.reshape(-1, 1, 2)], False, colour, 2)


def qa_image(shot_id: int, sample: dict) -> None:
    """720p frame with the rejected fit (red) and the fallback (green)."""
    image = read_frame(source_video(), sample["frame"])
    draw_lines(image, np.array(sample["H_fit"]), (0, 0, 255))
    draw_lines(image, np.array(sample["H"]), (0, 220, 0))
    image = cv2.resize(image, (1280, 720), interpolation=cv2.INTER_AREA)
    jump = sample["jump"]
    text = (f"shot {shot_id} f{sample['frame']}: lines moved {jump['lines_moved_px']} px, picture "
            f"{jump['picture_moved_px']} px; red rejected, green = sample {jump['fallback_frame']}")
    cv2.putText(image, text, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    jump_qa_dir().mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(jump_qa_dir() / f"shot_{shot_id:03d}_{sample['frame']:05d}.jpg"), image)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    changed = []
    for shot_id in args.shots or candidate_live_shot_ids():
        path = derived_dir() / "court" / f"shot_{shot_id:03d}.json"
        if not path.exists():
            continue
        doc = json.loads(path.read_text())
        checked = check_jumps(source_video(), doc["samples"])
        if checked != doc["samples"]:
            doc["samples"] = checked
            doc["meta"]["jump_check"] = jump_constants()
            path.write_text(json.dumps(doc) + "\n")
            changed.append(shot_id)
        for sample in (s for s in checked if "jump" in s):
            qa_image(shot_id, sample)
    print("shots changed:", " ".join(str(s) for s in changed) or "none")


if __name__ == "__main__":
    main()
