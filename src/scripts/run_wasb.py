"""Run WASB (HRNet, tennis weights) on one video and write a ball CSV.

Output columns: Frame (0-based within the video), Visibility, X, Y (source
pixels), Score (WASB's blob score; 0 when no ball). Same columns as
TrackNetV3's predict.py, plus Score. See padel.ball.wasb for what the
wrapper copies from upstream and what it adds.

Usage:
    python src/scripts/run_wasb.py --video data/bakeoff/clips/a_block0.mp4 \
        --out data/bakeoff/raw_preds/wasb/a_block0_ball.csv
"""

from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

import torch

from padel import paths
from padel.ball.wasb import run_wasb

REPO_ROOT = paths.ROOT
DEFAULT_WEIGHTS = REPO_ROOT / "weights" / "wasb" / "wasb_tennis_best.pth.tar"


def pick_device() -> torch.device:
    """CUDA if present, else Apple's MPS, else CPU (the same order as TrackNetV3's predict.py)."""
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    args = parser.parse_args()

    device = pick_device()
    start = time.perf_counter()
    rows = run_wasb(args.video, args.weights, device)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["Frame", "Visibility", "X", "Y", "Score"])
        writer.writeheader()
        writer.writerows(rows)
    seconds = time.perf_counter() - start
    print(f"{len(rows)} frames on {device} in {seconds:.1f} s ({len(rows) / seconds:.1f} fps): {args.out}")


if __name__ == "__main__":
    main()
