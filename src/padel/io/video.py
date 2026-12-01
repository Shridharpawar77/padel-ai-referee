"""Read frames from a video by 0-based frame index, at the video's native rate.

Frame i is the i-th frame of a plain sequential decode. read_frame seeks with
OpenCV; on the Rotterdam clip (H.264 with B-frames) that seek was checked to
return exactly the same pixels as a sequential read (tests/test_video.py), so
OpenCV is used throughout. PyAV is not imported here: loading both PyAV and
OpenCV in one process loads two copies of FFmpeg's libavdevice.

Frames are BGR uint8 arrays of shape (height, width, 3), always at the
video's own resolution.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from typing import Iterator, NamedTuple

import cv2
import numpy as np

# OpenCV reports fps as a float (29.97002997 for 30000/1001). Broadcast rates
# have denominators of 1 or 1001, so the nearest fraction with a denominator
# up to 1001 recovers the exact rate.
MAX_FPS_DENOMINATOR = 1001


class VideoInfo(NamedTuple):
    """Basic facts about a video stream."""

    n_frames: int   # frames in the stream
    fps: Fraction   # frames per second, exact
    width: int      # pixels
    height: int     # pixels


def video_info(path: Path) -> VideoInfo:
    """Return frame count, exact fps and frame size (pixels) of a video."""
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise FileNotFoundError(f"cannot open video: {path}")
    info = VideoInfo(
        n_frames=int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
        fps=Fraction(capture.get(cv2.CAP_PROP_FPS)).limit_denominator(MAX_FPS_DENOMINATOR),
        width=int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        height=int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
    )
    capture.release()
    return info


def frame_to_seconds(frame: int, fps: Fraction) -> float:
    """Start time in seconds of a 0-based frame index."""
    return float(frame / fps)


def iter_frames(path: Path, start: int = 0, end: int | None = None) -> Iterator[tuple[int, np.ndarray]]:
    """Yield (frame_index, BGR frame) for start <= frame_index < end.

    end=None reads to the end of the video. Seeks once to `start`, then
    decodes sequentially, which is much faster than one seek per frame.
    """
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        raise FileNotFoundError(f"cannot open video: {path}")
    if start > 0:
        capture.set(cv2.CAP_PROP_POS_FRAMES, start)
    index = start
    while end is None or index < end:
        ok, frame = capture.read()
        if not ok:
            break
        yield index, frame
        index += 1
    capture.release()


def read_frame(path: Path, index: int) -> np.ndarray:
    """Return one frame (BGR, full resolution) by its 0-based index."""
    for _, frame in iter_frames(path, index, index + 1):
        return frame
    raise IndexError(f"frame {index} is past the end of {path}")
