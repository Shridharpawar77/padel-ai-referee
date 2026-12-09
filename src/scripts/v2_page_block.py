"""Put the whole-rally fit (version 2 preview) on the demo page: overlay.json's "side_view_v2" block (session K2).

Display only, not scored. Per clip it reads the fit (data/demo_v2/<clip>.full.json when that run solved at least
as many chains as data/demo_v2/<clip>.json, else the latter), recomputes every flight's reprojection RMS from its
stored path (padel.viz.v2_display.path_rms_px; dev 32's stored fit has none) against the page's detections and
the frozen cameras (read only), and keeps each flight's path, failed checks, RMS and whether it is drawn
(RMS_BOUND_PX). Session K3 adds the "fill": the checked flights and inferred arcs cut to the frames the fit's drawn
flights leave empty, which the page draws there. Prints, per clip, the QA numbers for the checked flights and the
whole-rally fit (the checked flights' RMS measured the same way as the fit's).

Usage:
    python src/scripts/v2_page_block.py [--clips shot_080 ...] [--bound 12] [--write]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package; reuse session I's steps
import v2_preview as v2  # noqa: E402

from padel import paths
from padel.io.derived import set_derived_dir  # noqa: E402
from padel.io.labels import save_json_atomic  # noqa: E402
from padel.viz import v2_display as vd  # noqa: E402

REPO = paths.ROOT
DEMO_DATA = paths.DEMO / "data"
FITS = REPO / "data" / "demo_v2"
KUWAIT_DERIVED = REPO / "data" / "runs" / "kuwait_2026" / "derived"
# Written into page data, so it keeps the wording of the committed overlay.json files (before session W's move).
METHOD = ("version 2 preview: session I's whole-rally fit (scripts/v2_demo_fit.py), unchanged; display only, "
          "not scored")


def load_fit(clip_id: str, fits_dir: Path = FITS) -> tuple[dict, str]:
    """The clip's fit, preferring a later full run (<clip>.full.json) that solved at least as many chains."""
    fit = json.loads((fits_dir / f"{clip_id}.json").read_text())
    full_path = fits_dir / f"{clip_id}.full.json"
    if full_path.exists():
        full = json.loads(full_path.read_text())
        if len(full["chains"]) >= len(fit["chains"]):
            return full, full_path.name
    return fit, f"{clip_id}.json"


def chain_flights(chain: dict, obs, bound: float) -> list[dict]:
    """One chain's flights for the page, each with its RMS recomputed from its stored path."""
    flights = []
    for k, flight in enumerate(chain["flights"]):
        seen = vd.flight_detections(obs.frames, flight["first"], flight["last"], k == len(chain["flights"]) - 1)
        rms = vd.path_rms_px(flight["points_m"], flight["first"], seen, obs.frames, obs.pixels, obs.P)
        flights.append(vd.page_flight(flight, rms, bound) | {"solver_rms_px": flight.get("solver_rms_px")})
    return flights


def checked_paths(overlay: dict) -> tuple[list[dict], list[dict]]:
    """Today's drawn checked flights (passed every check of session G's side view) and inferred arcs."""
    flights, checks = overlay.get("flights", []), overlay["side_view"]["checks"]
    drawn = [f for f, c in zip(flights, checks) if f.get("points_m") and not c["failed"]]
    return drawn, overlay["side_view"]["inferred"]


def same_way_rms(flight: dict, obs) -> float | None:
    """A checked flight's RMS (px) measured as the fit's are (padel.viz.v2_display.path_rms_px), so the caption
    compares like with like; the overlay's own rms_px is the C3 flight fit's residual."""
    seen = vd.flight_detections(obs.frames, flight["first"], flight["last"], True)
    return vd.path_rms_px(flight["points_m"], flight["first"], seen, obs.frames, obs.pixels, obs.P)


def rejected_by_check(failed_lists: list[list[str]]) -> dict[str, int]:
    """How many flights failed each check (a flight can fail more than one)."""
    rejected = {}
    for failed in failed_lists:
        for name in failed:
            rejected[name] = rejected.get(name, 0) + 1
    return rejected


def in_rally(frames: set[int], rally: tuple[int, int]) -> set[int]:
    """The clip frames inside the rally's span [start, end)."""
    return {f for f in frames if rally[0] <= f < rally[1]}


def checked_counts(overlay: dict, rally: tuple[int, int], obs, fps: float) -> dict:
    """QA numbers for today's checked flights (session G's checks): solid flights and dashed inferred arcs."""
    drawn, inferred = checked_paths(overlay)
    frames = in_rally(vd.frames_covered(drawn + inferred), rally)
    return {"flights": len(overlay.get("flights", [])), "drawn": len(drawn), "inferred_arcs": len(inferred),
            "rejected_by_check": rejected_by_check([c["failed"] for c in overlay["side_view"]["checks"]]),
            "frames_drawn": len(frames), "share": round(len(frames) / (rally[1] - rally[0]), 3),
            "rms_px": vd.rms_summary([same_way_rms(f, obs) for f in drawn]),
            "rms_px_c3_fit": vd.rms_summary([f.get("rms_px") for f in drawn]),
            "jumps": vd.jump_count(vd.points_by_frame(drawn + inferred), fps)}


def v2_counts(flights: list[dict], fill: list[dict], rally: tuple[int, int], fit: dict, fps: float) -> dict:
    """QA numbers for the whole-rally fit: its own drawn flights, plus the checked pieces where it has none."""
    drawn = [f for f in flights if f["drawn"]]
    own, filled = vd.frames_covered(drawn), vd.frames_covered(fill)
    frames = in_rally(own | filled, rally)
    return {"flights": len(flights), "drawn": len(drawn),
            "rejected_by_check": rejected_by_check([f["failed"] for f in flights]),
            "frames_drawn": len(frames), "share": round(len(frames) / (rally[1] - rally[0]), 3),
            "frames_from_checked": len(in_rally(filled - own, rally)), "fill_pieces": len(fill),
            "rms_px": vd.rms_summary([f["rms_px"] for f in drawn]),
            "rms_px_all": vd.rms_summary([f["rms_px"] for f in flights]),
            "jumps": vd.jump_count(vd.points_by_frame(drawn + fill), fps),
            "seconds": fit["seconds"], "finished": fit["finished"],
            "chains": f"{len(fit['chains'])} of {fit['chains_total']}"}


def build_block(clip: dict, bound: float, data: Path = DEMO_DATA, fits_dir: Path = FITS) -> tuple[dict, dict]:
    """The clip's side_view_v2 block and its QA numbers. data and fits_dir: an app run's folders (session M)."""
    overlay = json.loads((data / clip["id"] / "overlay.json").read_text())
    events = json.loads((data / clip["id"] / "events.json").read_text())
    rally = (min(r["start"] for r in events["rally_stats"]["rallies"]),
             max(r["end"] for r in events["rally_stats"]["rallies"]))
    fit, source = load_fit(clip["id"], fits_dir)
    obs = v2.observations(clip, overlay)
    flights, turns = [], []
    for chain in fit["chains"]:
        page = chain_flights(chain, obs, bound)
        flights += page
        turns += vd.turn_points(chain, page)
    covered = vd.frames_covered(flights)     # the fill goes only where the fit has no flight, drawn or hidden
    drawn_checked, inferred = checked_paths(overlay)
    pieces = [piece for path in drawn_checked for piece in vd.fill_pieces(path, covered, False)]
    pieces += [piece for arc in inferred for piece in vd.fill_pieces(arc, covered, True)]
    fit_points = vd.points_by_frame([f for f in flights if f["drawn"]])
    fill = [p for p in pieces if vd.joins_without_jump(p, fit_points, clip["fps"])]
    counts = {"checked": checked_counts(overlay, rally, obs, clip["fps"]),
              "v2": v2_counts(flights, fill, rally, fit, clip["fps"]) | {"fill_dropped_at_jump": len(pieces) - len(fill)}}
    block = {"method": METHOD, "source": source, "finished": fit["finished"], "rms_bound_px": bound,
             "flights": [{k: v for k, v in f.items() if k != "solver_rms_px"} for f in flights],
             "turns": turns, "fill": fill, "counts": counts}
    return block, {"rally": rally, "solver_vs_path_rms": [(f["solver_rms_px"], f["rms_px"]) for f in flights]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clips", nargs="*", help="only these clip ids")
    parser.add_argument("--bound", type=float, default=vd.RMS_BOUND_PX, help="RMS bound (px) for a drawn flight")
    parser.add_argument("--write", action="store_true", help="write overlay.json's side_view_v2 block")
    args = parser.parse_args()
    for clip in json.loads((DEMO_DATA / "clips.json").read_text())["clips"]:
        if args.clips and clip["id"] not in args.clips:
            continue
        set_derived_dir(KUWAIT_DERIVED if clip["id"].startswith("kuwait_") else REPO / "data" / "derived")
        block, qa = build_block(clip, args.bound)
        pairs = [(a, b) for a, b in qa["solver_vs_path_rms"] if a is not None and b is not None]
        gap = max((abs(a - b) for a, b in pairs), default=None)
        print(clip["id"], block["source"], json.dumps(block["counts"]), "| largest solver-vs-path RMS gap:",
              None if gap is None else round(gap, 2), "px over", len(pairs), "flights", flush=True)
        if args.write:
            path = DEMO_DATA / clip["id"] / "overlay.json"
            overlay = json.loads(path.read_text())
            overlay["side_view_v2"] = block
            save_json_atomic(path, overlay)


if __name__ == "__main__":
    main()
