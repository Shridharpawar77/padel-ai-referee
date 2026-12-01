"""Video helpers: frame-exact clip cutting and frame reading."""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np


def cut_clip_lossless(source: Path, first_frame: int, last_frame: int, out_path: Path) -> None:
    """Copy source frames first_frame..last_frame (inclusive, 0-based) to a new mp4.

    Cuts by frame index with ffmpeg's trim filter, which decodes every frame,
    so the clip starts exactly on first_frame. x264 with -qp 0 is lossless for
    the source's yuv420p pixels, so models see exactly the source frames.
    Audio is dropped.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    trim = f"trim=start_frame={first_frame}:end_frame={last_frame + 1},setpts=PTS-STARTPTS"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-vf", trim, "-an",
         "-c:v", "libx264", "-qp", "0", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out_path)],
        check=True,
    )


def frame_md5s(video: Path, first_frame: int = 0, last_frame: int | None = None) -> list[str]:
    """MD5 of each decoded frame's pixels (ffmpeg framemd5), optionally for a frame range."""
    command = ["ffmpeg", "-v", "error", "-i", str(video), "-an"]
    if last_frame is not None:
        command += ["-vf", f"trim=start_frame={first_frame}:end_frame={last_frame + 1}"]
    command += ["-f", "framemd5", "-"]
    output = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    return [line.split(",")[-1].strip() for line in output.splitlines() if not line.startswith("#")]


def read_frames(video: Path, indices: list[int]) -> dict[int, np.ndarray]:
    """Read the given 0-based frames (BGR) by decoding the video from the start.

    Sequential decoding avoids OpenCV seeking, which can land on the wrong
    frame in H.264. Meant for short clips: it decodes up to the last index.
    """
    wanted = set(indices)
    frames: dict[int, np.ndarray] = {}
    capture = cv2.VideoCapture(str(video))
    index = 0
    while len(frames) < len(wanted):
        ok, frame = capture.read()
        if not ok:
            raise ValueError(f"{video} ended at frame {index}; wanted up to {max(wanted)}")
        if index in wanted:
            frames[index] = frame
        index += 1
    capture.release()
    return frames
