"""The whole rally rebuilt in 3D (session L, item 3; version 2 preview, display only, not scored).

Session I's whole-rally fit (padel.v2.rally_fit, as session K ran it: src/scripts/v2_preview.py's knots, chains and
start guesses), with padel's logic and the players added:
- Hits: the log's racket hits (calls version 1.1, the page's rows, the play before the log included) and the
  serves session L found, each with its hitter. Where two hits in a row come from the same end with nothing on
  the other half between, the other team must have hit the ball: a hit is inferred by the other end's player
  whose wrist is nearest a detection between them (INFER_*), marked "inferred".
- Anchors: each hit's 3D point is the hitter's racket hand, the wrist keypoint nearest the ball lifted onto the
  vertical plane across the court through their foot point (as the serve's waist check lifts the hips), with
  ANCHOR_SIGMA_M; a logged floor or wall contact's own 3D point anchors it too. Soft anchors (rally_fit's
  anchors term): with none, the solve is session K's.
- Chains: session K's (a stretch of detections with no gap over 15 frames), with every hit as a knot, each solved
  with its anchors and session I's knot insertion. Bridges: between chains, and from the first event to the
  first chain and from the last chain to the last event, a chain of knots at the chain ends (anchored to the
  solved ends, BRIDGE_END_SIGMA_M), the hits and the logged floor and wall contacts there, solved on the few
  detections inside. So every frame from the rally's first event to its last gets a position.
--holdout (dev only): every third run of HOLDOUT_RUN_FRAMES frames of detections is hidden from the solve, to
measure how far the path sits from detections it did not see.

ASSUMPTION (LIMITATIONS.md): one camera; a hit's anchor assumes the ball is level with the hitter's feet along
the court and within half a metre of the wrist; no spin. Writes data/demo_v2_rebuild/<clip>[.holdout].json after
every chain. Reads the page data and the frozen derived players and cameras (read only).

Usage:
    python src/scripts/v2_rebuild.py shot_080 [--holdout]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package
import v2_demo_fit as kfit  # noqa: E402  (session K's flight record)
import v2_preview as v2  # noqa: E402

from padel import paths
from padel.court.camera import intersect_plane  # noqa: E402
from padel.events.hits_v1_2 import PAIR_MAX_FRAMES  # noqa: E402
from padel.events.contact_type import COCO_LEFT_WRIST, COCO_RIGHT_WRIST, MIN_KEYPOINT_SCORE  # noqa: E402
from padel.events.shot_contacts import contacts_path  # noqa: E402
from padel.io.derived import load_cameras, load_players, nearest_sample, set_derived_dir  # noqa: E402
from padel.v2 import rally_fit as rf  # noqa: E402

REPO = paths.ROOT
OUT_DIR = REPO / "data" / "demo_v2_rebuild"
ANCHOR_SIGMA_M = 0.5            # a hit's anchor: the racket meets the ball within about half a metre of the wrist
CONTACT_SIGMA_M = 0.5           # a logged floor or wall contact's own 3D point, as uncertain
BRIDGE_END_SIGMA_M = 0.05       # a bridge starts and ends where its neighbouring chains' solved paths do
SAME_KNOT_FRAMES = 3            # a hit this close to a chain's knot anchors that knot (chains_of's merge distance)
INFER_MARGIN_FRAMES = 6         # an inferred hit sits at least this far from the two hits around it
INFER_MAX_REACH_BOX = 1.0       # its detection within this many box heights of the hitter's wrist
BRIDGE_MAX_EVALS = 200
HOLDOUT_RUN_FRAMES, HOLDOUT_EVERY = 10, 3


def end_of(slot: str | None) -> str | None:
    """"near" or "far" from a slot ("far_left" -> "far")."""
    return slot.split("_")[0] if slot else None


def logged_hits(events: dict, start: int, slots: dict[int, str]) -> list[dict]:
    """The page's racket hits (the log's and those before it) and the serves session L found, by clip frame, with
    the hitter's slot (from the contacts file by source frame, or the found serve's own)."""
    hits = []
    for row in events["rows"]:
        if row["event"] == "contact" and row["surface"] == "racket" and slots.get(row["source_frame"]):
            hits.append({"frame": row["frame"], "slot": slots[row["source_frame"]], "source": "log",
                         "inferred": False})
        elif row["event"] == "found_serve":
            hits.append({"frame": row["frame"], "slot": row["slot"], "source": "found serve", "inferred": False})
    serves = {row["frame"] for row in events["rows"] if row["event"] in ("serve", "found_serve")}
    unique = {}
    for hit in sorted(hits, key=lambda h: h["frame"]):
        unique.setdefault(hit["frame"], hit | {"serve": hit["frame"] in serves})
    return list(unique.values())


def crossed_between(rows: list[dict], end: str, first: int, last: int) -> bool:
    """Is there a floor contact on the other half, or a racket hit by the other end, between two clip frames?"""
    for row in rows:
        if first < row["frame"] < last and row["event"] == "contact" and row["surface"] in ("floor", "racket"):
            if row.get("side") and row["side"] != end:
                return True
    return False


def wrists(player: dict) -> list[np.ndarray]:
    """A player's confident wrist keypoints (px)."""
    kpts = player.get("kpts") or []
    return [np.array(kpts[k][:2]) for k in (COCO_LEFT_WRIST, COCO_RIGHT_WRIST)
            if len(kpts) > k and kpts[k][2] >= MIN_KEYPOINT_SCORE]


def inferred_hit(a: dict, b: dict, obs: rf.Observations, players: dict, start: int) -> dict:
    """The other team's hit between two hits in a row by one end: at the detection nearest a wrist of the other
    end's players (within INFER_MAX_REACH_BOX box heights), else halfway, by the other end's nearer player."""
    other = "far" if end_of(a["slot"]) == "near" else "near"
    best = None
    inside = (obs.frames > a["frame"] + INFER_MARGIN_FRAMES) & (obs.frames < b["frame"] - INFER_MARGIN_FRAMES)
    for frame, pixel in zip(obs.frames[inside], obs.pixels[inside]):
        for p in players.get(int(frame) + start, []):
            if end_of(p.get("slot")) != other:
                continue
            height = max(p["box"][3] - p["box"][1], 1.0)
            for w in wrists(p):
                reach = float(np.linalg.norm(pixel - w)) / height
                if reach <= INFER_MAX_REACH_BOX and (best is None or reach < best[0]):
                    best = (reach, int(frame), p["slot"])
    if best is not None:
        return {"frame": best[1], "slot": best[2], "source": "inferred at a detection", "inferred": True}
    frame = (a["frame"] + b["frame"]) // 2
    candidates = [p for p in players.get(frame + start, []) if end_of(p.get("slot")) == other]
    slot = candidates[0]["slot"] if candidates else f"{other}_left"
    return {"frame": frame, "slot": slot, "source": "inferred halfway (no detection near a wrist)", "inferred": True}


def with_inferred(hits: list[dict], rows: list[dict], obs: rf.Observations, players: dict, start: int) -> list[dict]:
    """The hits plus one inferred hit between every two in a row by the same end with nothing on the other half
    between, at most PAIR_MAX_FRAMES apart (version 1.2's "in a row", chosen on dev), the second not a serve (a
    serve starts a point: the server's racket taps before it, or a fault and a second serve, are no rally)."""
    out = list(hits)
    for a, b in zip(hits, hits[1:]):
        end = end_of(a["slot"])
        in_a_row = end == end_of(b["slot"]) and 2 * INFER_MARGIN_FRAMES < b["frame"] - a["frame"] <= PAIR_MAX_FRAMES
        if in_a_row and not b["serve"] and not crossed_between(rows, end, a["frame"], b["frame"]):
            out.append(inferred_hit(a, b, obs, players, start))
    return sorted(out, key=lambda h: h["frame"])


def hand_point(hit: dict, players: dict, cameras, start: int, obs: rf.Observations) -> list[float] | None:
    """The hitter's racket hand in court metres: the wrist nearest the ball (or the higher one), its camera ray
    met with the vertical plane y = the hitter's foot y. None without the player, a wrist or a camera."""
    source = hit["frame"] + start
    # The player detector has no players on a shot's first frame (LIMITATIONS.md): take the nearest frame within 2.
    nearby = [source + d for d in (0, 1, -1, 2, -2) if players.get(source + d)]
    player = next((p for p in players.get(nearby[0], []) if p.get("slot") == hit["slot"]), None) if nearby else None
    camera = nearest_sample(source, *cameras)
    if player is None or camera is None or player.get("foot_m") is None or not wrists(player):
        return None
    near = np.flatnonzero(np.abs(obs.frames - hit["frame"]) <= 1)
    ball = obs.pixels[near[0]] if len(near) else None
    wrist = min(wrists(player), key=lambda w: np.linalg.norm(w - ball) if ball is not None else w[1])
    origin, direction = camera.ray(wrist)
    point = intersect_plane(origin, direction, np.array([0.0, 1.0, 0.0]), float(player["foot_m"][1]))
    return None if point is None else [round(float(v), 3) for v in point]


def contact_anchors(rows: list[dict]) -> dict[int, tuple[np.ndarray, float]]:
    """A logged floor or wall contact's own 3D point (a floor point one ball radius up), by clip frame."""
    out = {}
    for row in rows:
        court = row.get("court_m")
        if row["event"] == "contact" and court and (row.get("event_p") or 0.0) >= v2.MIN_ANCHOR_P:
            if row["surface"] == "floor":
                out[row["frame"]] = (np.array([court[0], court[1], rf.BALL_RADIUS_M]), CONTACT_SIGMA_M)
            elif row["surface"] in ("glass", "mesh") and len(court) == 3:
                out[row["frame"]] = (np.array(court, dtype=float), CONTACT_SIGMA_M)
    return out


def anchors_on_knots(chain: list[rf.Knot], anchors: dict) -> dict:
    """The anchors of a chain, each keyed by the chain's knot within SAME_KNOT_FRAMES of it (the nearest)."""
    out = {}
    for frame, anchor in anchors.items():
        knot = min(chain, key=lambda k: abs(k.frame - frame))
        if abs(knot.frame - frame) <= SAME_KNOT_FRAMES and knot.frame not in out:
            out[knot.frame] = anchor
    return out


def knot_kind(frame: int, rows_by_frame: dict) -> str:
    """A bridge knot's kind: a logged floor contact's "floor", a wall contact's wall (from its 3D point), else
    "free" (a hit, or a chain's end)."""
    row = rows_by_frame.get(frame)
    if row is None or (row.get("event_p") or 0.0) < v2.MIN_ANCHOR_P:
        return "free"
    return v2.contact_knot(row).kind


def bridge_knots(first: int, last: int, events: dict, ends: dict) -> list[int]:
    """The knot frames of a bridge from `first` to `last` (clip frames): its ends and every anchored event
    between them, at least v2.MIN_FLIGHT_FRAMES apart (an end wins). events, ends: {frame: anchor}."""
    frames = [first]
    for frame in sorted(f for f in events if first < f < last):
        if frame - frames[-1] >= v2.MIN_FLIGHT_FRAMES and last - frame >= v2.MIN_FLIGHT_FRAMES:
            frames.append(frame)
    return frames + [last]


def solve_bridge(first: int, last: int, anchors: dict, rows_by_frame: dict, obs: rf.Observations) -> dict:
    """The physics between two anchored frames (a chain's end or an event): a chain of knots at the anchored
    events between them, solved on the few detections there. Returns its flights' paths and knots."""
    started = time.time()
    frames = bridge_knots(first, last, anchors, {})
    chain = [rf.Knot(f, knot_kind(f, rows_by_frame) if f not in (first, last) else "free") for f in frames]
    used = {f: anchors[f] for f in frames if f in anchors}
    guesses = {f: a[0] for f, a in used.items()}
    flights, info = rf.solve([chain], obs, guesses, BRIDGE_MAX_EVALS, anchors=used)
    return {"first": first, "last": last, "seconds": round(time.time() - started, 1), "rms_px": info["rms_px"],
            "worst_violation_m": info["worst_violation_m"],
            "knots": [{"frame": k.frame, "kind": k.kind, "anchored": k.frame in used} for k in chain],
            "flights": [{"first": f.start.frame, "last": f.end.frame, "detections": int(len(f.seen)),
                         "points_m": np.round(f.positions, 3).tolist()} for f in flights]}


def end_anchor(chain: dict, at_end: bool) -> tuple[int, tuple[np.ndarray, float]]:
    """A solved chain's first or last point as a bridge's anchor (BRIDGE_END_SIGMA_M)."""
    flight = chain["flights"][-1 if at_end else 0]
    point = flight["points_m"][-1 if at_end else 0]
    return (flight["last"] if at_end else flight["first"]), (np.array(point), BRIDGE_END_SIGMA_M)


def bridges(chains: list[dict], span: tuple[int, int], events: dict, rows_by_frame: dict,
            obs: rf.Observations) -> list[dict]:
    """Bridges over every stretch of the span no chain covers (see the module docstring). events: the anchored
    events {clip frame: (point m, sigma m)}. A stretch with fewer than two anchored ends is left empty."""
    out, edges = [], []
    previous = None
    for chain in sorted(chains, key=lambda c: c["first"]):
        edges.append((previous, chain))
        previous = chain
    edges.append((previous, None))
    for before, after in edges:
        low = before["last"] if before else span[0]
        high = after["first"] if after else span[1]
        if high - low < v2.MIN_FLIGHT_FRAMES:
            continue
        anchors = {f: a for f, a in events.items() if low <= f <= high}
        if before:
            anchors.update([end_anchor(before, True)])
        if after:
            anchors.update([end_anchor(after, False)])
        inside = sorted(anchors)
        if len(inside) < 2 or inside[-1] - inside[0] < v2.MIN_FLIGHT_FRAMES:
            continue
        out.append(solve_bridge(inside[0], inside[-1], anchors, rows_by_frame, obs))
    return out


def held_out(frames: np.ndarray) -> np.ndarray:
    """True for the detections hidden in a hold-out run: every HOLDOUT_EVERY-th run of HOLDOUT_RUN_FRAMES frames."""
    return ((frames - frames[0]) // HOLDOUT_RUN_FRAMES) % HOLDOUT_EVERY == HOLDOUT_EVERY - 1


def knot_record(knot: rf.Knot, hits: dict, asserted: set, turns: set, inserted: set, anchors: dict) -> dict:
    """A solved chain's knot: frame, kind, where it came from and the anchor that pulled it (if any)."""
    hit = hits.get(knot.frame)
    source = ("inferred hit" if hit["inferred"] else "hit") if hit else \
        kfit.knot_source(knot, asserted, turns, inserted)
    anchor = anchors.get(knot.frame)
    return {"frame": knot.frame, "kind": knot.kind, "source": source,
            "anchor_m": None if anchor is None else np.round(anchor[0], 3).tolist()}


def run(clip_id: str, holdout: bool, path: Path) -> None:
    """Rebuild one clip's rally (module docstring), writing `path` after every chain and at the end."""
    clip, overlay, events = kfit.load_clip(clip_id)
    start, rows = clip["source_start_frame"], events["rows"]
    full = v2.observations(clip, overlay)
    hide = held_out(full.frames) if holdout else np.zeros(len(full.frames), dtype=bool)
    obs = rf.Observations(full.frames[~hide], full.pixels[~hide], full.P[~hide], full.fps)
    seen = {int(f) for f in obs.frames}
    track = {"ball": [b for b in overlay["ball"] if b[3] != "detected" or int(b[0]) in seen]}
    players, cameras = load_players(clip["shot_id"]), load_cameras(clip["shot_id"])
    slots = {c["frame"]: c.get("player_slot") for c in json.loads(contacts_path(clip["shot_id"]).read_text())["contacts"]}
    hits = with_inferred(logged_hits(events, start, slots), rows, obs, players, start)
    for hit in hits:
        hit["anchor_m"] = hand_point(hit, players, cameras, start, obs)
    anchored_events = contact_anchors(rows)
    anchored_events.update({h["frame"]: (np.array(h["anchor_m"]), ANCHOR_SIGMA_M) for h in hits if h["anchor_m"]})
    candidates = [r["frame"] for r in rows if r["event"] == "contact"]
    asserted = [v2.contact_knot(r) for r in rows if r["event"] == "contact" and (r.get("event_p") or 0.0) >= v2.MIN_ANCHOR_P]
    turns = v2.turn_frames(track, candidates)
    chains = v2.chains_of(obs, asserted + [rf.Knot(h["frame"], "free") for h in hits], turns)
    guesses = v2.start_guesses([k for chain in chains for k in chain], rows, overlay)
    guesses.update({f: a[0] for f, a in anchored_events.items() if f not in guesses})
    contacts = kfit.ClipContacts(rows, {e["frame"]: e["players"] for e in overlay["players"]})
    event_frames = [r["frame"] for r in rows if r.get("badge")] + [h["frame"] for h in hits]
    out = {"clip": clip_id, "holdout": holdout, "hidden_frames": full.frames[hide].tolist(),
           "method": "session L: session I's whole-rally fit with hits anchored at the hitter's hand, inferred hits, "
                     "and bridges; display only, not scored",
           "span": [min(event_frames), max(event_frames)], "hits": hits, "chains_total": len(chains), "chains": [],
           "bridges": [], "seconds": 0.0, "finished": False}
    t0 = time.time()
    by_frame = {h["frame"]: h for h in hits}
    for chain in chains:
        anchors = anchors_on_knots(chain, anchored_events)
        chain_start = time.time()
        flights, info, inserted = rf.solve_chain(chain, obs, guesses, v2.CHAIN_MAX_EVALS, candidates, anchors)
        knots = [flights[0].start] + [f.end for f in flights]
        out["chains"].append({
            "first": chain[0].frame, "last": chain[-1].frame, "seconds": round(time.time() - chain_start, 1),
            "rms_px": info["rms_px"], "status": info["status"], "worst_violation_m": info["worst_violation_m"],
            "inserted": sorted(inserted),
            "knots": [knot_record(k, by_frame, {a.frame for a in asserted}, set(turns), set(inserted), anchors)
                      for k in knots],
            "flights": [kfit.flight_record(f, obs, contacts) for f in flights]})
        out["seconds"] = round(time.time() - t0, 1)
        path.write_text(json.dumps(out) + "\n")
        print(f"{clip_id}: chain {len(out['chains'])} of {len(chains)}, {out['chains'][-1]['seconds']} s, "
              f"rms {info['rms_px']} px", flush=True)
    rows_by_frame = {r["frame"]: r for r in rows if r["event"] == "contact"}
    out["bridges"] = bridges(out["chains"], tuple(out["span"]), anchored_events, rows_by_frame, obs)
    out["seconds"] = round(time.time() - t0, 1)
    out["finished"] = True
    path.write_text(json.dumps(out) + "\n")
    print(f"{clip_id}: {len(out['bridges'])} bridges; done in {out['seconds']} s", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip", help="a demo clip id, e.g. shot_080")
    parser.add_argument("--holdout", action="store_true", help="hide every third run of 10 frames of detections")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    if args.clip.startswith("kuwait_"):
        set_derived_dir(kfit.KUWAIT_DERIVED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{args.clip}.holdout.json" if args.holdout else f"{args.clip}.json"
    run(args.clip, args.holdout, args.out or OUT_DIR / name)


if __name__ == "__main__":
    main()
