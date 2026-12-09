"""Prepare Thursday's review: the plan, the pipeline's current proposals, and the media the page shows.

1. Plan (data/review/plan.json): chosen by rule from the shot list and a
   fixed seed (padel.review.plan), the same every time it is rebuilt.
2. Unless --no-pipeline: re-run the events stages (the court-jump check,
   ball tracks, cameras, the ball's flight in 3D, contacts with the far
   bounces from the rally's structure, rally logs) so the proposals match
   the current code. The flight stage is the slow one (4 to 10 minutes on this Mac).
3. Proposals (data/review/proposals.json): contacts, rally spans, serves,
   tracks (padel.review.proposals).
4. Media (data/review/media/): 3 thumbnails per shot, a 720p H.264 clip of
   every Part 2 pool shot (spares included), crops before/at/after every
   proposed contact, and the Part 3 frames. Every clip's frame timing is
   checked against ffprobe (media/clip_timing.json).

Usage:
    python src/scripts/build_review.py [--no-pipeline]
"""

from __future__ import annotations

import argparse
import subprocess
import sys

from padel.io.derived import (REPO_ROOT, ball_model_name, candidate_live_shot_ids, load_shots, shot_name,
                              source_video)
from padel.io.labels import save_json_atomic
from padel.review import media
from padel.review.plan import make_plan
from padel.review.proposals import build_proposals

REVIEW_DIR = REPO_ROOT / "data" / "review"
MEDIA_DIR = REVIEW_DIR / "media"
# check_court_jumps (session C4) first: it can change a court file, and every later stage reads the court.
# It prints the shots it changed; their players need src/scripts/run_players_assign.py again (pose, minutes per
# shot), which this script does not run. The far-bounce search and the side-wall retype run inside
# detect_contacts.
PIPELINE = (["src/scripts/check_court_jumps.py"], ["src/scripts/build_ball_tracks.py"],
            ["src/scripts/build_cameras.py", "--no-qa"], ["src/scripts/fit_flights.py"],
            ["src/scripts/detect_contacts.py"], ["src/scripts/build_rallies.py"])


def run_pipeline() -> None:
    """The events stages, in order, on every candidate live shot."""
    for command in PIPELINE:
        subprocess.run([sys.executable, str(REPO_ROOT / command[0]), *command[1:]], check=True, cwd=REPO_ROOT)


def build_media(plan: dict, proposals: dict, shots: dict) -> dict:
    """Thumbnails, clips (cut once), crops (redone every time: contacts change) and Part 3 frames; returns clip timing."""
    source, timing = source_video(), {}
    for shot in shots.values():
        if not (MEDIA_DIR / "thumbs" / f"shot_{shot['shot_id']:03d}_2.jpg").exists():
            media.thumbnails(source, shot, MEDIA_DIR / "thumbs")
    for item in plan["part2_order"]:
        shot = shots[item["shot_id"]]
        clip = MEDIA_DIR / "clips" / shot_name(shot["shot_id"], ".mp4")
        if not clip.exists():
            media.cut_clip(source, shot["start_frame"], shot["end_frame"], clip)
        timing[shot["shot_id"]] = media.check_clip_timing(clip, shot["end_frame"] - shot["start_frame"])
        entry = proposals["pool"].get(str(shot["shot_id"]))
        crops = MEDIA_DIR / "crops" / shot_name(shot["shot_id"], "")
        for old in crops.glob("*.jpg"):
            old.unlink()
        if entry and entry["contacts"]:
            media.contact_crops(source, shot, entry["contacts"], crops)
    media.part3_images(source, [row["frame"] for row in plan["part3_frames"]], MEDIA_DIR / "frames")
    return timing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-pipeline", action="store_true", help="use the current events outputs as they are")
    parser.add_argument("--force", action="store_true", help="rebuild even though review answers exist")
    args = parser.parse_args()
    # Answers point at proposals by their index: rebuilt proposals could renumber the contacts under them.
    if (REVIEW_DIR / "answers.json").exists() and not args.force:
        raise SystemExit("data/review/answers.json exists: the review has started, and rebuilding the proposals "
                         "would attach its answers to different contacts. Use --force only to start over.")
    if not args.no_pipeline:
        run_pipeline()
    shots = load_shots()
    plan = make_plan(list(shots.values()), candidate_live_shot_ids())
    save_json_atomic(REVIEW_DIR / "plan.json", plan)
    proposals = build_proposals(plan, shots, ball_model_name())
    timing = build_media(plan, proposals, shots)
    save_json_atomic(MEDIA_DIR / "clip_timing.json", {str(k): v for k, v in timing.items()})
    proposals["meta"]["clip_timing_ok"] = all(t["ok"] for t in timing.values())
    save_json_atomic(REVIEW_DIR / "proposals.json", proposals)
    bad = [k for k, t in timing.items() if not t["ok"]]
    print(f"plan: {len(plan['part2_order'])} pool shots {plan['pool_sizes']}, {len(plan['part3_frames'])} Part 3 frames")
    print(f"clips: {len(timing)}, frame timing ok on all: {not bad} {bad if bad else ''}")
    print("now: python src/scripts/review_server.py   and open http://localhost:8001")


if __name__ == "__main__":
    main()
