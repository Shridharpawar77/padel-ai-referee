"""Write BGR frames to an H.264 MP4 through an ffmpeg pipe (QA videos that play in any browser).

OpenCV's own writer only offers mp4v here, which Chrome and QuickTime do not
play, so frames are piped to ffmpeg's libx264 instead.
"""

from __future__ import annotations

import subprocess
from fractions import Fraction
from pathlib import Path

import numpy as np

QA_CRF = 23          # x264's default quality; QA videos only need to be watchable


class H264Writer:
    """Holds the ffmpeg process that encodes frames of one fixed size (width, height in px)."""

    def __init__(self, path: Path, size: tuple[int, int], fps: Fraction):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.size = size
        self.process = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
             "-s", f"{size[0]}x{size[1]}", "-r", f"{fps.numerator}/{fps.denominator}", "-i", "-",
             "-c:v", "libx264", "-crf", str(QA_CRF), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE)

    def write(self, frame: np.ndarray) -> None:
        """Append one BGR frame of the writer's size."""
        if (frame.shape[1], frame.shape[0]) != self.size:
            raise ValueError(f"frame is {frame.shape[1]}x{frame.shape[0]}, writer expects {self.size}")
        self.process.stdin.write(np.ascontiguousarray(frame).tobytes())

    def close(self) -> None:
        """Finish the file and wait for ffmpeg."""
        self.process.stdin.close()
        if self.process.wait() != 0:
            raise RuntimeError("ffmpeg failed to encode the QA video")
