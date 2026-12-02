"""Turn each live shot's ball candidates into one ball track (padel.ball.track).

Reads data/derived/ball/<model>/shot_NNN.csv (top-3 heatmap peaks per frame)
and the shot's ok court samples (for the pixel limit on one frame's step),
and writes data/derived/events/ball_tracks/<model>/shot_NNN.csv plus run.json.
The model comes from configs/ball.yaml. Shots without an ok court fit (not
main-camera play) get no track.

Usage:
    python scripts/build_ball_tracks.py [--shots 12 20]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import yaml

from padel.ball import track
from padel.io.ball_candidates import read_candidates
from padel.io.ball_tracks import write_track
from padel.io.derived import (derived_dir, events_dir, REPO_ROOT, candidate_live_shot_ids, load_court_samples,
                              load_shots, shot_name, video_fps)
from padel.io.meta import make_meta

BALL_CONFIG = REPO_ROOT / "configs" / "ball.yaml"


def ball_model() -> str:
    """The ball model chosen in configs/ball.yaml."""
    return yaml.safe_load(BALL_CONFIG.read_text())["model"]


def track_shot(shot: dict, candidates_path: Path, out_path: Path, fps) -> dict | None:
    """Build and write one shot's track; returns its summary, or None without a court fit."""
    _, homographies = load_court_samples(shot["shot_id"])
    if not homographies:
        return None
    # The main camera barely moves within a shot, so one limit per shot, from the median H.
    limit = track.max_step_px(np.median(np.stack(homographies), axis=0), fps)
    candidates = read_candidates(candidates_path) if candidates_path.exists() else {}
    rows = track.build_track(shot["start_frame"], shot["end_frame"], candidates, limit)
    write_track(out_path, rows)
    return {"frames": len(rows), "max_step_px": round(limit, 1),
            "detected": sum(r["source"] == track.DETECTED for r in rows),
            "interpolated": sum(r["source"] == track.INTERPOLATED for r in rows),
            "frames_with_candidates": len(candidates)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*", help="shot ids (default: every candidate live shot)")
    args = parser.parse_args()

    model, fps, shots = ball_model(), video_fps(), load_shots()
    out_dir = events_dir() / "ball_tracks" / model
    started, summaries, skipped = time.perf_counter(), {}, []
    for shot_id in args.shots or candidate_live_shot_ids():
        summary = track_shot(shots[shot_id], derived_dir() / "ball" / model / shot_name(shot_id, ".csv"),
                             out_dir / shot_name(shot_id, ".csv"), fps)
        if summary is None:
            skipped.append(shot_id)
        else:
            summaries[shot_id] = summary
    seconds = time.perf_counter() - started
    frames = sum(s["frames"] for s in summaries.values())
    constants = {name: getattr(track, name) for name in ("MAX_BALL_SPEED_MPS", "STEP_MARGIN", "NO_BALL_SCORE",
                                                         "SWITCH_COST", "MOTION_WEIGHT", "MIN_RUN_FRAMES",
                                                         "MAX_GAP_FRAMES")}
    meta = make_meta(ball_model=model, constants=constants)
    run = {"meta": meta, "device": "cpu", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1) if seconds else None,
           "skipped_no_court_fit": skipped, "shots": summaries}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    print(f"{len(summaries)} shots, {frames} frames in {seconds:.1f} s; skipped (no court fit): {skipped}")


if __name__ == "__main__":
    main()
