"""The whole-rally fit for an app run's clips, after its results are already open (session M; display only).

For each clip of <run>/demo/data/clips.json, the longest first (session S: a run has a clip for every rally now,
and the longest rallies gain most from the fit):
1. session K's fit (src/scripts/v2_demo_fit.py, its maths unchanged) into <run>/fits/<clip>.json, with up to
   FIT_WORKERS of its chains solved at once, stopped at FIT_LIMIT_S; v2_demo_fit.py writes the file after every
   chain, so a fit stopped at its limit keeps the chains it finished ("finished": false), and the page's caption
   says "The fit covers part of this rally.";
2. the clip's page data again (refresh_display.refresh_clip), because the serve check reads the fit's points, as
   the demo's did when its fits existed;
3. K3's side_view_v2 block (v2_page_block.build_block) into overlay.json: the side view and the 3D view then
   offer the fit under their "Flights" switch, with K3's caption.
Session L's rebuilt view is not made for uploads: it took 6 to 40 minutes per clip after the fit (docs/decisions.md,
session M).

Progress goes to <run>/fit_state.json: {"state": "running" | "done", "limit_s", "clips": {id: {...}}}.

Usage:
    python src/scripts/run_fit.py --run data/uploads/<id> [--limit-s 900] [--workers 4]
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from padel import paths

REPO = paths.ROOT
# Each clip's fit stops after this long: the brief's start, 15 minutes. With 4 chains at once on this Mac, eval 20's
# fit (11 chains) took 592 s and dev 80's finished 3 of its 4 chains (docs/decisions.md, session M).
FIT_LIMIT_S = 15 * 60
FIT_WORKERS = 4                    # chains solved at once: leaves this Mac's other cores to the next upload
FIT_NICENESS = 10                  # the fit yields the CPU to a pipeline run that starts meanwhile
STOP_GRACE_S = 5.0
# One BLAS thread per solving process: the workers are the parallelism (as sessions K and L ran their fits).
ONE_THREAD = {"OMP_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
              "MKL_NUM_THREADS": "1"}


def write_state(run: Path, state: dict) -> None:
    """<run>/fit_state.json, replaced whole (written to a temporary file first, so a reader never sees half)."""
    temporary = run / "fit_state.json.tmp"
    temporary.write_text(json.dumps(state, indent=1) + "\n")
    temporary.replace(run / "fit_state.json")


def fit_clip(run: Path, clip_id: str, limit_s: float, workers: int) -> dict:
    """Run v2_demo_fit.py on one clip in its own process group, stopped at limit_s; returns what it left."""
    out = run / "fits" / f"{clip_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with (run / "fits" / f"{clip_id}.log").open("w") as log:
        process = subprocess.Popen(
            [sys.executable, str(paths.SCRIPTS / "v2_demo_fit.py"), clip_id, "--data", str(run / "demo" / "data"),
             "--derived", str(run / "derived"), "--out", str(out), "--workers", str(workers)],
            cwd=REPO, env={**os.environ, **ONE_THREAD}, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        timed_out = False
        try:
            process.wait(timeout=limit_s)
        except subprocess.TimeoutExpired:          # the time limit: stop the fit and every worker it started
            stop_group(process)
            timed_out = True
    fit = json.loads(out.read_text()) if out.exists() else None
    return {"seconds": round(time.time() - started), "stopped_at_limit": timed_out, "exit_code": process.returncode,
            "chains": None if fit is None else f"{len(fit['chains'])} of {fit['chains_total']}",
            "finished": bool(fit and fit["finished"])}


def stop_group(process: subprocess.Popen) -> None:
    """SIGTERM to the process group, then SIGKILL to whatever is left after STOP_GRACE_S."""
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=STOP_GRACE_S)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):  # the group has already stopped (macOS: PermissionError)
        pass
    process.wait()


def show_fit(run: Path, clip: dict) -> None:
    """The clip's page data with its fit: the serve check again, then the side_view_v2 block (as the demo's)."""
    from refresh_display import refresh_clip       # the page's modules, loaded only when a fit is there to show
    from v2_page_block import build_block
    from padel.io.derived import set_derived_dir
    from padel.io.labels import save_json_atomic
    from padel.viz.v2_display import RMS_BOUND_PX
    data, fits = run / "demo" / "data", run / "fits"
    refresh_clip(clip, data, run / "derived", fits)
    set_derived_dir(run / "derived")
    block, _ = build_block(clip, RMS_BOUND_PX, data, fits)
    overlay = json.loads((data / clip["id"] / "overlay.json").read_text())
    overlay["side_view_v2"] = block
    save_json_atomic(data / clip["id"] / "overlay.json", overlay)


def fit_order(clips: list[dict]) -> list[dict]:
    """The clips the fit works on, the longest first (equal lengths keep clips.json's order)."""
    return sorted(clips, key=lambda clip: -clip["n_frames"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, required=True, help="the app run's folder")
    parser.add_argument("--limit-s", type=float, default=FIT_LIMIT_S, help="each clip's time limit (s)")
    parser.add_argument("--workers", type=int, default=FIT_WORKERS)
    args = parser.parse_args()
    os.nice(FIT_NICENESS)
    run = args.run.resolve()
    clips = json.loads((run / "demo" / "data" / "clips.json").read_text())["clips"]
    state = {"state": "running", "limit_s": args.limit_s, "clips": {c["id"]: {"state": "waiting"} for c in clips}}
    for clip in fit_order(clips):
        state["clips"][clip["id"]] = {"state": "fitting", "started": time.time()}
        write_state(run, state)
        result = fit_clip(run, clip["id"], args.limit_s, args.workers)
        has_rally = bool(json.loads((run / "demo" / "data" / clip["id"] / "events.json").read_text())["rallies"])
        shown = result["chains"] is not None and has_rally
        if shown:
            show_fit(run, clip)
        state["clips"][clip["id"]] = {**result, "state": "shown" if shown else "nothing to show"}
        write_state(run, state)
    state["state"] = "done"
    write_state(run, state)


if __name__ == "__main__":
    main()
