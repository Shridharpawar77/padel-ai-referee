"""2D body keypoints with RTMPose-m (rtmlib, ONNX Runtime on the CPU).

Weights: rtmpose-m_simcc-body7_pt-body7_420e-256x192 (OpenMMLab's ONNX SDK
export, SOURCES.md), 17 COCO keypoints. Its pipeline.json says to_rgb: true
and rtmlib does not convert colour itself, so frames are given as RGB.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from rtmlib import RTMPose

REPO_ROOT = Path(__file__).resolve().parents[3]
RTMPOSE_DIR = (REPO_ROOT / "weights" / "rtmpose" / "20230831" / "rtmpose_onnx"
               / "rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504")
RTMPOSE_ONNX = RTMPOSE_DIR / "end2end.onnx"
INPUT_SIZE = (192, 256)   # width, height the model was trained at (rtmlib's order)


def load_pose() -> RTMPose:
    """RTMPose-m on ONNX Runtime (CPU)."""
    return RTMPose(onnx_model=str(RTMPOSE_ONNX), model_input_size=INPUT_SIZE,
                   backend="onnxruntime", device="cpu")


def estimate_pose(pose: RTMPose, frame_bgr: np.ndarray, boxes: list[list[float]]) -> np.ndarray:
    """Keypoints for each box: array (n_boxes, 17, 3) of x px, y px, score (source pixels)."""
    if not boxes:
        return np.zeros((0, 17, 3), dtype=np.float32)
    keypoints, scores = pose(np.ascontiguousarray(frame_bgr[..., ::-1]), bboxes=boxes)
    return np.concatenate([keypoints, scores[..., None]], axis=2).astype(np.float32)
