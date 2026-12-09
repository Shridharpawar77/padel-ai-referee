"""Run the heavy perception jobs one after another, each resumable, with a log per job.

Order (one heavy model at a time, because the Mac has 16 GB of memory):
    1. players_detect      src/scripts/run_players_detect.py         RF-DETR + ByteTrack, all live shots
    2. ball_wasb_live      src/scripts/run_ball.py wasb_tennis live   WASB on all live shots
    3. players_assign      src/scripts/run_players_assign.py         court filter, slots, RTMPose
    4. ball_tracknetv3_live src/scripts/run_ball.py tracknetv3 live   TrackNetV3 on all live shots
Each job skips shots it has already finished, so the queue can be run again
after a crash and only the missing work is done. Logs go to logs/<job>.log.
A job that fails stops the queue (its log says why).

Usage:
    python src/scripts/run_perception_queue.py [--from JOB]
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time

from padel import paths

REPO_ROOT = paths.ROOT
JOBS = [
    ("players_detect", ["src/scripts/run_players_detect.py"]),
    ("ball_wasb_live", ["src/scripts/run_ball.py", "--model", "wasb_tennis", "--shots", "live"]),
    ("players_assign", ["src/scripts/run_players_assign.py"]),
    ("ball_tracknetv3_live", ["src/scripts/run_ball.py", "--model", "tracknetv3", "--shots", "live"]),
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="start", choices=[name for name, _ in JOBS], default=JOBS[0][0])
    args = parser.parse_args()
    names = [name for name, _ in JOBS]
    (REPO_ROOT / "logs").mkdir(exist_ok=True)
    for name, command in JOBS[names.index(args.start):]:
        started = time.time()
        print(f"{time.strftime('%H:%M:%S')} start {name}", flush=True)
        with (REPO_ROOT / "logs" / f"{name}.log").open("a") as log:
            result = subprocess.run([sys.executable, *command], cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT)
        print(f"{time.strftime('%H:%M:%S')} end {name}: exit {result.returncode}, "
              f"{(time.time() - started) / 60:.1f} min", flush=True)
        if result.returncode != 0:
            sys.exit(result.returncode)


if __name__ == "__main__":
    main()
