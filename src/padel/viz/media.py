"""Cut the demo clips from the source video and check that the cut is frame-accurate.

A clip is a 720p H.264 MP4 (yuv420p, no audio, `+faststart` so a browser
starts playing before the whole file arrives). The page and the renderer map
clip frame k to source frame source_start_frame + k, so the clip's first
frame must be exactly the shot's start frame: check_first_frame proves it by
comparing pixels.
"""

from __future__ import annotations

import json
import subprocess
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from padel.io.video import read_frame

CLIP_SIZE_PX = (1280, 720)
# x264 quality: clean at 720p for this footage, about 4 Mb/s, so a 30 s clip
# stays far under a static host's 25 MB file limit.
CLIP_CRF = 23
# A keyframe every 15 frames (0.5 s): the page seeks to single frames (event
# rows, frame stepping), and a browser decodes from the previous keyframe.
KEYFRAME_INTERVAL_FRAMES = 15
# Source frames either side of the start compared with the clip's first frame.
NEIGHBOURS_CHECKED = 2


def cut_clip(video: Path, start: int, end: int, fps: Fraction, out: Path) -> None:
    """Re-encode source frames start..end-1 to a 720p browser clip at `out`.

    Seeks to half a frame before `start`: with re-encoding, ffmpeg decodes
    from the previous keyframe and keeps frames whose time is at or after the
    seek point, so frame `start` is the first one kept even if the seconds
    value rounds slightly.

    Timestamps are rewritten to exactly k / fps for the k-th kept frame
    (setpts with N, the frame count) and passed through unchanged
    (-fps_mode passthrough: no frame is duplicated or dropped). Without
    that, ffmpeg kept the seek's leftover fraction of a frame on shot 30 and
    the clip started at 0.033 s, which the page reads as clip frame 1.
    """
    out.parent.mkdir(parents=True, exist_ok=True)
    seek_s = float((start - Fraction(1, 2)) / fps)
    filters = f"setpts=N/({fps.numerator}/{fps.denominator})/TB,scale={CLIP_SIZE_PX[0]}:{CLIP_SIZE_PX[1]}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{seek_s:.6f}", "-i", str(video), "-frames:v", str(end - start),
         "-vf", filters, "-fps_mode", "passthrough", "-an",
         "-c:v", "libx264", "-crf", str(CLIP_CRF), "-preset", "medium", "-g", str(KEYFRAME_INTERVAL_FRAMES),
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)],
        check=True)


def probe_clip(path: Path) -> dict:
    """ffprobe facts about a clip's video stream: frame rate, frame count, start time (s), size (px)."""
    output = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
         "stream=r_frame_rate,avg_frame_rate,nb_read_frames,start_time,width,height,codec_name,pix_fmt",
         "-show_entries", "format=size", "-of", "json", str(path)],
        check=True, capture_output=True, text=True).stdout
    data = json.loads(output)
    stream = data["streams"][0]
    return {"codec": stream["codec_name"], "pix_fmt": stream["pix_fmt"], "r_frame_rate": stream["r_frame_rate"],
            "avg_frame_rate": stream["avg_frame_rate"], "frames": int(stream["nb_read_frames"]),
            "start_time_s": float(stream["start_time"]), "width": stream["width"], "height": stream["height"],
            "size_bytes": int(data["format"]["size"])}


def mean_abs_difference(a: np.ndarray, b: np.ndarray) -> float:
    """Mean absolute pixel difference (0 to 255) of two same-size BGR images."""
    return float(np.mean(np.abs(a.astype(np.int16) - b.astype(np.int16))))


def check_first_frame(clip: Path, video: Path, start: int) -> dict:
    """Compare the clip's first frame with source frames start-2..start+2, scaled to 720p.

    Returns {offset: difference} and the best offset; offset 0 means the clip
    starts exactly on source frame `start`.
    """
    first = read_frame(clip, 0)
    differences = {}
    # Only source frames that exist: a clip of an uploaded video starts at its frame 0 (session M), where frames
    # -2 and -1 would be read as frame 0 again and win the tie as offset -2.
    for offset in range(max(-NEIGHBOURS_CHECKED, -start), NEIGHBOURS_CHECKED + 1):
        source = cv2.resize(read_frame(video, start + offset), CLIP_SIZE_PX, interpolation=cv2.INTER_AREA)
        differences[offset] = round(mean_abs_difference(first, source), 3)
    return {"differences": differences, "best_offset": min(differences, key=differences.get)}
