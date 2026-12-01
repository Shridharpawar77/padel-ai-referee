"""QA: a 720p video of one bake-off stretch with each model's rank-1 ball candidate drawn.

WASB (tennis) in green, TrackNetV3 in red; each marker shows the heatmap
score. Candidates with score below --min-score are drawn hollow. Writes
data/qa/ball_<stretch_id>.mp4.

Usage:
    python scripts/qa_ball_video.py s1 [--min-score 0.5]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2

from padel.io.ball_candidates import read_candidates
from padel.io.video import iter_frames

REPO_ROOT = Path(__file__).resolve().parents[1]
DERIVED = REPO_ROOT / "data" / "derived"
MODELS = {"wasb_tennis": (0, 255, 0), "tracknetv3": (0, 0, 255)}   # BGR colours
OUT_SIZE = (1280, 720)
SCALE = OUT_SIZE[0] / 1920


def draw_candidate(image, x: float, y: float, score: float, colour, label: str, min_score: float) -> None:
    """A circle at the candidate (filled if score >= min_score) and its score."""
    centre = (int(round(x * SCALE)), int(round(y * SCALE)))
    cv2.circle(image, centre, 9, colour, -1 if score >= min_score else 2)
    cv2.putText(image, f"{label} {score:.2f}", (centre[0] + 12, centre[1] - 8),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stretch_id")
    parser.add_argument("--min-score", type=float, default=0.5)
    args = parser.parse_args()
    stretches = json.loads((DERIVED / "bakeoff_stretches.json").read_text())["stretches"]
    stretch = next(s for s in stretches if s["stretch_id"] == args.stretch_id)
    video = REPO_ROOT / json.loads((DERIVED / "shots.json").read_text())["video"]
    candidates = {m: read_candidates(DERIVED / "ball" / m / f"shot_{stretch['shot_id']:03d}.csv") for m in MODELS}

    out = REPO_ROOT / "data" / "qa" / f"ball_{args.stretch_id}.mp4"
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), 30000 / 1001, OUT_SIZE)
    for index, frame in iter_frames(video, stretch["start_frame"], stretch["end_frame"]):
        image = cv2.resize(frame, OUT_SIZE, interpolation=cv2.INTER_AREA)
        for model, colour in MODELS.items():
            peaks = candidates[model].get(index, [])
            if peaks:
                draw_candidate(image, *peaks[0], colour, model.split("_")[0], args.min_score)
        cv2.putText(image, f"{args.stretch_id} frame {index}  green WASB, red TrackNetV3 (rank 1)",
                    (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        writer.write(image)
    writer.release()


if __name__ == "__main__":
    main()
