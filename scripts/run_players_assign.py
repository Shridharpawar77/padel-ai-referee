"""Keep the 4 players per frame, give them slots, add pose, and write the contract files.

Reads data/derived/players/raw/shot_<id>.jsonl (scripts/run_players_detect.py)
and data/derived/court/shot_<id>.json (scripts/fit_court.py). Writes
data/derived/players/shot_<id>.jsonl, one line per frame:
    {frame, players: [{track_id, slot, box, score, foot_px, foot_m, kpts}]}
plus data/derived/players/summary.json (per-shot flags) and run.json.

Per shot:
  1. Each frame uses the nearest good court sample within 1 s.
  2. With a homography: foot points (box bottom centre) go to court metres;
     keep people in the play area, at most 2 per side; slot per frame; each
     track then gets the slot it held most often in the shot.
  3. Without any homography in the shot: keep the 4 largest boxes, slot
     null, and flag the shot (plan).
  4. RTMPose on the kept boxes; the foot point becomes the ankle midpoint
     where both ankles are confident, and foot_m is recomputed from it.
Resumable: shots with a finished file are skipped.

Usage:
    python scripts/run_players_assign.py
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

from padel.io.meta import make_meta, model_entry
from padel.io.video import iter_frames
from padel.players import court_filter as cf
from padel.players.pose import RTMPOSE_ONNX, estimate_pose, load_pose

REPO_ROOT = Path(__file__).resolve().parents[1]
DERIVED = REPO_ROOT / "data" / "derived"
RAW_DIR = DERIVED / "players" / "raw"
OUT_DIR = DERIVED / "players"
MAX_H_GAP_FRAMES = 30     # use a court sample up to 1 s away; the main camera moves little in that time


def court_samples(shot_id: int) -> tuple[np.ndarray, list[np.ndarray]]:
    """Frames and homographies of the shot's good court samples (empty if none or no file)."""
    path = DERIVED / "court" / f"shot_{shot_id:03d}.json"
    samples = json.loads(path.read_text())["samples"] if path.exists() else []
    good = [s for s in samples if s["ok"]]
    return np.array([s["frame"] for s in good]), [np.array(s["H"]) for s in good]


def homography_at(frame: int, frames: np.ndarray, homographies: list[np.ndarray]) -> np.ndarray | None:
    """H of the nearest good sample within MAX_H_GAP_FRAMES of the frame, or None."""
    if len(frames) == 0:
        return None
    nearest = int(np.argmin(np.abs(frames - frame)))
    return homographies[nearest] if abs(frames[nearest] - frame) <= MAX_H_GAP_FRAMES else None


def keep_with_court(people: list[dict], H: np.ndarray) -> list[dict]:
    """People with box-bottom foot points in court metres, filtered to the 4 players."""
    located = [dict(p, foot_m=cf.to_court(H, cf.box_bottom_centre(p["box"]))) for p in people]
    return cf.keep_players(located)


def select_players(rows: list[dict], frames: np.ndarray, homographies: list) -> tuple[dict, dict, int]:
    """Kept people and slot per frame, and the number of frames with a slot conflict.

    Returns ({frame: [person, ...]}, {frame: {track_id: slot}}, conflicts).
    Frames without a nearby homography keep the people whose track got a slot
    elsewhere in the shot, with no foot_m.
    """
    kept, per_frame_slots = {}, {}
    for row in rows:
        H = homography_at(row["frame"], frames, homographies)
        if H is not None:
            kept[row["frame"]] = keep_with_court(row["people"], H)
            per_frame_slots[row["frame"]] = cf.frame_slots(kept[row["frame"]])
    track_slots = cf.shot_slots(list(per_frame_slots.values()))
    slots, conflicts = {}, 0
    for row in rows:
        if row["frame"] not in kept:   # no homography near this frame
            kept[row["frame"]] = [p for p in row["people"] if p["track_id"] in track_slots][:2 * cf.MAX_PER_SIDE]
        claimed = {p["track_id"]: track_slots.get(p["track_id"]) for p in kept[row["frame"]]}
        taken = [s for s in claimed.values() if s is not None]
        if len(taken) != len(set(taken)):   # two tracks claim one slot: use this frame's own slots
            conflicts += 1
            claimed = {t: per_frame_slots.get(row["frame"], {}).get(t) for t in claimed}
        slots[row["frame"]] = claimed
    return kept, slots, conflicts


def select_without_court(rows: list[dict]) -> tuple[dict, dict]:
    """The plan's fallback for a shot with no homography: the 4 largest boxes, slot null."""
    kept = {row["frame"]: cf.largest_boxes(row["people"]) for row in rows}
    return kept, {frame: {p["track_id"]: None for p in people} for frame, people in kept.items()}


def assign_shot(video: Path, shot_id: int, pose) -> tuple[list[dict], dict]:
    """Contract lines for one shot and its summary flags."""
    rows = [json.loads(line) for line in (RAW_DIR / f"shot_{shot_id:03d}.jsonl").read_text().splitlines()]
    frames, homographies = court_samples(shot_id)
    no_homography = len(frames) == 0
    if no_homography:
        kept, slots = select_without_court(rows)
        conflicts = 0
    else:
        kept, slots, conflicts = select_players(rows, frames, homographies)
    lines = []
    for index, frame in iter_frames(video, rows[0]["frame"], rows[-1]["frame"] + 1):
        people = kept[index]
        keypoints = estimate_pose(pose, frame, [p["box"] for p in people])
        H = homography_at(index, frames, homographies)
        lines.append({"frame": index, "players": [player_record(p, slots[index][p["track_id"]], k, H)
                                                  for p, k in zip(people, keypoints)]})
    counts = [len(line["players"]) for line in lines]
    summary = {"no_homography": no_homography, "frames": len(lines),
               "tracks_detected": len({p["track_id"] for r in rows for p in r["people"]}),
               "tracks_kept": len({p["track_id"] for line in lines for p in line["players"]}),
               "share_frames_with_4": round(sum(c == 4 for c in counts) / len(counts), 3),
               "slot_conflict_frames": conflicts}
    return lines, summary


def main() -> None:
    video = REPO_ROOT / json.loads((DERIVED / "shots.json").read_text())["video"]
    summary_path = OUT_DIR / "summary.json"
    summaries = json.loads(summary_path.read_text()) if summary_path.exists() else {}
    done = sorted(int(p.stem.split("_")[1]) for p in RAW_DIR.glob("shot_*.jsonl"))
    todo = [s for s in done if not (OUT_DIR / f"shot_{s:03d}.jsonl").exists()]
    print(f"{len(todo)} shots to do", flush=True)
    pose = load_pose()
    for shot_id in todo:
        started = time.time()
        lines, summary = assign_shot(video, shot_id, pose)
        summary["seconds"] = round(time.time() - started, 1)
        path = OUT_DIR / f"shot_{shot_id:03d}.jsonl"
        temporary = path.with_suffix(".jsonl.tmp")
        temporary.write_text("".join(json.dumps(line) + "\n" for line in lines))
        os.replace(temporary, path)
        summaries[str(shot_id)] = summary
        summary_path.write_text(json.dumps(summaries, indent=1) + "\n")
        print(f"shot {shot_id}: {summary}", flush=True)
    frames = sum(s["frames"] for s in summaries.values())
    seconds = sum(s["seconds"] for s in summaries.values())
    run = {"meta": make_meta([model_entry("RTMPose-m body7 (ONNX)", "rtmlib 0.0.16, onnxruntime 1.23.2 CPU",
                                          RTMPOSE_ONNX)],
                             max_h_gap_frames=MAX_H_GAP_FRAMES, side_margin_m=cf.SIDE_MARGIN_M,
                             end_margin_m=cf.END_MARGIN_M, ankle_min_score=cf.ANKLE_MIN_SCORE),
           "device": "cpu (onnxruntime)", "frames": frames, "seconds": round(seconds, 1),
           "fps": round(frames / seconds, 2) if seconds else None,
           "fps_note": "court filter, slots and pose for up to 4 players per frame, end to end"}
    (OUT_DIR / "run.json").write_text(json.dumps(run, indent=1) + "\n")


def player_record(person: dict, slot: str | None, keypoints: np.ndarray, H: np.ndarray | None) -> dict:
    """One player in the contract format, with the foot point from pose when the ankles are confident."""
    foot_px = cf.foot_point(person["box"], keypoints)
    return {"track_id": person["track_id"], "slot": slot, "box": person["box"], "score": person["score"],
            "foot_px": [round(foot_px[0], 1), round(foot_px[1], 1)],
            "foot_m": None if H is None else [round(v, 3) for v in cf.to_court(H, foot_px)],
            "kpts": np.round(keypoints, 2).tolist()}


if __name__ == "__main__":
    main()
