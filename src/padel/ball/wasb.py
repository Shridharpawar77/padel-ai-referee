"""Minimal inference wrapper for WASB-SBDT (HRNet) with its tennis weights.

Follows WASB's own evaluation path (third_party/WASB-SBDT/src), step by step:
  1. Each frame is read as RGB and warped to 512x288 with WASB's affine
     transform (centre and scale from the frame size, as in
     dataloaders/dataset_loader.py get_transform; for 16:9 video this is a
     plain resize), then normalised with the ImageNet mean and std
     (dataloaders/__init__.py).
  2. Three consecutive frames are stacked into 9 channels. Windows do not
     overlap (configs/detector/tracknetv2.yaml: step 3), so each frame gets
     one heatmap.
  3. Heatmaps go through WASB's own TracknetV2Postprocessor (sigmoid,
     threshold 0.5, connected components, heatmap-weighted centre, mapped back
     to source pixels).
  4. One ball per frame is picked with the rule of WASB's OnlineTracker
     (trackers/online.py): the best-scoring blob within 300 px of the
     previous frame's ball. We re-implement that rule in pick_ball, because
     the upstream class uses np.Inf, which NumPy 2 removed.
One addition: upstream's clip evaluation skips the last 1 or 2 frames when
the frame count is not a multiple of 3; we add one window aligned to the end.

The frames of one video are held in memory at 512x288 (about 0.44 MB each),
so pass one shot, not a whole match.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
WASB_SRC = REPO_ROOT / "third_party" / "WASB-SBDT" / "src"
sys.path.insert(0, str(WASB_SRC))  # WASB's modules import each other as top-level packages

from models.hrnet import HRNet  # noqa: E402
from utils.image import get_affine_transform  # noqa: E402

from padel.ball.peaks import heatmap_peaks  # noqa: E402
from padel.io.video import iter_frames, video_info  # noqa: E402

MODEL_CONFIG = WASB_SRC / "configs" / "model" / "wasb.yaml"
FRAMES_IN = 3                 # wasb.yaml frames_in and frames_out
INPUT_WH = (512, 288)         # wasb.yaml inp_width, inp_height (also the output size)
SCORE_THRESHOLD = 0.5         # configs/detector/tracknetv2.yaml
HEATMAP_SIGMA = 2.5           # configs/dataloader/default.yaml; unused by "concomp", required by the constructor
# configs/tracker/online.yaml. Upstream's value is in pixels of 1280x720
# tennis video; we keep it unchanged for the zero-shot bake-off, which makes the
# gate tighter at 1080p (16% of the frame width instead of 23%). Assumption
# logged in LIMITATIONS.md.
MAX_DISP_PX = 300
IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
WINDOWS_PER_BATCH = 8


class AttrDict(dict):
    """A dict whose keys can also be read as attributes, like OmegaConf.

    HRNet reads cfg.MODEL.EXTRA.DECONV this way; the rest of it uses [].
    This avoids installing OmegaConf for one line.
    """

    def __getattr__(self, name):
        value = self[name]
        return AttrDict(value) if isinstance(value, dict) else value


def load_postprocessor():
    """Build WASB's TracknetV2Postprocessor with the upstream tennis settings.

    detectors/__init__.py imports WASB's training stack (Hydra), which we do
    not install, so postprocessor.py is loaded from its file on its own.
    """
    spec = importlib.util.spec_from_file_location("wasb_postprocessor", WASB_SRC / "detectors" / "postprocessor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = {
        "detector": {"postprocessor": {"score_threshold": SCORE_THRESHOLD, "scales": [0],
                                       "blob_det_method": "concomp", "use_hm_weight": True}},
        "model": {"name": "hrnet"},
        "dataloader": {"heatmap": {"sigmas": [HEATMAP_SIGMA]}},
    }
    return module.TracknetV2Postprocessor(config)


def load_model(weights_path: Path, device: torch.device) -> torch.nn.Module:
    """HRNet built from WASB's wasb.yaml with the given checkpoint, in eval mode."""
    model = HRNet(AttrDict(yaml.safe_load(MODEL_CONFIG.read_text())))
    checkpoint = torch.load(weights_path, map_location="cpu")
    model.load_state_dict(checkpoint["model_state_dict"])
    return model.eval().to(device)


def affine_matrices(width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    """WASB's source-to-input warp and its inverse (input/heatmap px back to source px)."""
    centre = np.array([width / 2.0, height / 2.0], dtype=np.float32)
    scale = max(width, height) * 1.0
    to_input = get_affine_transform(centre, scale, 0, list(INPUT_WH))
    to_source = get_affine_transform(centre, scale, 0, list(INPUT_WH), inv=1)
    return to_input, to_source


def read_warped_frames(video: Path) -> tuple[list[np.ndarray], tuple[int, int]]:
    """All frames of a video as RGB uint8 at 512x288, plus the source (width, height)."""
    capture = cv2.VideoCapture(str(video))
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    to_input, _ = affine_matrices(width, height)
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frames.append(cv2.warpAffine(rgb, to_input, INPUT_WH, flags=cv2.INTER_LINEAR))
    capture.release()
    return frames, (width, height)


def window_starts(n_frames: int) -> list[int]:
    """First frame of each non-overlapping 3-frame window, plus one ending on the last frame."""
    starts = list(range(0, n_frames - FRAMES_IN + 1, FRAMES_IN))
    if n_frames % FRAMES_IN:
        starts.append(n_frames - FRAMES_IN)
    return starts


def to_model_input(frames: list[np.ndarray], starts: list[int]) -> torch.Tensor:
    """Stack windows into a (n_windows, 9, 288, 512) normalised float tensor."""
    windows = []
    for start in starts:
        window = [(frames[start + k] / 255.0 - IMAGENET_MEAN) / IMAGENET_STD for k in range(FRAMES_IN)]
        windows.append(np.concatenate([w.transpose(2, 0, 1) for w in window], axis=0))
    return torch.from_numpy(np.stack(windows).astype(np.float32))


def detect_candidates(model, postprocessor, frames, to_source, device) -> list[list[dict]]:
    """Ball candidates per frame: a list of {"xy": source px, "score"} for each frame."""
    candidates: list[list[dict] | None] = [None] * len(frames)
    starts = window_starts(len(frames))
    for b in range(0, len(starts), WINDOWS_PER_BATCH):
        batch = starts[b:b + WINDOWS_PER_BATCH]
        with torch.no_grad():
            heatmaps = model(to_model_input(frames, batch).to(device))
        inverse = torch.from_numpy(np.stack([to_source] * len(batch)))
        results = postprocessor.run(heatmaps, {0: inverse})
        for i, start in enumerate(batch):
            for k in range(FRAMES_IN):
                if candidates[start + k] is None:  # the end-aligned window repeats frames
                    found = results[i][k][0]
                    candidates[start + k] = [{"xy": xy, "score": s} for xy, s in zip(found["xys"], found["scores"])]
    return candidates


def pick_ball(candidates: list[dict], previous_xy: np.ndarray | None) -> dict | None:
    """WASB OnlineTracker's rule for one frame.

    If the previous frame had a ball, drop candidates MAX_DISP_PX or more away
    from it. Then return the highest-scoring candidate (the first one on a
    tie), or None if none is left. Upstream also computes a motion-based
    quality term, but never uses it (xy_pred is always None in _select_best).
    """
    if previous_xy is not None:
        candidates = [c for c in candidates if np.linalg.norm(c["xy"] - previous_xy) < MAX_DISP_PX]
    return max(candidates, key=lambda c: c["score"], default=None)


def track(candidates: list[list[dict]]) -> list[dict]:
    """Pick one ball per frame; returns Frame, Visibility, X, Y, Score rows (X=Y=0 when none)."""
    rows, previous_xy = [], None
    for frame, frame_candidates in enumerate(candidates):
        ball = pick_ball(frame_candidates, previous_xy)
        previous_xy = None if ball is None else ball["xy"]
        rows.append({"Frame": frame, "Visibility": int(ball is not None),
                     "X": float(ball["xy"][0]) if ball else 0.0,
                     "Y": float(ball["xy"][1]) if ball else 0.0,
                     "Score": float(ball["score"]) if ball else 0.0})
    return rows


def run_wasb(video: Path, weights_path: Path, device: torch.device) -> list[dict]:
    """Track the ball through one video; Frame is the 0-based index within that video."""
    model = load_model(weights_path, device)
    frames, (width, height) = read_warped_frames(video)
    _, to_source = affine_matrices(width, height)
    candidates = detect_candidates(model, load_postprocessor(), frames, to_source, device)
    return track(candidates)


# --- Raw candidates for the pipeline (contract: up to 3 peaks per frame) ---
# The functions above reproduce WASB's own single-ball output. The pipeline
# instead keeps the top heatmap peaks (padel.ball.peaks) and streams one
# shot of the source video, so no clip has to be cut and memory stays flat.


def warp_frame(frame_bgr: np.ndarray, to_input: np.ndarray) -> np.ndarray:
    """One source frame as RGB uint8 at 512x288, with WASB's affine warp."""
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    return cv2.warpAffine(rgb, to_input, INPUT_WH, flags=cv2.INTER_LINEAR)


@torch.no_grad()
def window_heatmaps(model, warped: list[np.ndarray], device: torch.device) -> np.ndarray:
    """Sigmoid heatmaps (3, 288, 512) for one window of 3 warped frames.

    HRNet returns logits; WASB's postprocessor applies the sigmoid, so we do too.
    """
    output = model(to_model_input(warped, [0]).to(device))[0]
    return output.sigmoid()[0].float().cpu().numpy()


def to_source_px(x: float, y: float, to_source: np.ndarray) -> tuple[float, float]:
    """Map a heatmap point to source pixels with WASB's inverse affine."""
    sx, sy = to_source @ np.array([x, y, 1.0])
    return float(sx), float(sy)


def shot_candidates(model, video: Path, start: int, end: int,
                    device: torch.device) -> list[tuple[int, list[tuple[float, float, float]]]]:
    """(frame, peaks in source px) for every frame start <= frame < end of one shot.

    Windows of 3 frames do not overlap (WASB's step 3). If the shot length
    is not a multiple of 3, one last window ends on the last frame and only
    its unseen frames are used. Shots shorter than 3 frames give no output.
    """
    info = video_info(video)
    to_input, to_source = affine_matrices(info.width, info.height)
    results, recent, pending = [], [], []
    for index, frame in iter_frames(video, start, end):
        recent = (recent + [warp_frame(frame, to_input)])[-FRAMES_IN:]
        pending.append(index)
        if len(pending) == FRAMES_IN:
            results += _peaks_for(model, recent, pending, device, to_source)
            pending = []
    if pending and len(recent) == FRAMES_IN:   # end-aligned last window
        results += _peaks_for(model, recent, pending, device, to_source)
    return results


def _peaks_for(model, window, wanted_frames, device, to_source):
    """Peaks (source px) for the last len(wanted_frames) frames of a 3-frame window."""
    heatmaps = window_heatmaps(model, window, device)[FRAMES_IN - len(wanted_frames):]
    return [(frame, [(*to_source_px(x, y, to_source), s) for x, y, s in heatmap_peaks(hm)])
            for frame, hm in zip(wanted_frames, heatmaps)]
