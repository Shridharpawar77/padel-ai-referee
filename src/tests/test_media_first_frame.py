"""The clip cutter's first-frame check (padel.viz.media), on a clip that starts at the video's first frame (session M:
an uploaded video's only shot starts there)."""

from fractions import Fraction

import cv2
import numpy as np

from padel.viz.media import check_first_frame, cut_clip

FPS = Fraction(30000, 1001)
FRAMES = 10
GREY_STEP = 20                      # frame k is a flat grey of k * 20, so neighbouring frames differ clearly


def write_video(path) -> None:
    """A 1080p video whose frame k is a flat grey of k * GREY_STEP."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), float(FPS), (1920, 1080))
    for k in range(FRAMES):
        writer.write(np.full((1080, 1920, 3), k * GREY_STEP, np.uint8))
    writer.release()


def test_a_clip_from_the_first_frame_matches_offset_zero(tmp_path):
    video, clip = tmp_path / "video.mp4", tmp_path / "clip.mp4"
    write_video(video)
    cut_clip(video, 0, 6, FPS, clip)
    check = check_first_frame(clip, video, 0)
    assert check["best_offset"] == 0
    assert min(check["differences"]) == 0          # no frame before the video's first is compared


def test_a_clip_from_a_later_frame_still_checks_both_sides(tmp_path):
    video, clip = tmp_path / "video.mp4", tmp_path / "clip.mp4"
    write_video(video)
    cut_clip(video, 3, 8, FPS, clip)
    check = check_first_frame(clip, video, 3)
    assert check["best_offset"] == 0
    assert sorted(check["differences"]) == [-2, -1, 0, 1, 2]
