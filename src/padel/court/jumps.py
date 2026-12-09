"""Court samples whose lines jump while the picture stays still: wrong fits that the line error misses.

The fit (padel.court.fit) scores a sample by how well the projected model
lines sit on line pixels, so a fit that locks onto other lines can score as
well as the right one: on dev shot 30 from frame 9071 the samples had a
line error of 0.0 to 0.4 px but the far baseline was drawn about 55 px off,
with the camera still (demo report, session D).

The check compares each sample with the last consistent one (the anchor):
- the court lines' move: the largest pixel distance between court
  landmarks drawn by the two homographies;
- the picture's move: the same landmarks of the anchor carried by the image
  motion between the two frames (a similarity fitted with RANSAC to optical
  flow on corners, broadcast graphics masked).
When the picture moves by at most STILL_PX but the lines by more than
JUMP_PX, the sample's fit is wrong: it falls back to the anchor's
homography (the camera did not move, so the anchor still fits) and is
flagged. Otherwise the sample becomes the next anchor.

Units: pixels (1920x1080 source), frames.
"""

from __future__ import annotations

import cv2
import numpy as np

from padel.court.model import apply_homography, landmarks

# The picture counts as still when no landmark moves more than this under the
# image motion: a ball-width, about what corner tracking jitters by across 10
# frames of a broadcast camera holding still.
STILL_PX = 4.0
# The court's lines (median over the landmarks) may move this much between
# two fits of a still picture before the later fit is wrong. Over the 46
# live shots, good fits of a still camera differ by 0 to 4 px (one pair 12
# px: dev shot 30, frames 8491 and 8501); the wrong fits on dev shots 30
# (from 9071) and 25 (7669) moved 64 to 68 px.
JUMP_PX = 20.0
# Broadcast graphics stay put when the camera moves, so their corners would
# vote for "no motion": the scorebug (top left) and the channel logo (top right).
GRAPHICS_BOXES_PX = ((0, 0, 520, 150), (1580, 40, 1900, 130))
MAX_CORNERS = 400            # corners tracked per frame pair
FLOW_SCALE = 0.5             # track at half resolution (enough for a few-pixel answer, 4 times faster)
RANSAC_PX = 2.0              # inlier distance for the similarity, at full resolution
MIN_INLIERS = 30             # fewer agreeing corners: the image motion is unknown


def landmark_pixels(image_to_court: np.ndarray) -> np.ndarray:
    """The court's named landmarks (src/configs/court.yaml) drawn in the image by a homography, (N, 2) px."""
    points = np.stack(list(landmarks().values()))
    return apply_homography(np.linalg.inv(image_to_court), points)


def lines_moved_px(H_a: np.ndarray, H_b: np.ndarray) -> float:
    """Median pixel distance between the court landmarks as two homographies draw them.

    The median, not the largest: consecutive good fits of a still camera
    differ by up to 15 px at one corner (dev shot 32, the near-left corner,
    often behind a player) while the other landmarks agree within 0 to 5 px.
    A wrong fit moves most of the court.
    """
    return float(np.median(np.linalg.norm(landmark_pixels(H_a) - landmark_pixels(H_b), axis=1)))


def graphics_mask(shape: tuple[int, int]) -> np.ndarray:
    """255 where corners may be tracked, 0 on the broadcast graphics (full-resolution boxes scaled to `shape`)."""
    mask = np.full(shape, 255, np.uint8)
    for x1, y1, x2, y2 in GRAPHICS_BOXES_PX:
        mask[int(y1 * FLOW_SCALE):int(y2 * FLOW_SCALE), int(x1 * FLOW_SCALE):int(x2 * FLOW_SCALE)] = 0
    return mask


def image_motion(frame_a: np.ndarray, frame_b: np.ndarray) -> np.ndarray | None:
    """The 2x3 similarity (full-resolution px) that carries frame_a's background onto frame_b; None if unknown."""
    small = [cv2.cvtColor(cv2.resize(f, None, fx=FLOW_SCALE, fy=FLOW_SCALE), cv2.COLOR_BGR2GRAY) for f in (frame_a, frame_b)]
    corners = cv2.goodFeaturesToTrack(small[0], MAX_CORNERS, 0.01, 8, mask=graphics_mask(small[0].shape))
    if corners is None:
        return None
    moved, status, _ = cv2.calcOpticalFlowPyrLK(small[0], small[1], corners, None)
    found = status.ravel() == 1
    if found.sum() < MIN_INLIERS:
        return None
    M, inliers = cv2.estimateAffinePartial2D(corners[found] / FLOW_SCALE, moved[found] / FLOW_SCALE,
                                             method=cv2.RANSAC, ransacReprojThreshold=RANSAC_PX)
    return M if M is not None and inliers.sum() >= MIN_INLIERS else None


def picture_moved_px(M: np.ndarray, H_anchor: np.ndarray) -> float:
    """Largest pixel move of the anchor's court landmarks under the image motion M (largest, to be strict
    about calling the picture still)."""
    points = landmark_pixels(H_anchor)
    carried = points @ M[:, :2].T + M[:, 2]
    return float(np.max(np.linalg.norm(carried - points, axis=1)))


def check_samples(samples: list[dict], frames: dict[int, np.ndarray]) -> list[dict]:
    """The samples with jumps replaced by the anchor's homography and flagged (see the module docstring).

    samples: a court file's samples in frame order ({frame, H, ok, ...}); frames: {frame: BGR image}.
    A flagged sample keeps its own fit as H_fit and gets jump = {lines_moved_px,
    picture_moved_px, fallback_frame}. Samples that are not ok are left alone.
    """
    anchor = None
    out = []
    for s in samples:
        s = {k: v for k, v in s.items() if k not in ("jump", "H_fit")} | ({"H": s["H_fit"]} if "H_fit" in s else {})
        if not s["ok"]:
            out.append(s)
            continue
        if anchor is not None:
            H, H_anchor = np.array(s["H"]), np.array(anchor["H"])
            M = image_motion(frames[anchor["frame"]], frames[s["frame"]])
            lines = lines_moved_px(H_anchor, H)
            picture = None if M is None else picture_moved_px(M, H_anchor)
            if picture is not None and picture <= STILL_PX and lines > JUMP_PX:
                s.update(H_fit=s["H"], H=anchor["H"], jump={"lines_moved_px": round(lines, 1),
                                                             "picture_moved_px": round(picture, 1),
                                                             "fallback_frame": anchor["frame"]})
                out.append(s)
                continue
        anchor = s
        out.append(s)
    return out
