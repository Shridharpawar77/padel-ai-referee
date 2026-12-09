"""Run one ball model over whole shots and write up to 3 ball candidates per frame.

Outputs (gitignored), per the shared data contract:
    data/derived/ball/<model>/shot_<id>.csv   frame,rank,x,y,score (source px)
    data/derived/ball/<model>/run.json        meta, device, CPU, frames, seconds, FPS
    data/derived/ball/<model>/timing.jsonl    one line per finished shot (frames, seconds)

Shot sets:
    stretches   the shots holding the 5 bake-off stretches (bakeoff_stretches.json)
    live        candidate live shots: pre-label live or p_live >= 0.3, highest p_live first

Whole shots are always processed, so a stretch's frames get the same
context (window alignment, background median) as in the full run, and a
shot finished in the stretch run is skipped by the live run. FPS is end to
end: decoding, resizing, the median, the model and the peak search.

Usage:
    python src/scripts/run_ball.py --model wasb_tennis --shots stretches
    python src/scripts/run_ball.py --model tracknetv3 --shots live
"""

from __future__ import annotations

import os

# Must be set before torch is imported: MPS ops that are missing run on the CPU instead of failing.
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import platform  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402

from padel import paths
from padel.ball import tracknetv3, wasb  # noqa: E402
from padel.device import accelerator  # noqa: E402
from padel.io.ball_candidates import candidate_rows, write_candidates  # noqa: E402
from padel.io.derived import add_data_argument, derived_dir, set_data_dir
from padel.io.meta import make_meta, model_entry  # noqa: E402
from padel.io.video import iter_frames, video_info  # noqa: E402

REPO_ROOT = paths.ROOT
WEIGHTS = {"wasb_tennis": REPO_ROOT / "weights" / "wasb" / "wasb_tennis_best.pth.tar",
           "tracknetv3": REPO_ROOT / "weights" / "tracknetv3" / "TrackNet_best.pt"}
VERSIONS = {"wasb_tennis": "WASB-SBDT 923462c, HRNet, tennis weights",
            "tracknetv3": "TrackNetV3 6eda442, TrackNet only (no InpaintNet), badminton weights"}
LIVE_MIN_P = 0.3          # plan: candidate live shots have pre-label live or p_live >= 0.3
CHECK_FRAMES = 10         # frames for the accelerator-against-CPU check (MPS on this Mac, CUDA on a server)
GPU_MAX_ABS_DIFF = 1e-3   # heatmap units (0 to 1): above this, the accelerator is not trusted and the CPU is used
torch.manual_seed(0)


def shot_list(which: str) -> list[dict]:
    """Shots to process, in order: the stretch shots, or candidate live shots by p_live."""
    shots = {s["shot_id"]: s for s in json.loads((derived_dir() / "shots.json").read_text())["shots"]}
    if which == "stretches":
        stretches = json.loads((derived_dir() / "bakeoff_stretches.json").read_text())["stretches"]
        return [shots[s["shot_id"]] for s in stretches]
    prelabels = json.loads((derived_dir() / "shot_prelabels.json").read_text())["shots"]
    live = [p for p in prelabels if p["prelabel"] == "live" or p["p_live"] >= LIVE_MIN_P]
    return [shots[p["shot_id"]] for p in sorted(live, key=lambda p: -p["p_live"])]


def load(model_name: str, device: torch.device):
    """The model (and TrackNetV3's seq_len) on the given device."""
    if model_name == "wasb_tennis":
        return wasb.load_model(WEIGHTS[model_name], device), None
    return tracknetv3.load_model(WEIGHTS[model_name], device)


def check_heatmaps(model_name: str, loaded, frames: list[np.ndarray], device: torch.device) -> np.ndarray:
    """All heatmaps from the windows that fit in `frames` (BGR, full size), stacked."""
    model, seq_len = loaded
    if model_name == "wasb_tennis":
        to_input, _ = wasb.affine_matrices(frames[0].shape[1], frames[0].shape[0])
        warped = [wasb.warp_frame(f, to_input) for f in frames]
        return np.concatenate([wasb.window_heatmaps(model, warped[i:i + 3], device)
                               for i in range(0, len(warped) - 2, 3)])
    resized = [tracknetv3.resize_frame(f) for f in frames]
    median = np.median(np.stack(resized), axis=0).astype(np.uint8)
    return np.concatenate([tracknetv3.window_heatmaps(model, median, resized[i:i + seq_len], device)
                           for i in range(len(resized) - seq_len + 1)])


def pick_device(model_name: str, video: Path, shot: dict) -> tuple[torch.device, dict]:
    """The accelerator (padel.device: CUDA, else MPS) if there is one and it matches the CPU on CHECK_FRAMES
    frames, otherwise the CPU."""
    name = accelerator()
    if name is None:
        return torch.device("cpu"), {"accelerator": None}
    frames = [f for _, f in iter_frames(video, shot["start_frame"], shot["start_frame"] + CHECK_FRAMES)]
    cpu, gpu = torch.device("cpu"), torch.device(name)
    on_cpu = check_heatmaps(model_name, load(model_name, cpu), frames, cpu)
    on_gpu = check_heatmaps(model_name, load(model_name, gpu), frames, gpu)
    diff = float(np.abs(on_cpu - on_gpu).max())
    check = {"accelerator": name, "check_frames": CHECK_FRAMES, "max_abs_heatmap_diff": diff,
             "tolerance": GPU_MAX_ABS_DIFF}
    return (gpu if diff <= GPU_MAX_ABS_DIFF else cpu), check


def run_shot(model_name: str, loaded, video: Path, shot: dict, source_wh, device) -> list[dict]:
    """Candidate rows for every frame of one shot."""
    model, seq_len = loaded
    start, end = shot["start_frame"], shot["end_frame"]
    if model_name == "wasb_tennis":
        results = wasb.shot_candidates(model, video, start, end, device)
    else:
        results = tracknetv3.shot_candidates(model, seq_len, video, start, end, source_wh, device)
    return [row for frame, peaks in results for row in candidate_rows(frame, peaks)]


def cpu_name() -> str:
    """The CPU's marketing name on macOS (for example "Apple M4"), else platform.processor()."""
    if platform.system() == "Darwin":
        return subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True,
                              text=True).stdout.strip()
    return platform.processor()


def write_run_json(out_dir: Path, model_name: str, device: torch.device, check: dict) -> None:
    """run.json from all lines of timing.jsonl (so it stays right across restarts)."""
    timings = [json.loads(line) for line in (out_dir / "timing.jsonl").read_text().splitlines()]
    frames, seconds = sum(t["frames"] for t in timings), sum(t["seconds"] for t in timings)
    run = {"meta": make_meta([model_entry(model_name, VERSIONS[model_name], WEIGHTS[model_name])]),
           "device": str(device), "device_check": check, "cpu": cpu_name(), "torch": torch.__version__,
           "batch_size": 1, "shots": len(timings), "frames": frames, "seconds": round(seconds, 1),
           "fps": round(frames / seconds, 2) if seconds else None,
           "fps_note": "end to end per shot: decode, resize, background median (TrackNetV3), model, peak search"}
    (out_dir / "run.json").write_text(json.dumps(run, indent=1) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", choices=sorted(WEIGHTS), required=True)
    parser.add_argument("--shots", choices=["stretches", "live"], required=True)
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)

    video = REPO_ROOT / json.loads((derived_dir() / "shots.json").read_text())["video"]
    info = video_info(video)
    out_dir = derived_dir() / "ball" / args.model
    todo = [s for s in shot_list(args.shots) if not (out_dir / f"shot_{s['shot_id']:03d}.csv").exists()]
    print(f"{args.model}: {len(todo)} shots to do", flush=True)
    if not todo:
        return
    device, check = pick_device(args.model, video, todo[0])
    print("device", device, check, flush=True)
    loaded = load(args.model, device)
    for shot in todo:
        started = time.time()
        rows = run_shot(args.model, loaded, video, shot, (info.width, info.height), device)
        seconds = time.time() - started
        write_candidates(out_dir / f"shot_{shot['shot_id']:03d}.csv", rows)
        frames = shot["end_frame"] - shot["start_frame"]
        with (out_dir / "timing.jsonl").open("a") as f:
            f.write(json.dumps({"shot_id": shot["shot_id"], "frames": frames, "seconds": round(seconds, 2)}) + "\n")
        write_run_json(out_dir, args.model, device, check)
        print(f"shot {shot['shot_id']}: {frames} frames in {seconds:.0f} s ({frames / seconds:.1f} fps)", flush=True)


if __name__ == "__main__":
    main()
