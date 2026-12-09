"""Run the whole frozen pipeline on any video into its own data folder, ending with the demo data for its clips.

Every stage is the same script the Rotterdam run used, pointed at the run's
folder with --data (padel.io.derived.set_data_dir). What differs for another
video, and why:
- the court fit ignores the Rotterdam clicked references, and the camera
  summary ignores the Rotterdam visual verdicts (both are keyed by Rotterdam
  frames and shot ids); src/scripts/apply_court_verdicts.py is not run;
- the live shots are the pre-label rule's (padel.io.derived.candidate_live_shot_ids):
  the dev-trained shot classifier is not saved as a model to apply elsewhere;
- the demo clips follow D's rule with every shot unseen and the court fit
  judged by its own check (padel.viz.clips), written to <data>/demo/ with ids
  prefixed, never into the page's src/demo/.
The learned steps and calibration in src/configs/calibration.yaml apply as they
are (frozen). Each stage's wall time goes to <data>/run_video.json, for the
end-to-end speed.

Usage:
    python src/scripts/run_video.py --video data/external/kuwait_2026/FqOTXaY-i_w_060-240s.mp4 \\
        --data data/runs/kuwait_2026 --prefix kuwait_ [--from fit_court] [--workers 4]
The video must be a constant-rate file whose container frame count is the
number of frames it decodes (src/scripts/download.py --kuwait shows how).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from padel import paths

REPO_ROOT = paths.ROOT
DEFAULT_FLIGHT_WORKERS = 4         # the flight stage's processes: leaves cores free on a shared Mac


def stages(video: Path, data: Path, prefix: str, workers: int,
           court_fallback: bool = False) -> list[tuple[str, list[str]]]:
    """(name, script and arguments) of every stage, in order. court_fallback adds fit_court.py's --court-fallback
    (the web app's runs, src/scripts/run_clip.py; off here by default, so a re-run gives the frozen outputs)."""
    on = ["--data", str(data)]
    fallback = ["--court-fallback"] if court_fallback else []
    return [
        ("detect_shots", ["detect_shots.py", "--video", str(video), *on]),
        ("shot_features", ["shot_features.py", *on]),
        ("prelabel_shots", ["prelabel_shots.py", *on]),
        ("fit_court", ["fit_court.py", "--no-click-references", *fallback, *on]),
        ("check_court_jumps", ["check_court_jumps.py", *on]),
        ("players_detect", ["run_players_detect.py", *on]),
        ("ball_wasb", ["run_ball.py", "--model", "wasb_tennis", "--shots", "live", *on]),
        ("players_assign", ["run_players_assign.py", *on]),
        ("ball_tracks", ["build_ball_tracks.py", *on]),
        ("cameras", ["build_cameras.py", "--no-verdicts", *on]),
        ("flights", ["fit_flights.py", "--workers", str(workers), *on]),
        ("contacts", ["detect_contacts.py", *on]),
        ("rallies", ["build_rallies.py", *on]),
        ("identities", ["build_identities.py", *on]),
        ("scouting", ["build_scouting.py", *on]),
        ("demo", ["build_demo.py", "--data", str(data), "--with-c3", "--demo-out", str(data / "demo"),
                  "--prefix", prefix, "--unseen"]),
    ]


def run_stage(name: str, command: list[str]) -> float:
    """Run one stage script from the repo root; returns its wall time in seconds. A failure stops the run."""
    started = time.perf_counter()
    print(f"== {name}: {' '.join(command)}", flush=True)
    subprocess.run([sys.executable, str(paths.SCRIPTS / command[0]), *command[1:]], check=True,
                   cwd=REPO_ROOT)
    return round(time.perf_counter() - started, 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True, help="this run's data folder (derived/, qa/, demo/)")
    parser.add_argument("--prefix", required=True, help="clip id prefix for the demo data, e.g. kuwait_")
    parser.add_argument("--from", dest="start", help="resume at this stage (earlier outputs are kept)")
    parser.add_argument("--to", dest="stop", help="stop after this stage (to time the first stages only)")
    parser.add_argument("--workers", type=int, default=DEFAULT_FLIGHT_WORKERS)
    parser.add_argument("--court-fallback", action="store_true",
                        help="the web app's second court fit on shots the frozen fit found no court on (session N)")
    args = parser.parse_args()
    video, data = args.video.resolve(), args.data.resolve()
    if data == (REPO_ROOT / "data").resolve():
        sys.exit("--data must be a new folder: data/ holds the frozen Rotterdam run")
    all_stages = stages(video, data, args.prefix, args.workers, args.court_fallback)
    names = [name for name, _ in all_stages]
    todo = all_stages[names.index(args.start):] if args.start else all_stages
    if args.stop:
        todo = todo[:[name for name, _ in todo].index(args.stop) + 1]
    data.mkdir(parents=True, exist_ok=True)
    log_path = data / "run_video.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {"video": str(video), "stages": {}}
    for name, command in todo:
        log["stages"][name] = run_stage(name, command)
        log_path.write_text(json.dumps(log, indent=1) + "\n")
    log["total_seconds"] = round(sum(log["stages"].values()), 1)
    log_path.write_text(json.dumps(log, indent=1) + "\n")
    print(f"done in {log['total_seconds']} s; stage times in {log_path}")


if __name__ == "__main__":
    main()
