"""Read frames from a video by 0-based frame index, at the video's native rate.

Frame i is the i-th frame of a plain sequential decode. read_frame seeks with
OpenCV; on the Rotterdam clip (H.264 with B-frames) that seek was checked to
return exactly the same pixels as a sequential read (src/tests/test_video.py), so
OpenCV is used throughout. PyAV is not imported here: loading both PyAV and
OpenCV in one process loads two copies of FFmpeg's libavdevice.

Frames are BGR uint8 arrays of shape (height, width, 3), always at the
video's own resolution.
"""

from __future__ import annotations

import subprocess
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


# --- Helpers for the lossless bake-off clips (src/scripts/bakeoff_make_clips.py,
# src/scripts/label_ball.py). Written in an earlier session, restored here after
# the rewrite above dropped them by mistake.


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

    Sequential decoding, independent of seeking. (OpenCV seeking was later
    checked to be exact on the Rotterdam source, src/tests/test_video.py.)
    Meant for short clips: it decodes up to the last index.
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
