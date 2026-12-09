"""Fit the ball's flight in 3D between contacts for every live shot (padel.ball.flight_run).

Reads C2's ball tracks (src/scripts/build_ball_tracks.py), the raw top-3 ball
candidates, the cameras (src/scripts/build_cameras.py), court samples and
players. Writes, per shot,
- data/derived/events/flights/shot_NNN.json: segments with their fits,
  contacts with their joint fits (type by fit, refined time, 3D point and
  the cost of every type), and the rejected reflections;
- data/derived/events/flight_tracks/<model>/shot_NNN.csv: the track after
  reflections are removed, gaps filled from flights where they fit;
and flights/run.json with the stage's speed. Shots run in parallel on all
but 3 CPU cores (the fits are pure NumPy and SciPy on the CPU).

--pipeline-version 1.4 (session U, after the freeze; not the default, not on the page or in the app) fills the
rebuilt track's gaps from TrackNetV3's peaks (padel.ball.gap_fill) before the second pass. Run it on its own
--data folder: it must never overwrite the default's files.

Usage:
    python src/scripts/fit_flights.py [--shots 30 32] [--workers 7] [--pipeline-version 1.4 --data data/v1_4]
"""

from __future__ import annotations

import os

# One BLAS thread per worker process. The fits are many small matrix products;
# with NumPy's default (a thread per core in every process) 8 workers drove
# the load above 90 on 10 cores and the run took twice as long. Set before
# NumPy is imported.
for variable in ("VECLIB_MAXIMUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(variable, "1")

import argparse  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402
from collections import Counter  # noqa: E402
from multiprocessing import Pool  # noqa: E402

from padel.ball import contact_fit, flight, flight_shot, gap_fill, reflections  # noqa: E402
from padel.ball.flight_run import flight_track_path, flights_path, load_shot, process_shot  # noqa: E402
from padel.io.ball_tracks import write_track  # noqa: E402
from padel.io.derived import (add_data_argument, ball_model_name, candidate_live_shot_ids, events_dir,  # noqa: E402
                              set_data_dir)
from padel.io.meta import make_meta  # noqa: E402

# Leave a few cores free: another session may be working on this Mac.
DEFAULT_WORKERS = max(1, (os.cpu_count() or 2) - 3)

CONSTANTS = {flight: ("DRAG_PER_M", "DRAG_COEFFICIENT", "MAX_STEP_S", "LOSS_SCALE_PX", "INLIER_PX",
                      "TIME_TOLERANCE_FRAMES", "MAX_SPEED_MPS", "MAX_HEIGHT_M", "COURT_MARGIN_M", "START_DEPTHS",
                      "MIN_GOOD_FRAMES", "STRAIGHT_MAX_PX", "MAX_POSITION_SIGMA_M", "COURT_PENALTY_PX_PER_M",
                      "GOOD_RMS_PX", "GOOD_INLIER_SHARE"),
             contact_fit: ("TAU_EDGE_FRAMES", "MIN_SIDE_FRAMES", "MIN_JOINT_FRAMES", "MAX_HIT_HEIGHT_M",
                           "PRIOR_BONUS", "PHYSICS_SIGMAS", "HIT_REACH_SIGMA_M", "HIT_REACH_M"),
             flight_shot: ("MIN_FIT_FRAMES", "MAX_GAP_IN_SEGMENT", "MAX_FLIGHT_FILL_FRAMES", "TYPE_SURE_WEIGHT",
                           "BEHIND_WALL_RMS_RATIO", "BEHIND_WALL_GLASS_SHARE", "MIN_SPLIT_SIDE_FRAMES", "WRIST_REACH_M",
                           "MAX_SPLIT_DEPTH"),
             reflections: ("MIRROR_RADIUS_PX", "BALL_RADIUS_PX", "MIN_SEPARATION_PX", "MAX_WALL_DISTANCE_M")}


FILL_CONSTANTS = ("FILL_MODEL", "FILL_MIN_SCORE", "FILL_MAX_GAP_FRAMES", "SAME_REFLECTION_PX")


def constants(pipeline_version: str = gap_fill.DEFAULT_PIPELINE_VERSION) -> dict:
    """Every threshold of the flight stage, for the output meta; version 1.4's gap fill's too when it runs."""
    found = {name: getattr(module, name) for module, names in CONSTANTS.items() for name in names}
    if pipeline_version == gap_fill.FILL_VERSION:
        found |= {"pipeline_version": pipeline_version,
                  **{f"gap_fill.{name}": str(getattr(gap_fill, name)) for name in FILL_CONSTANTS}}
    return found


def run_one(job: tuple[int, str, str]) -> dict | None:
    """Fit one shot and write its two files; returns its counts, or None without a track or court fit.

    job: (shot id, ball model, pipeline version)."""
    shot_id, model, pipeline_version = job
    data = load_shot(shot_id, model, pipeline_version)
    if data is None:
        return None
    started = time.perf_counter()
    body, rows, _ = process_shot(data)
    seconds = time.perf_counter() - started
    body = {"meta": make_meta(ball_model=model, constants=constants(pipeline_version)), **body}
    flights_path(shot_id).parent.mkdir(parents=True, exist_ok=True)
    flights_path(shot_id).write_text(json.dumps(body, indent=1) + "\n")
    write_track(flight_track_path(shot_id, model), rows)
    return {"shot_id": shot_id, "frames": len(rows), "seconds": round(seconds, 2),
            "reflections": len(body["reflections"]), "contacts": len(body["contacts"]),
            "joint_good": body["second_pass"]["joint_good"], "sources": body["track_sources"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    parser.add_argument("--pipeline-version", choices=[gap_fill.DEFAULT_PIPELINE_VERSION, gap_fill.FILL_VERSION],
                        default=gap_fill.DEFAULT_PIPELINE_VERSION)
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    model = ball_model_name()
    jobs = [(shot_id, model, args.pipeline_version) for shot_id in (args.shots or candidate_live_shot_ids())]
    started = time.perf_counter()
    # Each worker process starts with the default data folder: point it at this run's too.
    with Pool(args.workers, initializer=set_data_dir, initargs=(args.data,)) as pool:
        done = [r for r in pool.map(run_one, jobs, chunksize=1) if r is not None]
    seconds = time.perf_counter() - started
    frames = sum(r["frames"] for r in done)
    sources = Counter()
    for r in done:
        sources.update(r["sources"])
    run = {"meta": make_meta(ball_model=model, constants=constants(args.pipeline_version)),
           "device": f"cpu ({args.workers} processes)", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1) if seconds else None,
           "cpu_seconds": round(sum(r["seconds"] for r in done), 1), "track_sources": dict(sources), "shots": done}
    out = events_dir() / "flights" / "run.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(run, indent=1) + "\n")
    print(f"{len(done)} shots, {frames} frames in {seconds:.1f} s ({run['fps']} fps on {args.workers} processes); "
          f"reflections {sum(r['reflections'] for r in done)}; good joint fits {sum(r['joint_good'] for r in done)} "
          f"of {sum(r['contacts'] for r in done)} contacts; track sources {dict(sources)}")


if __name__ == "__main__":
    main()
