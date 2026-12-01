"""Frame-accuracy test for padel.io.video on the real Rotterdam clip.

Skipped when the video has not been downloaded (scripts/download_data.py).
"""

import hashlib
import random
from fractions import Fraction
from pathlib import Path

import pytest

from padel.io.video import iter_frames, read_frame, video_info

VIDEO = Path(__file__).resolve().parents[1] / "data" / "raw" / "MO6ZyevAtdU.mp4"
# Keep the sequential read short (about 10 s); 3000 frames span many GOPs.
MAX_TEST_FRAME = 3000
N_RANDOM_FRAMES = 5

needs_video = pytest.mark.skipif(not VIDEO.exists(), reason="source video not downloaded")


def frame_hash(frame) -> str:
    return hashlib.sha256(frame.tobytes()).hexdigest()


@needs_video
def test_video_info_matches_ffprobe():
    info = video_info(VIDEO)
    assert info.n_frames == 27835
    assert info.fps == Fraction(30000, 1001)
    assert (info.width, info.height) == (1920, 1080)


@needs_video
def test_read_frame_matches_sequential_read():
    targets = sorted(random.Random(0).sample(range(MAX_TEST_FRAME), N_RANDOM_FRAMES))
    sequential = {}
    for index, frame in iter_frames(VIDEO, 0, max(targets) + 1):
        if index in targets:
            sequential[index] = frame_hash(frame)
    for index in targets:
        assert frame_hash(read_frame(VIDEO, index)) == sequential[index], f"frame {index}"


@needs_video
def test_iter_frames_from_middle_matches_read_frame():
    first_two = [frame for _, frame in iter_frames(VIDEO, 1500, 1502)]
    assert len(first_two) == 2
    assert frame_hash(first_two[1]) == frame_hash(read_frame(VIDEO, 1501))
