"""Version 2 preview on one demo clip (session K): session I's whole-rally fit, unchanged, for the page's side view.

Not scored. Runs src/scripts/v2_preview.py's own steps (its knots, chains, start guesses and padel.v2.rally_fit's
solve_chain, with the same budgets) on any demo clip, and writes data/demo_v2/<clip>.json after every chain, so a
run stopped at its time limit keeps the chains it finished ("finished": false). Per flight: its knots, its path
(m, one point per clip frame), the side view's own checks (padel.viz.side_view.ClipContacts.check) and the
solver's reprojection RMS (px, quarter-frame tolerance). Reads the demo page data and the frozen derived cameras,
read only.

Usage:
    python src/scripts/v2_demo_fit.py shot_020
    python src/scripts/v2_demo_fit.py shot_032 --reuse-session-i    # session I's stored dev 32 fit, no solve
    python src/scripts/v2_demo_fit.py shot_018 --out data/demo_v2/shot_018.full.json   # beside an earlier partial fit
"""

from __future__ import annotations

import argparse
import json
import multiprocessing
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package; reuse session I's steps
import v2_preview as v2  # noqa: E402

from padel import paths
from padel.io.derived import set_derived_dir  # noqa: E402
from padel.v2 import rally_fit as rf  # noqa: E402
from padel.viz.side_view import ClipContacts  # noqa: E402

REPO = paths.ROOT
OUT_DIR = REPO / "data" / "demo_v2"
DEMO_DATA = paths.DEMO / "data"
# Each video's cameras sit in its own run's derived folder (src/scripts/camera_check.py); Rotterdam's is the default.
KUWAIT_DERIVED = REPO / "data" / "runs" / "kuwait_2026" / "derived"


def load_clip(clip_id: str, data: Path = DEMO_DATA) -> tuple[dict, dict, dict]:
    """The clip's entry in clips.json, its overlay.json and its events.json (demo page data, or an app run's)."""
    clip = next(c for c in json.loads((data / "clips.json").read_text())["clips"] if c["id"] == clip_id)
    return (clip, json.loads((data / clip_id / "overlay.json").read_text()),
            json.loads((data / clip_id / "events.json").read_text()))


def knot_source(knot: rf.Knot, asserted: set[int], turns: set[int], inserted: set[int]) -> str:
    """Where a knot came from: an asserted contact of the rally log, a sharp turn of the track, a missed
    contact the fit inserted, or a chain's first or last detection."""
    if knot.frame in inserted:
        return "inserted"
    if knot.frame in asserted:
        return "asserted"
    return "turn" if knot.frame in turns else "chain_end"


def flight_record(flight: rf.Flight, obs: rf.Observations, contacts: ClipContacts) -> dict:
    """One fitted flight for the page: its knots, its per-frame path (m), the side view's failed checks and the
    solver's reprojection RMS over its detections (px)."""
    misses = rf.flight_misses(flight, obs)
    return {"first": flight.start.frame, "last": flight.end.frame, "from": flight.start.kind,
            "to": flight.end.kind, "detections": int(len(misses)),
            "solver_rms_px": round(float(np.sqrt(np.mean(misses ** 2))), 2) if len(misses) else None,
            "failed": contacts.check(flight.positions, flight.start.frame, obs.fps),
            "points_m": np.round(flight.positions, 3).tolist()}


def solve_one(job: tuple) -> tuple:
    """One chain's solve (a worker's job): (chain index, flights, solver info, inserted frames, seconds)."""
    index, chain, obs, guesses, candidates = job
    started = time.time()
    flights, info, inserted = rf.solve_chain(chain, obs, guesses, v2.CHAIN_MAX_EVALS, candidates)
    return index, flights, info, inserted, round(time.time() - started, 1)


def solved_chains(chains: list, obs, guesses: dict, candidates: list[int], workers: int):
    """Each chain's solve as it finishes: in order with one worker (session K's run), in any order with more.
    Chains share no unknown, so each is its own problem and the order changes no result."""
    jobs = [(k, chain, obs, guesses, candidates) for k, chain in enumerate(chains)]
    if workers <= 1:
        yield from map(solve_one, jobs)
        return
    with multiprocessing.Pool(workers) as pool:
        yield from pool.imap_unordered(solve_one, jobs)


def run(clip_id: str, path: Path, data: Path = DEMO_DATA, workers: int = 1) -> None:
    """Fit every chain of the clip's rally and rewrite the output file (path) after each, chains in frame order.
    data: the demo data folder (an app run's, session M); workers: chains solved at once."""
    clip, overlay, events = load_clip(clip_id, data)
    obs = v2.observations(clip, overlay)
    # The rally log's rows only: session K's fits were made before session L added the play before the log.
    rows = [r for r in events["rows"] if not r.get("before_log")]
    candidates = [r["frame"] for r in rows if r["event"] == "contact"]
    knots = [v2.contact_knot(r) for r in rows
             if r["event"] == "contact" and (r.get("event_p") or 0.0) >= v2.MIN_ANCHOR_P]
    turns = v2.turn_frames(overlay, candidates)
    chains = v2.chains_of(obs, knots, turns)
    guesses = v2.start_guesses([k for chain in chains for k in chain], rows, overlay)
    contacts = ClipContacts(rows, {e["frame"]: e["players"] for e in overlay["players"]})
    out = {"clip": clip_id, "method": "session I's version 2 fit (scripts/v2_preview.py), unchanged; not scored",
           "chain_max_evals": v2.CHAIN_MAX_EVALS, "logged_candidates": candidates,
           "asserted": [k.frame for k in knots], "turns": turns, "chains_total": len(chains),
           "chains": [], "seconds": 0.0, "finished": False}
    start = time.time()
    for index, flights, info, inserted, seconds in solved_chains(chains, obs, guesses, candidates, workers):
        chain = chains[index]
        final_knots = [flights[0].start] + [f.end for f in flights]
        out["chains"].append({
            "first": chain[0].frame, "last": chain[-1].frame, "seconds": seconds,
            "rms_px": info["rms_px"], "evaluations": info["evaluations"], "status": info["status"],
            "worst_violation_m": info["worst_violation_m"], "inserted": sorted(inserted),
            "knots": [{"frame": k.frame, "kind": k.kind,
                       "source": knot_source(k, set(out["asserted"]), set(turns), set(inserted))}
                      for k in final_knots],
            "flights": [flight_record(f, obs, contacts) for f in flights]})
        out["chains"].sort(key=lambda c: c["first"])
        out["seconds"] = round(time.time() - start, 1)
        out["finished"] = len(out["chains"]) == len(chains)
        path.write_text(json.dumps(out) + "\n")
        print(f"{clip_id}: chain {index + 1} ({len(out['chains'])} of {len(chains)} done) in {seconds} s, "
              f"{len(flights)} flights, rms {info['rms_px']} px", flush=True)
    if not chains:
        out["finished"] = True
        path.write_text(json.dumps(out) + "\n")


def reuse_session_i() -> None:
    """Dev shot 32's fit as session I left it (docs/v2_preview.json; its inputs, the clip's contacts, track and
    flights, are unchanged since) in this script's format. Session I kept no per-flight solver RMS (None)."""
    numbers = json.loads((REPO / "docs" / "v2_preview.json").read_text())
    clip, overlay, events = load_clip(numbers["clip"])
    rows = events["rows"]
    candidates = [r["frame"] for r in rows if r["event"] == "contact"]
    asserted = [r["frame"] for r in rows if r["event"] == "contact" and (r.get("event_p") or 0.0) >= v2.MIN_ANCHOR_P]
    inserted, turns = set(numbers["knots"]["inserted_frames"]), v2.turn_frames(overlay, candidates)
    chains, info = [], numbers["version2"]
    for path in info["paths"]:            # a chain's flights follow on: one ends where the next starts
        if not chains or chains[-1][-1]["last"] != path["first"]:
            chains.append([])
        chains[-1].append({**path, "detections": None, "solver_rms_px": None})
    out = {"clip": numbers["clip"], "method": "session I's run (docs/v2_preview.json), reused; not scored",
           "chain_max_evals": v2.CHAIN_MAX_EVALS, "logged_candidates": candidates, "asserted": asserted,
           "turns": turns, "chains_total": len(chains), "seconds": info["seconds"], "finished": True, "chains": []}
    for flights, evaluations, status in zip(chains, info["evaluations"], info["status"]):
        knots = [rf.Knot(flights[0]["first"], flights[0]["from"])] + [rf.Knot(f["last"], f["to"]) for f in flights]
        out["chains"].append({"first": flights[0]["first"], "last": flights[-1]["last"], "seconds": None,
                              "rms_px": None, "evaluations": evaluations, "status": status,
                              "inserted": sorted(inserted & {k.frame for k in knots}),
                              "knots": [{"frame": k.frame, "kind": k.kind,
                                         "source": knot_source(k, set(asserted), set(turns), inserted)} for k in knots],
                              "flights": flights})
    (OUT_DIR / f"{numbers['clip']}.json").write_text(json.dumps(out) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip", help="a demo clip id, e.g. shot_020")
    parser.add_argument("--out", type=Path, default=None,
                        help="output file (default data/demo_v2/<clip>.json)")
    parser.add_argument("--reuse-session-i", action="store_true",
                        help="dev shot 32 only: write session I's stored fit in this script's format, no solve")
    parser.add_argument("--data", type=Path, default=DEMO_DATA, help="demo data folder (an app run's: session M)")
    parser.add_argument("--derived", type=Path, help="that run's derived folder (default: by the clip id)")
    parser.add_argument("--workers", type=int, default=1, help="chains solved at once (session K: 1)")
    args = parser.parse_args()
    if args.derived:
        set_derived_dir(args.derived)
    elif args.clip.startswith("kuwait_"):
        set_derived_dir(KUWAIT_DERIVED)
    out = args.out or OUT_DIR / f"{args.clip}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.reuse_session_i:
        reuse_session_i()
    else:
        run(args.clip, out, args.data, args.workers)


if __name__ == "__main__":
    main()
