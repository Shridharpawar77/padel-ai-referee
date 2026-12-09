"""Review media under data/review/media/: shot thumbnails, 720p rally clips, contact crops and Part 3 frames.

Clips are cut by frame index with ffmpeg's trim filter (it decodes every
frame, so clip frame 0 is exactly the shot's start frame) and re-encoded to
720p H.264 at the source's 30000/1001 fps, so the page can map video time to
a source frame: frame = round(mediaTime x 30000/1001) + the clip's start frame.
check_clip_timing() verifies that mapping against ffprobe for every clip.
"""

from __future__ import annotations

import subprocess
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

from padel.io.video import iter_frames, read_frame
from padel.qa import QA_SIZE, QA_SCALE, crop

THUMB_SIZE = (320, 180)
THUMB_POSITIONS = (0.1, 0.5, 0.9)     # three looks at a shot: early, middle, late
CROP_720P_PX = 240                    # crop side at 720p: about 2.4 m at the near baseline, room for the motion
CROP_OFFSETS = (-2, 0, 2)             # "before, at, after": 2 frames either side show the change of direction
CLIP_CRF = 23
JPEG_QUALITY = 85
MAX_TIMING_ERROR_FRAMES = 0.25        # ffprobe's frame times must sit within a quarter frame of the mapping


def cut_clip(source: Path, start: int, end: int, out: Path) -> None:
    """Source frames [start, end) to a 720p H.264 MP4 at 30000/1001 fps, no audio."""
    out.parent.mkdir(parents=True, exist_ok=True)
    video_filter = f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,scale={QA_SIZE[0]}:{QA_SIZE[1]}"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(source), "-vf", video_filter, "-an", "-r", "30000/1001",
                    "-c:v", "libx264", "-crf", str(CLIP_CRF), "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(out)], check=True)


def frame_times(path: Path) -> list[float]:
    """Presentation time (s) of every decoded frame of a video, from ffprobe."""
    output = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                             "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(path)],
                            capture_output=True, text=True, check=True).stdout
    return [float(line.strip().strip(",")) for line in output.splitlines() if line.strip()]


def time_to_frame(media_time_s: float, clip_start_frame: int, fps: Fraction = Fraction(30000, 1001)) -> int:
    """The page's mapping (src/review/review.js): source frame shown at a clip's media time."""
    return round(media_time_s * fps) + clip_start_frame


def check_clip_timing(path: Path, n_frames: int, fps: Fraction = Fraction(30000, 1001)) -> dict:
    """Does clip frame i sit at i / fps (within MAX_TIMING_ERROR_FRAMES), and does the clip hold n_frames?"""
    times = frame_times(path)
    errors = [abs(t * fps - i) for i, t in enumerate(times)]
    return {"frames": len(times), "expected_frames": n_frames, "max_error_frames": round(float(max(errors)), 4),
            "ok": len(times) == n_frames and max(errors) <= MAX_TIMING_ERROR_FRAMES}


def save_jpeg(path: Path, image: np.ndarray) -> None:
    """Write a JPEG, making its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), image, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])


def thumbnails(source: Path, shot: dict, out_dir: Path) -> None:
    """shot_NNN_k.jpg for k = 0, 1, 2 at 10%, 50% and 90% of the shot."""
    length = shot["end_frame"] - shot["start_frame"]
    for k, position in enumerate(THUMB_POSITIONS):
        frame = shot["start_frame"] + min(length - 1, int(position * length))
        thumb = cv2.resize(read_frame(source, frame), THUMB_SIZE, interpolation=cv2.INTER_AREA)
        save_jpeg(out_dir / f"shot_{shot['shot_id']:03d}_{k}.jpg", thumb)


def contact_crops(source: Path, shot: dict, contacts: list[dict], out_dir: Path) -> None:
    """c<id>_<k>.jpg: 720p crops around each contact's ball at the frames before, at and after it."""
    wanted: dict[int, list[tuple[dict, int]]] = {}
    for c in contacts:
        for k, offset in enumerate(CROP_OFFSETS):
            frame = min(max(c["frame"] + offset, shot["start_frame"]), shot["end_frame"] - 1)
            wanted.setdefault(frame, []).append((c, k))
    for frame, image in iter_frames(source, min(wanted), max(wanted) + 1):
        if frame not in wanted:
            continue
        small = cv2.resize(image, QA_SIZE, interpolation=cv2.INTER_AREA)
        for c, k in wanted[frame]:
            centre = (c["ball_px"][0] * QA_SCALE, c["ball_px"][1] * QA_SCALE)
            tile = crop(small, centre, CROP_720P_PX)
            cv2.circle(tile, (CROP_720P_PX // 2, CROP_720P_PX // 2), 14, (0, 255, 255), 1, cv2.LINE_AA)
            save_jpeg(out_dir / f"c{c['id']:03d}_{k}.jpg", tile)


def part3_images(source: Path, frames: list[int], out_dir: Path) -> None:
    """f<frame>.jpg: each Part 3 frame at 720p, with nothing drawn (the page draws the tracked ball)."""
    for frame in frames:
        path = out_dir / f"f{frame:06d}.jpg"
        if not path.exists():
            save_jpeg(path, cv2.resize(read_frame(source, frame), QA_SIZE, interpolation=cv2.INTER_AREA))
