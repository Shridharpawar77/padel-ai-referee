"""Detect and track people in every candidate live shot (RF-DETR Small + ByteTrack).

Writes data/derived/players/raw/shot_<id>.jsonl (one line per frame:
{frame, people: [{track_id, box, score}]}) and raw/run.json (device, FPS).
The court constraint, slots and pose are added later by
src/scripts/run_players_assign.py, which writes the contract files.
Resumable: shots with a finished file are skipped.

Usage:
    python src/scripts/run_players_detect.py
"""

from __future__ import annotations

import argparse
import os

# Must be set before torch is imported: MPS ops that are missing run on the CPU instead of failing.
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

import json  # noqa: E402
import time  # noqa: E402
from fractions import Fraction  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402

from padel import paths
from padel.io.derived import add_data_argument, derived_dir, set_data_dir
from padel.io.meta import make_meta, model_entry  # noqa: E402
from padel.io.video import iter_frames  # noqa: E402
from padel.device import accelerator  # noqa: E402
from padel.players import detect  # noqa: E402

REPO_ROOT = paths.ROOT
LIVE_MIN_P = 0.3            # same candidate live shots as the ball runs
CHECK_FRAMES = 10           # frames for the accelerator-against-CPU check (MPS on this Mac, CUDA on a server)
GPU_MAX_BOX_DIFF_PX = 1.0   # largest allowed box-corner difference between the accelerator and the CPU
torch.manual_seed(0)


def raw_dir() -> Path:
    """data/derived/players/raw (or under --data): detections and tracks before the court constraint."""
    return derived_dir() / "players" / "raw"


def candidate_shots() -> list[dict]:
    """Candidate live shots (pre-label live or p_live >= 0.3), highest p_live first."""
    shots = {s["shot_id"]: s for s in json.loads((derived_dir() / "shots.json").read_text())["shots"]}
    prelabels = json.loads((derived_dir() / "shot_prelabels.json").read_text())["shots"]
    live = [p for p in prelabels if p["prelabel"] == "live" or p["p_live"] >= LIVE_MIN_P]
    return [shots[p["shot_id"]] for p in sorted(live, key=lambda p: -p["p_live"])]


def boxes_on(device: str, frames: list[np.ndarray]) -> list[np.ndarray]:
    """Person boxes, sorted, for each frame on the given device."""
    model = detect.load_detector(device)
    return [np.array(sorted(detect.detect_people(model, f).xyxy.tolist())) for f in frames]


def pick_device(video: Path, shot: dict) -> tuple[str, dict]:
    """The accelerator (padel.device: CUDA, else MPS) if there is one and it gives the same boxes as the CPU on
    CHECK_FRAMES frames, otherwise the CPU."""
    name = accelerator()
    if name is None:
        return "cpu", {"accelerator": None}
    frames = [f for _, f in iter_frames(video, shot["start_frame"], shot["start_frame"] + CHECK_FRAMES)]
    on_cpu, on_gpu = boxes_on("cpu", frames), boxes_on(name, frames)
    same_counts = all(len(a) == len(b) for a, b in zip(on_cpu, on_gpu))
    diff = max((float(np.abs(a - b).max()) for a, b in zip(on_cpu, on_gpu) if len(a)), default=0.0) \
        if same_counts else float("inf")
    check = {"accelerator": name, "check_frames": CHECK_FRAMES, "same_counts": same_counts,
             "max_box_diff_px": diff, "tolerance_px": GPU_MAX_BOX_DIFF_PX}
    return (name if diff <= GPU_MAX_BOX_DIFF_PX else "cpu"), check


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)
    shots_doc = json.loads((derived_dir() / "shots.json").read_text())
    video, fps = REPO_ROOT / shots_doc["video"], Fraction(shots_doc["fps"])
    todo = [s for s in candidate_shots() if not (raw_dir() / f"shot_{s['shot_id']:03d}.jsonl").exists()]
    print(f"{len(todo)} shots to do", flush=True)
    if not todo:
        return
    device, check = pick_device(video, todo[0])
    print("device", device, check, flush=True)
    model = detect.load_detector(device)
    raw_dir().mkdir(parents=True, exist_ok=True)
    for shot in todo:
        started = time.time()
        rows = detect.track_shot(model, video, shot["start_frame"], shot["end_frame"], float(fps))
        seconds = time.time() - started
        path = raw_dir() / f"shot_{shot['shot_id']:03d}.jsonl"
        temporary = path.with_suffix(".jsonl.tmp")
        temporary.write_text("".join(json.dumps(r) + "\n" for r in rows))
        os.replace(temporary, path)   # the file exists only once the shot is complete
        with (raw_dir() / "timing.jsonl").open("a") as f:
            f.write(json.dumps({"shot_id": shot["shot_id"], "frames": len(rows), "seconds": round(seconds, 2)}) + "\n")
        timings = [json.loads(line) for line in (raw_dir() / "timing.jsonl").read_text().splitlines()]
        frames, total = sum(t["frames"] for t in timings), sum(t["seconds"] for t in timings)
        run = {"meta": make_meta([model_entry("RF-DETR Small (COCO)", "rfdetr 1.12.1", detect.WEIGHTS)]),
               "device": device, "device_check": check,
               "tracker": f"trackers 2.6.1 ByteTrackTracker (activation {detect.TRACK_ACTIVATION_THRESHOLD}, "
                          f"high confidence {detect.HIGH_CONFIDENCE_THRESHOLD}, lost after {detect.LOST_TRACK_FRAMES})",
               "detection_threshold": detect.DETECTION_THRESHOLD, "shots": len(timings), "frames": frames,
               "seconds": round(total, 1), "fps": round(frames / total, 2)}
        (raw_dir() / "run.json").write_text(json.dumps(run, indent=1) + "\n")
        print(f"shot {shot['shot_id']}: {len(rows)} frames in {seconds:.0f} s ({len(rows) / seconds:.1f} fps)",
              flush=True)


if __name__ == "__main__":
    main()
