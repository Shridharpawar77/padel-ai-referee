"""Put the whole rally, rebuilt, on the demo page: overlay.json's "rebuild" block (session L, item 3; version 2
preview, display only, not scored).

Per clip, from data/demo_v2_rebuild/<clip>.json (scripts/v2_rebuild.py) and the page's own detections, the frozen
cameras and the serve check (read only): one position per clip frame from the rally's first event to its last,
its projection, solid or dashed (padel.viz.rebuild_display), the serve's own bounce as a vertical path, the hits
(anchor, fitted point, inferred or not), per shot the speed off the racket and the peak height, and the QA
counts. On dev, with <clip>.holdout.json, how far the path sits from the detections the hold-out run hid.

Usage:
    python scripts/v2_rebuild_block.py [--clips shot_080 ...] [--write]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_demo_fit as kfit  # noqa: E402

from padel.ball.flight import project  # noqa: E402
from padel.court.camera_frames import projection_matrices  # noqa: E402
from padel.events.in_out import apply_homography  # noqa: E402
from padel.io.derived import load_cameras, set_derived_dir  # noqa: E402
from padel.io.labels import save_json_atomic  # noqa: E402
from padel.viz import before_log as bl  # noqa: E402
from padel.viz.events_data import parse_logs  # noqa: E402
from padel.viz import rebuild_display as rd  # noqa: E402
from padel.viz import serve_bounce as sb  # noqa: E402
from padel.viz import v2_display as vd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FITS = REPO / "data" / "demo_v2_rebuild"
DEV_CLIPS = ("shot_032", "shot_080", "shot_030")


def pixels_of(points: dict[int, list], clip: dict) -> dict[int, np.ndarray]:
    """Each frame's point (m) projected through that frame's camera (px); frames without a camera are left out."""
    start = clip["source_start_frame"]
    P = projection_matrices([f + start for f in points], *load_cameras(clip["shot_id"]))
    frames = [f for f in points if f + start in P]
    if not frames:
        return {}
    pixels = project(np.array([P[f + start] for f in frames]), np.array([points[f] for f in frames]))
    return {f: pixel for f, pixel in zip(frames, pixels)}


def detected(overlay: dict) -> dict[int, np.ndarray]:
    """The page's detected ball pixels by clip frame."""
    return {int(f): np.array([x, y]) for f, x, y, kind in overlay["ball"] if kind == "detected"}


def serve_bounces(clip: dict, events: dict, derived: Path) -> list[dict]:
    """The serves whose own bounce session L's check saw (the logged serve's, and those found by their bounce):
    bounce and hit (clip frames) and the bounce's floor point (m)."""
    start = clip["source_start_frame"]
    shot = bl.load_shot(clip["shot_id"], derived, clip["id"], start, clip["fps"])
    logs = parse_logs({"rallies": events["rallies"]})
    serve = next((e for lg in logs for e in lg.events if e.type == "serve"), None)
    tests = ([bl.logged_serve_test(shot, serve)] if serve else []) + [r for r in sb.test_clip(shot) if sb.is_serve(r)]
    out = {}
    for test in tests:
        if test and test["verdict"] == sb.OWN and test["hit_frame"] not in out:
            pixel = next((xy for f, xy in zip(shot["track"]["frame"], shot["track"]["xy"]) if f == test["bounce_frame"]),
                         None)
            H = shot["H_at"](test["bounce_frame"])
            if pixel is not None and H is not None and pixel[0] == pixel[0]:
                out[test["hit_frame"]] = {"bounce": test["bounce_frame"] - start, "hit": test["hit_frame"] - start,
                                          "point_xy": apply_homography(H, tuple(pixel))}
    return list(out.values())


def with_serve_bounces(points: dict, bounces: list[dict], fps: float) -> list[dict]:
    """Lay each serve's own bounce into the path (frames before its hit); returns their frame spans."""
    spans = []
    for b in bounces:
        hit_point = points.get(b["hit"])
        hit_height = hit_point[2] if hit_point else 0.8
        path = rd.serve_bounce_path(b["bounce"], b["hit"], b["point_xy"], hit_height, fps,
                                    hit_point[:2] if hit_point else None)
        points.update({f: p for f, p in path.items() if f < b["hit"]})
        spans.append({"first": min(path), "last": b["hit"], "bounce": b["bounce"]})
    return spans


def hit_records(fit: dict, points: dict) -> list[dict]:
    """The hits with their anchor and fitted point (m) and the distance between them."""
    out = []
    for hit in fit["hits"]:
        point = points.get(hit["frame"])
        miss = None if point is None or hit["anchor_m"] is None else \
            round(float(np.linalg.norm(np.subtract(point, hit["anchor_m"]))), 2)
        out.append({"frame": hit["frame"], "slot": hit["slot"], "inferred": hit["inferred"], "source": hit["source"],
                    "anchor_m": hit["anchor_m"], "point_m": point, "miss_m": miss})
    return out


def physics_breaks(fit: dict, bridges: list[dict], rows: list[dict], overlay: dict, fps: float) -> int:
    """Drawn flights (the chains' and the drawn bridge flights) that fail a side-view physics check
    (padel.viz.side_view)."""
    contacts = kfit.ClipContacts(rows, {e["frame"]: e["players"] for e in overlay["players"]})
    failed = [f["failed"] for c in fit["chains"] for f in c["flights"]]
    failed += [contacts.check(f["points_m"], f["first"], fps) for f in bridges]
    return sum(1 for f in failed if f)


def holdout_misses(clip: dict, overlay: dict, events: dict) -> tuple[list[float], dict] | None:
    """How far a hold-out run's path, drawn by the page's rules (physics-breaking chain flights repaired, bridges
    that cannot be one flight left out), sits from each detection it did not see (px), and its summary; None
    without the run."""
    path = FITS / f"{clip['id']}.holdout.json"
    if not path.exists():
        return None
    contacts = kfit.ClipContacts(events["rows"], {e["frame"]: e["players"] for e in overlay["players"]})
    fit, _ = rd.repaired_chains(json.loads(path.read_text()), contacts.check, clip["fps"])
    bridges = [f for f in rd.bridge_flights(fit) if not contacts.check(f["points_m"], f["first"], clip["fps"])]
    points = rd.points_by_frame(fit, bridges)
    misses = rd.misses_px(pixels_of(points, clip), detected(overlay), fit["hidden_frames"])
    return misses, rd.summary_px(misses) | {"finished": fit["finished"], "hidden": len(fit["hidden_frames"])}


def dev_holdout(clips: list[dict]) -> tuple[dict, dict]:
    """Each dev clip's hold-out summary, and the pooled summary over all three (the caption's N is its median)."""
    per_clip, pooled = {}, []
    for clip in (c for c in clips if c["id"] in DEV_CLIPS):
        set_derived_dir(REPO / "data" / "derived")
        overlay = json.loads((REPO / "demo" / "data" / clip["id"] / "overlay.json").read_text())
        events = json.loads((REPO / "demo" / "data" / clip["id"] / "events.json").read_text())
        found = holdout_misses(clip, overlay, events)
        if found:
            pooled += found[0]
            per_clip[clip["id"]] = found[1]
    return per_clip, rd.summary_px(pooled)


def block(clip: dict, overlay: dict, events: dict, derived: Path, holdout: dict) -> dict:
    """The clip's "rebuild" block (module docstring) and its QA counts."""
    fps = clip["fps"]
    contacts = kfit.ClipContacts(events["rows"], {e["frame"]: e["players"] for e in overlay["players"]})
    fit, repairs = rd.repaired_chains(json.loads((FITS / f"{clip['id']}.json").read_text()), contacts.check, fps)
    bounces = serve_bounces(clip, events, derived)
    drops = [(b["bounce"] - rd.drop_frames(fps), b["hit"]) for b in bounces]
    # A drawn path passes the side view's physics checks (session K3's rule for the fit's flights): a bridge flight
    # that fails one is left out, as a chain flight whose arc fails (rd.repaired_chains).
    bridges = [f for f in rd.bridge_flights(fit, drops) if not contacts.check(f["points_m"], f["first"], fps)]
    points = rd.points_by_frame(fit, bridges)
    hits = hit_records(fit, points)
    spans = with_serve_bounces(points, bounces, fps)
    first, last = min([fit["span"][0]] + [s["first"] for s in spans]), fit["span"][1]
    points = {f: p for f, p in points.items() if first <= f <= last}
    px = pixels_of(points, clip)
    solid = rd.solid_frames(px, detected(overlay))
    frames = range(first, last + 1)
    shots = rd.shot_numbers(sorted(h["frame"] for h in hits), points, last, fps)
    counts = {"frames": len(frames), "with_position": len(points), "solid": len(solid & set(points)),
              "dashed": len(set(points) - solid), "hits": len(hits), "hits_anchored": sum(h["anchor_m"] is not None
                                                                                          for h in hits),
              "hits_inferred": sum(h["inferred"] for h in hits),
              "physics_breaks": physics_breaks(fit, bridges, events["rows"], overlay, fps),
              "bridge_flights_left_out": sum(len(b["flights"]) for b in fit["bridges"]) - len(bridges),
              "chain_flights_breaking_physics": repairs,
              "jumps": vd.jump_count(points, fps), "seconds": fit["seconds"], "finished": fit["finished"],
              "hit_miss_m": vd.rms_summary([h["miss_m"] for h in hits])}
    return {"method": "version 2 preview, rebuilt (scripts/v2_rebuild.py); display only, not scored",
            "first": first, "points_m": [points.get(f) for f in frames],
            "px": [None if f not in px else np.round(px[f], 1).tolist() for f in frames],
            "solid": [int(f in solid) for f in frames], "hits": hits, "shots": shots, "serve_bounces": spans,
            "counts": counts, "holdout_px": holdout["per_clip"].get(clip["id"]), "caption_px": holdout["pooled"]["median"],
            "holdout_pooled_px": holdout["pooled"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clips", nargs="*")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = REPO / "demo" / "data"
    blocks, clips = {}, json.loads((data / "clips.json").read_text())["clips"]
    per_clip, pooled = dev_holdout(clips)
    holdout = {"per_clip": per_clip, "pooled": pooled}
    print("dev hold-out:", json.dumps(holdout))
    for clip in clips:
        if (args.clips and clip["id"] not in args.clips) or not (FITS / f"{clip['id']}.json").exists():
            continue
        derived = kfit.KUWAIT_DERIVED if clip["id"].startswith("kuwait_") else REPO / "data" / "derived"
        set_derived_dir(derived)
        overlay = json.loads((data / clip["id"] / "overlay.json").read_text())
        events = json.loads((data / clip["id"] / "events.json").read_text())
        blocks[clip["id"]] = block(clip, overlay, events, derived, holdout)
        print(clip["id"], json.dumps(blocks[clip["id"]]["counts"]), json.dumps(blocks[clip["id"]]["holdout_px"]),
              flush=True)
        if args.write:
            overlay["rebuild"] = blocks[clip["id"]]
            save_json_atomic(data / clip["id"] / "overlay.json", overlay)


if __name__ == "__main__":
    main()
