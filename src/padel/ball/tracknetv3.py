"""Minimal TrackNetV3 inference (TrackNet only, no InpaintNet) giving ball candidates per frame.

Follows upstream predict.py at the pinned commit (third_party/TrackNetV3):
  - the checkpoint's own seq_len (8) and bg_mode ("concat"): the input is
    the background median image followed by 8 RGB frames, 27 channels;
  - frames are RGB, resized to 512x288 with PIL (bicubic), divided by 255;
  - the model ends in a sigmoid, so its output is already 0 to 1;
  - the test-time temporal ensemble of eval_mode "weight": windows slide by
    1 frame, and each frame's heatmap is the weighted sum of its 8 windows,
    with weights 1,2,3,4,4,3,2,1 (normalised) by position in the window.
    At the first and last 7 frames of a shot, where fewer windows exist,
    upstream takes a plain average of the available ones; so do we.
Our changes:
  - the background median is per shot (never across a cut), from up to 200
    evenly spaced frames of that shot. Each frame is resized to 512x288
    before the median, not after as upstream does: a median of 200
    full-resolution frames needs about 1.2 GB. The two orders give nearly
    the same image, but not bit-identical ones;
  - instead of upstream's single largest blob above 0.5, we keep the top 3
    heatmap peaks (padel.ball.peaks).
InpaintNet (trajectory gap filling) is a later step and is not run here.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from padel.ball.peaks import heatmap_peaks
from padel.io.video import iter_frames

REPO_ROOT = Path(__file__).resolve().parents[3]
TRACKNETV3_MODEL_FILE = REPO_ROOT / "third_party" / "TrackNetV3" / "model.py"
INPUT_WH = (512, 288)          # upstream utils/general.py WIDTH, HEIGHT
MEDIAN_MAX_FRAMES = 200        # frames sampled per shot for the background median


def load_model(weights_path: Path, device: torch.device) -> tuple[torch.nn.Module, int]:
    """TrackNet from upstream model.py with the checkpoint's weights; returns (model, seq_len).

    model.py is loaded from its file, without putting TrackNetV3 on sys.path,
    because its `utils` package name clashes with WASB's.
    """
    spec = importlib.util.spec_from_file_location("tracknetv3_model", TRACKNETV3_MODEL_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    checkpoint = torch.load(weights_path, map_location="cpu", weights_only=False)
    seq_len, bg_mode = checkpoint["param_dict"]["seq_len"], checkpoint["param_dict"]["bg_mode"]
    if bg_mode != "concat":
        raise ValueError(f"expected bg_mode 'concat', the checkpoint has {bg_mode!r}")
    model = module.TrackNet(in_dim=(seq_len + 1) * 3, out_dim=seq_len)
    model.load_state_dict(checkpoint["model"])
    return model.eval().to(device), seq_len


def resize_frame(frame_bgr: np.ndarray) -> np.ndarray:
    """One source frame as RGB uint8 at 512x288, resized with PIL bicubic like upstream."""
    return np.array(Image.fromarray(frame_bgr[..., ::-1]).resize(INPUT_WH, Image.BICUBIC))


def median_frame_indices(start: int, end: int) -> set[int]:
    """Up to MEDIAN_MAX_FRAMES frame indices spread evenly over start <= i < end."""
    count = min(MEDIAN_MAX_FRAMES, end - start)
    return {int(i) for i in np.linspace(start, end - 1, count).round()}


def shot_median(video: Path, start: int, end: int) -> np.ndarray:
    """Background median image (RGB uint8, 288x512) of one shot."""
    wanted = median_frame_indices(start, end)
    samples = [resize_frame(frame) for index, frame in iter_frames(video, start, end) if index in wanted]
    return np.median(np.stack(samples), axis=0).astype(np.uint8)


def ensemble_weights(seq_len: int) -> np.ndarray:
    """Upstream get_ensemble_weight(seq_len, "weight"): 1, 2, ..., 2, 1 by position, summing to 1."""
    half = np.arange(1, (seq_len + 1) // 2 + 1, dtype=np.float32)
    weights = np.concatenate([half, half[::-1][seq_len % 2:]])
    return weights / weights.sum()


def combine_windows(frame: int, windows: dict[int, np.ndarray], seq_len: int) -> np.ndarray:
    """One frame's heatmap from every stored window that contains it.

    windows maps a window's first frame to its (seq_len, H, W) heatmaps.
    With all seq_len windows present the positional weights apply,
    otherwise (shot edges) a plain average, as upstream.
    """
    starts = [s for s in windows if s <= frame < s + seq_len]
    if len(starts) == seq_len:
        weights = ensemble_weights(seq_len)
        return sum(weights[frame - s] * windows[s][frame - s] for s in starts)
    return sum(windows[s][frame - s] for s in starts) / len(starts)


@torch.no_grad()
def window_heatmaps(model, median: np.ndarray, frames: list[np.ndarray], device: torch.device) -> np.ndarray:
    """Heatmaps (seq_len, 288, 512), 0 to 1, for one window of resized RGB frames."""
    stack = np.concatenate([median.transpose(2, 0, 1)] + [f.transpose(2, 0, 1) for f in frames], axis=0)
    x = torch.from_numpy(stack.astype(np.float32) / 255.0)[None].to(device)
    return model(x)[0].float().cpu().numpy()


def to_source_px(x: float, y: float, scale_x: float, scale_y: float) -> tuple[float, float]:
    """Map a heatmap point to source pixels under PIL's resize, which aligns pixel centres."""
    return (x + 0.5) * scale_x - 0.5, (y + 0.5) * scale_y - 0.5


def shot_candidates(model, seq_len: int, video: Path, start: int, end: int, source_wh: tuple[int, int],
                    device: torch.device) -> list[tuple[int, list[tuple[float, float, float]]]]:
    """(frame, peaks in source px) for every frame start <= frame < end of one shot.

    Windows slide by one frame. A frame's heatmap is final once the window
    starting on it has run, because every window containing it starts at or
    before it. Shots shorter than seq_len frames give no output.
    """
    if end - start < seq_len:
        return []
    median = shot_median(video, start, end)
    scale = (source_wh[0] / INPUT_WH[0], source_wh[1] / INPUT_WH[1])
    recent, windows, results = [], {}, []

    def finish(frame: int) -> None:
        heatmap = combine_windows(frame, windows, seq_len)
        results.append((frame, [(*to_source_px(x, y, *scale), s) for x, y, s in heatmap_peaks(heatmap)]))

    for index, frame in iter_frames(video, start, end):
        recent = (recent + [resize_frame(frame)])[-seq_len:]
        if len(recent) < seq_len:
            continue
        first = index - seq_len + 1
        windows[first] = window_heatmaps(model, median, recent, device)
        finish(first)
        windows.pop(first - seq_len + 1, None)   # no later frame is inside this window
    for frame in range(end - seq_len + 1, end):  # tail frames: fewer than seq_len windows
        finish(frame)
    return results
