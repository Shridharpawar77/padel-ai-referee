"""Keep the 4 players among the detected people and give each a slot, using the court homography.

Court frame (CLAUDE.md): x across the width 0 to 10 m, y along the length
0 to 20 m, net at y = 10, origin at the near-left corner as seen from the
main camera. Slots are near_left, near_right, far_left, far_right; left and
right are by court x (smaller x is left), on both sides of the net.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from padel.court.model import apply_homography

# Plan: keep people within the court plus 0.5 m at the sides and 1 m at the
# ends. The umpire and ball kids stand outside the side walls; players can
# stand right up against the back glass, so the ends get more room.
SIDE_MARGIN_M = 0.5
END_MARGIN_M = 1.0
COURT_WIDTH_M, COURT_LENGTH_M = 10.0, 20.0
NET_Y_M = 10.0
CENTRE_X_M = 5.0
MAX_PER_SIDE = 2              # doubles: two players on each side of the net
# COCO keypoint order (RTMPose body7 uses it): 15 left ankle, 16 right ankle.
LEFT_ANKLE, RIGHT_ANKLE = 15, 16
ANKLE_MIN_SCORE = 0.3         # plan: below this the ankle is not trusted and the box bottom is used


def box_bottom_centre(box: list[float]) -> tuple[float, float]:
    """Bottom-centre (px) of an [x1, y1, x2, y2] box: where the feet are if pose fails."""
    return (box[0] + box[2]) / 2.0, box[3]


def foot_point(box: list[float], keypoints: np.ndarray | None) -> tuple[float, float]:
    """Ankle midpoint (px) if both ankles score at least ANKLE_MIN_SCORE, else the box's bottom centre.

    keypoints is (17, 3): x, y, score per COCO keypoint, or None if pose was not run.
    """
    if keypoints is not None and min(keypoints[LEFT_ANKLE, 2], keypoints[RIGHT_ANKLE, 2]) >= ANKLE_MIN_SCORE:
        middle = (keypoints[LEFT_ANKLE, :2] + keypoints[RIGHT_ANKLE, :2]) / 2.0
        return float(middle[0]), float(middle[1])
    return box_bottom_centre(box)


def to_court(H: np.ndarray, point_px: tuple[float, float]) -> tuple[float, float]:
    """Image point (px) to court metres. Assumes the point is on the floor (feet on the ground)."""
    x, y = apply_homography(H, np.array([point_px]))[0]
    return float(x), float(y)


def in_play_area(foot_m: tuple[float, float]) -> bool:
    """Inside the court grown by SIDE_MARGIN_M at the sides and END_MARGIN_M at the ends."""
    x, y = foot_m
    return (-SIDE_MARGIN_M <= x <= COURT_WIDTH_M + SIDE_MARGIN_M
            and -END_MARGIN_M <= y <= COURT_LENGTH_M + END_MARGIN_M)


def keep_players(people: list[dict]) -> list[dict]:
    """People in the play area, at most MAX_PER_SIDE per side of the net, highest score first.

    Each person needs "foot_m" and "score".
    """
    inside = [p for p in people if in_play_area(p["foot_m"])]
    kept = []
    for near in (True, False):
        side = [p for p in inside if (p["foot_m"][1] < NET_Y_M) == near]
        kept += sorted(side, key=lambda p: -p["score"])[:MAX_PER_SIDE]
    return kept


def frame_slots(kept: list[dict]) -> dict[int, str]:
    """Slot per track_id in one frame: near or far by the net, left or right by x against the partner.

    A player alone on their side is left if x is below the centre line.
    """
    slots = {}
    for side, near in (("near", True), ("far", False)):
        players = sorted([p for p in kept if (p["foot_m"][1] < NET_Y_M) == near], key=lambda p: p["foot_m"][0])
        if len(players) == 2:
            slots[players[0]["track_id"]] = f"{side}_left"
            slots[players[1]["track_id"]] = f"{side}_right"
        elif len(players) == 1:
            lr = "left" if players[0]["foot_m"][0] < CENTRE_X_M else "right"
            slots[players[0]["track_id"]] = f"{side}_{lr}"
    return slots


def shot_slots(per_frame: list[dict[int, str]]) -> dict[int, str]:
    """One slot per track for the whole shot: the slot it held in most frames (plan: the slot stays with the track)."""
    votes: dict[int, Counter] = {}
    for slots in per_frame:
        for track_id, slot in slots.items():
            votes.setdefault(track_id, Counter())[slot] += 1
    return {track_id: counter.most_common(1)[0][0] for track_id, counter in votes.items()}


def largest_boxes(people: list[dict], count: int = 2 * MAX_PER_SIDE) -> list[dict]:
    """The `count` people with the largest boxes: the fallback when the shot has no homography."""
    def area(p):
        x1, y1, x2, y2 = p["box"]
        return (x2 - x1) * (y2 - y1)
    return sorted(people, key=area, reverse=True)[:count]
