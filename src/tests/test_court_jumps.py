"""A court fit that jumps while the picture stays still falls back to the last consistent sample (padel.court.jumps)."""

import cv2
import numpy as np

from conftest import broadcast_camera, image_to_court_of
from padel.court.jumps import check_samples


def textured_frame(seed: int = 0) -> np.ndarray:
    """A 1080p frame with blurred noise: plenty of corners to track."""
    rng = np.random.default_rng(seed)
    noise = rng.integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    return cv2.GaussianBlur(noise, (7, 7), 0)


def shifted(frame: np.ndarray, dx: float) -> np.ndarray:
    """The frame moved dx pixels to the right (a pan)."""
    return cv2.warpAffine(frame, np.float32([[1, 0, dx], [0, 1, 0]]), (frame.shape[1], frame.shape[0]),
                          borderMode=cv2.BORDER_REFLECT)


def moved_homography(H: np.ndarray, dx: float) -> np.ndarray:
    """The image-to-court homography of a picture moved dx pixels to the right."""
    return H @ np.array([[1.0, 0.0, -dx], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])


def sample(frame: int, H: np.ndarray, ok: bool = True) -> dict:
    """A court sample like data/derived/court/shot_NNN.json's."""
    return {"frame": frame, "H": H.tolist(), "ok": ok, "line_err_px": 0.2}


def test_lines_that_jump_on_a_still_picture_fall_back():
    H, frame = image_to_court_of(broadcast_camera()), textured_frame()
    samples = [sample(0, H), sample(10, moved_homography(H, 60.0)), sample(20, H)]
    out = check_samples(samples, {0: frame, 10: frame, 20: frame})
    assert "jump" not in out[0] and "jump" not in out[2]
    assert out[1]["jump"]["fallback_frame"] == 0 and out[1]["jump"]["lines_moved_px"] > 50
    assert np.allclose(out[1]["H"], H) and np.allclose(out[1]["H_fit"], moved_homography(H, 60.0))


def test_lines_that_follow_a_pan_are_kept():
    H, frame = image_to_court_of(broadcast_camera()), textured_frame()
    samples = [sample(0, H), sample(10, moved_homography(H, 60.0))]
    out = check_samples(samples, {0: frame, 10: shifted(frame, 60.0)})
    assert all("jump" not in s for s in out)


def test_the_check_is_idempotent_and_skips_samples_that_are_not_ok():
    H, frame = image_to_court_of(broadcast_camera()), textured_frame()
    samples = [sample(0, H), sample(10, moved_homography(H, 60.0)), sample(20, moved_homography(H, 90.0), ok=False)]
    frames = {0: frame, 10: frame, 20: frame}
    once = check_samples(samples, frames)
    assert check_samples(once, frames) == once
    assert "jump" not in once[2]
