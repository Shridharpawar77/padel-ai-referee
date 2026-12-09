"""Sanity numbers for the flight stage on dev shots (none of them accuracy: no labels exist).

From data/derived/events/flights/ and the flight tracks, over the dev shots:
1. the share of detected track frames within 4 px of a flight that fits well;
2. bounce heights by the free fit at contacts whose fit chose the floor (a
   free point should land near z = 0 if the floor is right);
3. hit heights and ball speeds at contacts fitted as racket hits (speeds:
   only the part across the image is well seen, LIMITATIONS.md);
4. the share of fitted floor bounces whose landing point is inside the court;
5. the reflections rejected per shot.
Writes docs/results/flight_sanity_dev.md and prints it.

Usage:
    python src/scripts/flight_sanity.py
"""

from __future__ import annotations

import json

import numpy as np

from padel.ball import flight as fl
from padel.io.ball_tracks import read_track
from padel.io.derived import REPO_ROOT, ball_model_name, events_dir, load_cameras, load_shots, video_fps
from padel.court.camera_frames import projection_matrices
from padel.splits import split_for_span

WITHIN_PX = 4.0                   # the brief's bar for "explained by a good fit"


def path_of(segment: dict, contacts: dict) -> fl.Flight | None:
    """The flight a segment used (see padel.ball.flight_shot.segment_path), rebuilt from the JSON."""
    source = segment["path"]
    if source == "single":
        fit = segment["fit"]
        state = np.array(fit["position_m"] + fit["velocity_mps"])
        return fl.Flight(fit["t0_frame"], state, np.zeros(1), np.zeros((6, 6)))
    if source in ("joint_start", "joint_end"):
        c = contacts[segment["start_cut"] if source == "joint_start" else segment["end_cut"]]
        velocity = c["v_out_mps"] if source == "joint_start" else c["v_in_mps"]
        return fl.Flight(c["tau_frame"], np.array(c["point_m"] + velocity), np.zeros(1), np.zeros((6, 6)))
    return None


def detections(segment: dict, track: dict, P: dict) -> tuple[list[int], np.ndarray]:
    """(frames, pixels) of a segment's detections that have a camera."""
    keep = [i for i, (f, source) in enumerate(zip(track["frame"], track["source"]))
            if segment["first_frame"] <= f <= segment["last_frame"] and source == "detected" and int(f) in P]
    return [int(track["frame"][i]) for i in keep], track["xy"][keep]


def count_within(frames: list[int], pixels: np.ndarray, path: fl.Flight, P: dict, fps: float) -> int:
    """How many of these detections lie within WITHIN_PX of the path (same residual as the fit)."""
    observed = fl.Segment(np.array(frames), pixels, np.stack([P[f] for f in frames]), fps)
    residual = fl.single_residuals(observed, path.t0_frame, drag=True, in_court=False)
    return int((fl.residual_norms(residual(path.state[None])[0]) <= WITHIN_PX).sum())


def shot_numbers(flights: dict, fps: float) -> dict:
    """The per-shot ingredients of the five numbers."""
    shot_id = flights["shot_id"]
    track = read_track(events_dir() / "flight_tracks" / ball_model_name() / f"shot_{shot_id:03d}.csv")
    shot = load_shots()[shot_id]
    P = projection_matrices(list(range(shot["start_frame"], shot["end_frame"])), *load_cameras(shot_id))
    contacts = {c["candidate_frame"]: c for c in flights["contacts"]}
    within = total = 0
    for segment in flights["segments"]:
        frames, pixels = detections(segment, track, P)
        total += len(frames)
        path = path_of(segment, contacts)
        if path is not None and frames:
            within += count_within(frames, pixels, path, P, fps)
    good = [c for c in contacts.values() if c["good"]]
    return {"within": within, "detected": total, "reflections": len(flights["reflections"]),
            "floor_free_z": [c["types"]["free"]["point_m"][2] for c in good
                             if c["kind"] == "floor" and c["types"].get("free", {}).get("valid")],
            "landing_inside": [0 <= c["point_m"][0] <= 10 and 0 <= c["point_m"][1] <= 20
                               for c in good if c["kind"] == "floor"],
            "hit_heights": [c["point_m"][2] for c in good if c["kind"] == "free"],
            "hit_speeds": [c["speed_out_mps"] for c in good if c["kind"] == "free"]}


def quantiles(values: list[float]) -> str:
    """Median and the 10th to 90th percentile range, or "none"."""
    if not values:
        return "none"
    q10, q50, q90 = np.percentile(values, [10, 50, 90])
    return f"median {q50:.2f} (10th to 90th percentile {q10:.2f} to {q90:.2f}), n = {len(values)}"


def main() -> None:
    fps, shots = float(video_fps()), load_shots()
    rows = []
    for path in sorted((events_dir() / "flights").glob("shot_*.json")):
        flights = json.loads(path.read_text())
        shot = shots[flights["shot_id"]]
        if split_for_span(shot["start_frame"], shot["end_frame"]) == "dev":
            rows.append({"shot_id": flights["shot_id"], **shot_numbers(flights, fps)})
    within, detected = sum(r["within"] for r in rows), sum(r["detected"] for r in rows)
    pooled = {key: [v for r in rows for v in r[key]] for key in ("floor_free_z", "landing_inside", "hit_heights",
                                                                 "hit_speeds")}
    lines = ["# Flight stage: sanity numbers on dev shots", "",
             f"{len(rows)} dev shots. None of these is an accuracy number: no labels exist. "
             "Written by `src/scripts/flight_sanity.py`.", "",
             f"1. Detected track frames within {WITHIN_PX:.0f} px of a flight that fits well: "
             f"{within} of {detected} ({100 * within / max(detected, 1):.0f}%).",
             f"2. Height (m) of the free-point fit at contacts fitted as floor bounces (should be near 0): "
             f"{quantiles(pooled['floor_free_z'])}. Not near 0: the free point's depth is set by the hitter "
             "prior (it sits at the nearest player's foot y), not by the pixels; LIMITATIONS.md.",
             f"3. Hit heights (m) at contacts fitted as racket hits: {quantiles(pooled['hit_heights'])}. "
             f"Ball speed just after the hit (m/s; the part along the camera's line of sight is poorly seen): "
             f"{quantiles(pooled['hit_speeds'])}.",
             f"4. Fitted floor bounces landing inside the court: {sum(pooled['landing_inside'])} of "
             f"{len(pooled['landing_inside'])}.",
             f"5. Reflections rejected per dev shot: " +
             ", ".join(f"shot {r['shot_id']}: {r['reflections']}" for r in rows if r["reflections"]) +
             f" (total {sum(r['reflections'] for r in rows)}; every other dev shot 0).", ""]
    out = REPO_ROOT / "docs" / "results" / "flight_sanity_dev.md"
    out.write_text("\n".join(lines))
    print(out.read_text())


if __name__ == "__main__":
    main()
