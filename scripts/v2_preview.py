"""Version 2 preview (session I): one dev rally solved as one physics problem. Not scored, not on the page.

1. The solver's own test first: a simulated rally (padel.v2.simulate.DEMO_RALLY) seen through dev shot 32's
   real camera with 2 px noise and 16 frames lost. It must recover the heights within 0.3 m, or the preview
   stops there (the brief's rule).
2. Dev shot 32, the dev clip whose side view hides the most flights (4 of 11): knots at the rally log's
   asserted contacts (with their surface) and the track's sharp turns (padel.viz.ball_track), chains broken
   where the ball is unseen for more than MAX_CHAIN_GAP_FRAMES; each chain solved at once, then a free knot
   inserted wherever one flight cannot explain its pixels (a missed contact; at the log's own candidate frame
   when one is within 3 frames), and solved again (padel.v2.rally_fit.solve_chain). Compared with today's
   per-flight fits (the clip's overlay.json flights): the flights that pass the side view's checks, the
   reprojection RMS, and the heights where the ball crosses the net.

Reads the demo page data (demo/data/shot_032/) and the frozen derived cameras, read only; writes
docs/figures/v2_preview_dev_shot_032.png and docs/v2_preview.json (the numbers behind docs/v2_preview.md).

Usage:
    python scripts/v2_preview.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (after choosing the file-only backend)
import numpy as np  # noqa: E402

from padel.court.camera_frames import projection_matrices  # noqa: E402
from padel.io.derived import load_cameras  # noqa: E402
from padel.v2 import rally_fit as rf  # noqa: E402
from padel.v2.simulate import DEMO_RALLY, observe, rally_path  # noqa: E402
from padel.viz.ball_track import build_runs, cut_indices, detections  # noqa: E402
from padel.viz.side_figure import draw_court  # noqa: E402
from padel.viz.side_view import ClipContacts, net_crossings, wall_of  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
CLIP_ID = "shot_032"
FIGURE = REPO / "docs" / "figures" / "v2_preview_dev_shot_032.png"
NUMBERS = REPO / "docs" / "v2_preview.json"
# The knots to start from: the contacts the pipeline asserts (P(real) at least 0.5, the headline scores' bar), with
# their surface. Session I's runs (docs/decisions.md): the asserted contacts alone (5 in this 23 s rally) left
# flights up to 2.5 s long over bounces and hits nobody logged (229 px RMS); every logged candidate as a free knot
# made flights of a median 5 frames that fit too easily. Missed contacts are now found where a flight cannot
# explain its pixels (padel.v2.rally_fit.knot_to_insert), at a logged candidate's frame when one is close.
MIN_ANCHOR_P = 0.5
CHAIN_MAX_EVALS = 600           # least-squares budget per solve of one chain
MAX_CHAIN_GAP_FRAMES = 15       # unseen for longer than half a second: a contact may hide there, so a chain ends
MIN_FLIGHT_FRAMES = 3           # knots closer than this are one knot (an asserted contact wins over a turn)
MIN_CHAIN_DETECTIONS = 8        # as padel.ball.flight.MIN_GOOD_FRAMES: fewer cannot show gravity bending the path
SIM_NOISE_PX = 2.0
SIM_LOST = (60, 75)             # frames the simulated tracker loses (inside the lob)
MAX_HEIGHT_ERROR_M = 0.3        # the brief's bar for the simulated rally
KIND_OF_SURFACE = {"floor": "floor", "net": "net"}   # glass and mesh: the wall from the contact's point; else free


def load_clip() -> tuple[dict, dict, dict]:
    """The clip's entry in clips.json, its overlay.json and its events.json (demo page data)."""
    data = REPO / "demo" / "data"
    clip = next(c for c in json.loads((data / "clips.json").read_text())["clips"] if c["id"] == CLIP_ID)
    return (clip, json.loads((data / CLIP_ID / "overlay.json").read_text()),
            json.loads((data / CLIP_ID / "events.json").read_text()))


def observations(clip: dict, overlay: dict) -> rf.Observations:
    """The clip's detected ball points that have a camera, each with its frame's camera (padel.court.camera_frames)."""
    seen = detections(overlay["ball"])
    start = clip["source_start_frame"]
    sample_frames, cameras = load_cameras(clip["shot_id"])
    P = projection_matrices([int(f) + start for f in seen[:, 0]], sample_frames, cameras)
    keep = np.array([int(f) + start in P for f in seen[:, 0]])
    cams = np.array([P[int(f) + start] for f in seen[keep, 0]])
    return rf.Observations(seen[keep, 0].astype(int), seen[keep, 1:], cams, clip["fps"])


def contact_knot(row: dict) -> rf.Knot:
    """A logged contact as a knot: if asserted, the floor, the net, a wall (from its 3D point) or free (a hit);
    a candidate under MIN_ANCHOR_P is free."""
    if (row.get("event_p") or 0.0) < MIN_ANCHOR_P:
        return rf.Knot(row["frame"], "free")
    if row["surface"] in KIND_OF_SURFACE:
        return rf.Knot(row["frame"], KIND_OF_SURFACE[row["surface"]])
    wall = wall_of(row["court_m"]) if row["surface"] in ("glass", "mesh") and row.get("court_m") else None
    return rf.Knot(row["frame"], wall or "free")


def turn_frames(overlay: dict, contact_frames: list[int]) -> list[int]:
    """Frames where the track turns sharply (padel.viz.ball_track's trail cuts) away from every logged contact:
    contacts the rally log missed."""
    turns = []
    for run in build_runs(detections(overlay["ball"]))[0]:
        turns += [int(run[i, 0]) for i in cut_indices(run, [])]
    return [f for f in turns if all(abs(f - c) > MIN_FLIGHT_FRAMES for c in contact_frames)]


def chains_of(obs: rf.Observations, contacts: list[rf.Knot], turns: list[int]) -> list[list[rf.Knot]]:
    """Chains of knots: one per stretch of detections with no gap over MAX_CHAIN_GAP_FRAMES (and at least
    MIN_CHAIN_DETECTIONS detections), from its first detection to its last, through the contacts and turns
    inside it; knots closer than MIN_FLIGHT_FRAMES merge, keeping the contact."""
    breaks = np.flatnonzero(np.diff(obs.frames) > MAX_CHAIN_GAP_FRAMES)
    stretches = np.split(obs.frames, breaks + 1)
    inner = sorted(contacts + [rf.Knot(f, "free") for f in turns], key=lambda k: (k.frame, k.kind == "free"))
    chains = []
    for frames in (s for s in stretches if len(s) >= MIN_CHAIN_DETECTIONS):
        knots = [rf.Knot(int(frames[0]), "free")]
        for knot in inner:
            if frames[0] < knot.frame < frames[-1]:
                if knot.frame - knots[-1].frame < MIN_FLIGHT_FRAMES:
                    knots[-1] = knot if knots[-1].kind == "free" else knots[-1]
                else:
                    knots.append(knot)
        if frames[-1] - knots[-1].frame < MIN_FLIGHT_FRAMES and len(knots) > 1:
            knots.pop()
        chains.append(knots + [rf.Knot(int(frames[-1]), "free")])
    return chains


def start_guesses(knots: list[rf.Knot], rows: list[dict], overlay: dict) -> dict[int, np.ndarray]:
    """Start points (m) by knot frame: today's flight that passed the checks through that frame, else the rally
    log's own 3D point for the contact (a floor point one ball radius up); knots with neither start from
    padel.v2.rally_fit.initial_knot_point."""
    guesses = {}
    for row in rows:
        court = row.get("court_m")
        if row["event"] == "contact" and court and len(court) == 3:
            guesses[row["frame"]] = np.array([court[0], court[1], max(court[2], rf.BALL_RADIUS_M)])
    for flight, check in zip(overlay["flights"], overlay["side_view"]["checks"]):
        for knot in knots:
            if not check["failed"] and flight["first"] <= knot.frame <= flight["last"]:
                guesses[knot.frame] = np.array(flight["points_m"][knot.frame - flight["first"]])
    return guesses


def simulation_check(P: np.ndarray, fps: float) -> dict:
    """The solver on the simulated rally through camera P: height and 3D errors (m) against the truth."""
    knots, frames, truth = rally_path(DEMO_RALLY, fps)
    obs = observe(frames, truth, P, fps, SIM_NOISE_PX, SIM_LOST)
    start = time.time()
    flights, info = rf.solve([knots], obs)
    solved = np.vstack([flights[0].positions[:1]] + [f.positions[1:] for f in flights])
    dz, d3 = np.abs(solved[:, 2] - truth[:, 2]), np.linalg.norm(solved - truth, axis=1)
    lost = (frames >= SIM_LOST[0]) & (frames <= SIM_LOST[1])
    return {"seconds": round(time.time() - start, 1), "fit": info, "height_error_max_m": round(float(dz.max()), 3),
            "height_error_median_m": round(float(np.median(dz)), 3),
            "height_error_max_in_lost_stretch_m": round(float(dz[lost].max()), 3),
            "error_3d_max_m": round(float(d3.max()), 3), "error_3d_median_m": round(float(np.median(d3)), 3),
            "passed": bool(dz.max() <= MAX_HEIGHT_ERROR_M)}


def overall(flights: list[rf.Flight], obs: rf.Observations, infos: list[dict]) -> dict:
    """The chains' fits together: RMS and inlier share over every covered detection, the worst violation (m),
    and the optimiser's evaluations and statuses per chain."""
    misses = rf.detection_misses(flights, obs)
    return {"flights": len(flights), "detections": int(len(misses)),
            "rms_px": round(float(np.sqrt(np.mean(misses ** 2))), 2),
            "inlier_share": round(float(np.mean(misses <= rf.INLIER_PX)), 3),
            "worst_violation_m": max(i["worst_violation_m"] for i in infos),
            "evaluations": [i["evaluations"] for i in infos], "status": [i["status"] for i in infos]}


def net_heights(paths: list[np.ndarray]) -> list[float]:
    """The height (m) of every crossing of the net's plane by these paths (padel.viz.side_view.net_crossings)."""
    return [round(z, 2) for points in paths for _, _, z in net_crossings(np.asarray(points))]


def today(overlay: dict, obs: rf.Observations) -> dict:
    """Today's per-flight fits on this clip: how many pass the side view's checks, their reprojection RMS
    (each flight's own rms_px, pooled by its detections) and their net-crossing heights."""
    flights, checks = overlay["flights"], overlay["side_view"]["checks"]
    counts = [int(np.sum((obs.frames >= f["first"]) & (obs.frames <= f["last"]))) for f in flights]
    pooled = np.sqrt(sum(n * f["rms_px"] ** 2 for n, f in zip(counts, flights)) / max(sum(counts), 1))
    passing = [f for f, c in zip(flights, checks) if not c["failed"]]
    return {"flights": len(flights), "passing": len(passing), "detections": sum(counts),
            "frames_drawn": sum(f["last"] - f["first"] + 1 for f in flights),
            "frames_passing": sum(f["last"] - f["first"] + 1 for f in passing),
            "rms_px": round(float(pooled), 2), "net_heights_m_all": net_heights([f["points_m"] for f in flights]),
            "net_heights_m_passing": net_heights([f["points_m"] for f in passing]),
            "failed": [c["failed"] for c in checks if c["failed"]]}


def version2(flights: list[rf.Flight], info: dict, contacts: ClipContacts, obs: rf.Observations,
             overlay: dict) -> tuple[dict, list[list[str]]]:
    """The version 2 fit: its flights' checks (the side view's own, padel.viz.side_view.ClipContacts.check), its
    RMS over every covered detection and over the detections today's flights cover, and its net heights."""
    checks = [contacts.check(f.positions, f.start.frame, obs.fps) for f in flights]
    misses = rf.detection_misses(flights, obs)
    covered = np.concatenate([obs.frames[f.seen] for f in flights])
    in_today = np.zeros(len(covered), dtype=bool)
    for f in overlay["flights"]:
        in_today |= (covered >= f["first"]) & (covered <= f["last"])
    paths = [{"first": f.start.frame, "last": f.end.frame, "from": f.start.kind, "to": f.end.kind, "failed": c,
              "points_m": np.round(f.positions, 2).tolist()} for f, c in zip(flights, checks)]
    return ({**info, "passing": sum(not c for c in checks),
             "frames_drawn": sum(f.end.frame - f.start.frame + 1 for f in flights),
             "frames_passing": sum(f.end.frame - f.start.frame + 1 for f, c in zip(flights, checks) if not c),
             "rms_px_on_today_detections": round(float(np.sqrt(np.mean(misses[in_today] ** 2))), 2),
             "inlier_share_on_today_detections": round(float(np.mean(misses[in_today] <= rf.INLIER_PX)), 3),
             "net_heights_m": net_heights([f.positions for f in flights]),
             "failed": [c for c in checks if c], "paths": paths}, checks)


def draw_figure(overlay: dict, flights: list[rf.Flight], checks: list[list[str]], numbers: dict) -> None:
    """Two side views of the clip, today's per-flight fits above and the version 2 solve below: solid where a
    flight passes the side view's checks, thin grey where it fails."""
    fig, axes = plt.subplots(2, 1, figsize=(10, 7.2), dpi=150)
    today_paths = [(np.array(f["points_m"]), not c["failed"]) for f, c in zip(overlay["flights"],
                                                                              overlay["side_view"]["checks"])]
    v2_paths = [(f.positions, not c) for f, c in zip(flights, checks)]
    titles = [f"Today: one fit per stretch of track. {numbers['today']['passing']} of "
              f"{numbers['today']['flights']} flights pass the side view's checks",
              f"Version 2 preview, one dev rally (dev shot 32), not scored: one solve. "
              f"{numbers['version2']['passing']} of {numbers['version2']['flights']} flights pass"]
    for ax, paths, title in zip(axes, (today_paths, v2_paths), titles):
        draw_court(ax)
        for points, ok in paths:
            ax.plot(points[:, 1], points[:, 2], color="#b08800" if ok else "#9a9a9a",
                    linewidth=2 if ok else 1, linestyle="-" if ok else (0, (3, 2)))
        ax.plot([], [], color="#b08800", linewidth=2, label="passes the checks")
        ax.plot([], [], color="#9a9a9a", linewidth=1, linestyle=(0, (3, 2)), label="fails a check")
        ax.set_xlim(-0.5, 20.5)
        ax.set_ylim(-0.3, 8)
        ax.set_aspect("equal")
        ax.set_xlabel("court length (m), camera end on the left", fontsize=8)
        ax.set_ylabel("height (m)", fontsize=8)
        ax.set_title(title, fontsize=9, loc="left")
        ax.legend(frameon=False, fontsize=7, loc="upper right")
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIGURE)
    plt.close(fig)


def main() -> None:
    clip, overlay, events = load_clip()
    obs = observations(clip, overlay)
    middle = obs.P[len(obs.P) // 2]
    numbers = {"clip": CLIP_ID, "simulation": simulation_check(middle, obs.fps)}
    print("simulation:", json.dumps(numbers["simulation"]), flush=True)
    if not numbers["simulation"]["passed"]:
        NUMBERS.write_text(json.dumps(numbers, indent=1) + "\n")
        print("the solver missed the simulated heights by more than 0.3 m: stopping here (the brief's rule)")
        return
    rows = events["rows"]
    candidates = [r["frame"] for r in rows if r["event"] == "contact"]
    knots = [contact_knot(r) for r in rows if r["event"] == "contact" and (r.get("event_p") or 0.0) >= MIN_ANCHOR_P]
    turns = turn_frames(overlay, candidates)
    chains = chains_of(obs, knots, turns)
    start = time.time()
    guesses = start_guesses([k for chain in chains for k in chain], rows, overlay)
    flights, infos, inserted = [], [], []
    for chain in chains:                  # chains share no unknown, so each is its own problem
        chain_flights, info, added = rf.solve_chain(chain, obs, guesses, CHAIN_MAX_EVALS, candidates)
        flights, infos, inserted = flights + chain_flights, infos + [info], inserted + added
    contacts = ClipContacts(rows, {e["frame"]: e["players"] for e in overlay["players"]})
    numbers["knots"] = {"logged_contacts": len(candidates), "asserted": len(knots),
                        "asserted_with_a_surface": sum(k.kind != "free" for k in knots),
                        "turns": len(turns), "chains": len(chains), "inserted_missed_contacts": len(inserted),
                        "inserted_frames": sorted(inserted),
                        "knots": [[[k.frame, k.kind] for k in chain] for chain in chains]}
    info = overall(flights, obs, infos)
    numbers["today"] = today(overlay, obs)
    numbers["version2"], checks = version2(flights, info, contacts, obs, overlay)
    numbers["version2"]["seconds"] = round(time.time() - start, 1)
    NUMBERS.write_text(json.dumps(numbers, indent=1) + "\n")
    draw_figure(overlay, flights, checks, numbers)
    print(json.dumps({k: v for k, v in numbers.items() if k != "knots"}, indent=1)[:4000])


if __name__ == "__main__":
    main()
