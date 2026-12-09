"""Which accelerator the pipeline's two GPU stages may use (session M): a CUDA GPU, else Apple's MPS, else none.

Only the ball detector (src/scripts/run_ball.py) and the player detector (src/scripts/run_players_detect.py) run on an
accelerator, and each still checks it against the CPU on a few frames before trusting it. Shot boundaries,
the shot pre-labels and pose run on the CPU in every case (their own modules say so).

PADEL_DEVICE=cpu in the environment forces the CPU: the app's timing of a server without a GPU (session M).
"""

from __future__ import annotations

import os

import torch

FORCE_ENV = "PADEL_DEVICE"


def accelerator() -> str | None:
    """"cuda" if a CUDA GPU is available, else "mps" if Apple's GPU is, else None (run on the CPU).
    None too when PADEL_DEVICE is "cpu"."""
    if os.environ.get(FORCE_ENV, "").lower() == "cpu":
        return None
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return None
