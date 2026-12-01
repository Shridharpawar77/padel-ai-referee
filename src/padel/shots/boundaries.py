"""Shot boundaries with TransNetV2 (CLAUDE.md pipeline step 1).

Uses the transnetv2-pytorch port, whose weights are converted from the
official TensorFlow checkpoint (SOURCES.md). Its parity with the TensorFlow
original is claimed by the port and was not re-checked here, because
TensorFlow is not installed (docs/decisions.md).

Follows the official inference (soCzech/TransNetV2, inference/transnetv2.py):
ffmpeg scales every frame to 48x27 RGB, the network scores windows of 100
frames with a step of 50, and a frame whose single-frame transition
probability is above 0.5 marks a transition.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np
import torch
from transnetv2_pytorch import TransNetV2

# Official defaults (inference/transnetv2.py).
TRANSITION_THRESHOLD = 0.5
SMALL_WIDTH, SMALL_HEIGHT = 48, 27


def weights_path() -> Path:
    """Path of the converted TransNetV2 weights shipped inside the pip package."""
    import transnetv2_pytorch
    return Path(transnetv2_pytorch.__file__).parent / "transnetv2-pytorch-weights.pth"


def read_small_frames(video: Path) -> np.ndarray:
    """Every frame of a video as RGB uint8, shape (n_frames, 27, 48, 3).

    ffmpeg does the scaling, with the same arguments as the official
    inference, so the network sees the pixels it was trained on.
    """
    command = ["ffmpeg", "-v", "error", "-i", str(video), "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-s", f"{SMALL_WIDTH}x{SMALL_HEIGHT}", "pipe:"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, SMALL_HEIGHT, SMALL_WIDTH, 3)


def transition_probabilities(small_frames: np.ndarray) -> np.ndarray:
    """Per-frame probability (0 to 1) that the frame is a shot transition. Runs on CPU.

    The port warns that MPS gives results that differ from the CPU, and the
    whole clip takes a few minutes on CPU, so MPS is not tried.
    """
    model = TransNetV2(device="cpu")
    single_frame, _ = model.predict_frames(torch.from_numpy(small_frames.copy()), quiet=True)
    return single_frame.numpy().astype(np.float32)


def shots_from_probabilities(probabilities: np.ndarray,
                             threshold: float = TRANSITION_THRESHOLD) -> list[tuple[int, int]]:
    """Turn transition probabilities into shots as (start_frame, end_frame) pairs, end exclusive.

    Uses the official predictions_to_scenes rule: a shot ends on the first
    frame above the threshold, and the next shot starts on the first frame
    back below it. Frames inside a multi-frame transition (a dissolve or a
    graphic wipe) belong to no shot.
    """
    scenes = TransNetV2.predictions_to_scenes(probabilities, threshold)
    return [(int(start), int(last) + 1) for start, last in scenes]


# --- Second cut rule: single-frame jumps in the picture ---
# TransNetV2 at 0.5 missed, on this clip, hard cuts from the main camera to
# a close-up (scores 0.18 to 0.50) and every same-camera "jump cut" the
# highlights editor made between two points (scores near 0): same view, but
# the players and score jump (docs/decisions.md, frames checked by eye).
# A cut shows as one frame whose difference to the previous frame is a
# local peak and stands well above the picture's normal motion on BOTH
# sides of it. Using the busier side means the first frames of a fast
# close-up are not taken for cuts just because the shot before was calm.
DIFF_SIZE = (160, 90)         # width, height of the grey frames compared, pixels
SPIKE_MIN_GREY = 3.0          # mean absolute grey difference (0-255); main-camera play is about 0.27
# A spike must clear both sides' medians: QUIET_SIDE_RATIO times the
# calmer side and BUSY_SIDE_RATIO times the busier one. Jump cuts gave 5-8
# against 0.27 on both sides; cuts into a close-up gave 27-30 against 0.2
# and 10-15; normal close-up motion is about 1x its own neighbours.
QUIET_SIDE_RATIO = 8.0
BUSY_SIDE_RATIO = 1.5
SPIKE_CONTEXT_FRAMES = 15     # frames on each side used for the medians
QUIET_FLOOR_GREY = 0.1        # floor on the median, so a frozen picture does not make every change a spike


def frame_differences(video: Path) -> np.ndarray:
    """For every frame, the mean absolute difference to the frame before (0 for frame 0).

    Frames are compared as DIFF_SIZE grey images (0-255). Output length is the frame count.
    """
    from padel.io.video import iter_frames
    differences, previous = [], None
    for _, frame in iter_frames(video):
        grey = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), DIFF_SIZE,
                          interpolation=cv2.INTER_AREA).astype(np.int16)
        differences.append(0.0 if previous is None else float(np.abs(grey - previous).mean()))
        previous = grey
    return np.array(differences, dtype=np.float32)


def difference_spikes(differences: np.ndarray) -> np.ndarray:
    """Boolean per frame: True on frame t-1 when the change from frame t-1 to t is a spike.

    Marking the frame before the change follows TransNetV2's convention: the
    marked frame is the last frame of the outgoing shot. A multi-frame
    dissolve gives one mark, at its largest change.
    """
    marks = np.zeros(len(differences), dtype=bool)
    for t in range(1, len(differences)):
        before = differences[max(1, t - SPIKE_CONTEXT_FRAMES):t]
        after = differences[t + 1:t + 1 + SPIKE_CONTEXT_FRAMES]
        sides = [max(float(np.median(side)), QUIET_FLOOR_GREY) for side in (before, after) if len(side)]
        quiet, busy = (min(sides), max(sides)) if sides else (QUIET_FLOOR_GREY, QUIET_FLOOR_GREY)
        value = differences[t]
        is_peak = value >= differences[max(1, t - 1):t + 2].max()
        marks[t - 1] = (is_peak and value >= SPIKE_MIN_GREY
                        and value >= QUIET_SIDE_RATIO * quiet and value >= BUSY_SIDE_RATIO * busy)
    return marks


def shots_from_both_rules(probabilities: np.ndarray, differences: np.ndarray) -> list[dict]:
    """Shots from TransNetV2 (above 0.5) or a difference spike, with the rule that opened each shot.

    Returns [{"start_frame", "end_frame", "cut_rule"}], end exclusive. cut_rule
    says which rule found the cut before the shot: "transnetv2", "diff_spike",
    "both", or "start" for the first shot.
    """
    by_model = probabilities > TRANSITION_THRESHOLD
    by_diff = difference_spikes(differences)
    shots = shots_from_probabilities((by_model | by_diff).astype(np.float32))
    result, previous_end = [], 1
    for start, end in shots:
        # The marks of this cut run from the previous shot's last frame to the frame before `start`.
        window = slice(previous_end - 1, start)
        previous_end = end
        model, diff = bool(by_model[window].any()), bool(by_diff[window].any())
        rule = "start" if start == 0 else ("both" if model and diff else "transnetv2" if model else "diff_spike")
        result.append({"start_frame": start, "end_frame": end, "cut_rule": rule})
    return result
