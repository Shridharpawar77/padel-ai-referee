"""Who is in each slot: the team from shirt colour, the partner from their side of the court.

Teams: in each shot, the two near players are partners and so are the two
far ones. Each pair's torso colour (median CIELAB colour inside the
shoulder-hip box, over sampled frames) is clustered into two teams across
all shots (k-means, fixed seed). Within a shot, the near pair takes the
team that makes the two pairs fit the two centres best; the margin between
the two ways round gives the confidence (uncalibrated: no identity labels).

Partners: each player is named by their own side, facing the net: the
"left" player of a team covers the left of their half. For the near team,
that is court-x left (near_left slot); the far team faces the other way, so
it is mirrored (far_right slot is their left).

ASSUMPTION (LIMITATIONS.md): partners keep their sides for the whole match
(drive and backhand specialists, as pros mostly are), and the two teams'
shirts differ in colour. Teams changing shirts, or partners switching sides
for a point, would be misnamed.
"""

from __future__ import annotations

import math

import cv2
import numpy as np
from sklearn.cluster import KMeans

COCO_SHOULDERS, COCO_HIPS = (5, 6), (11, 12)
MIN_KEYPOINT_SCORE = 0.3          # same bar as the ankles (session A) and the wrists (contacts)
MIN_TORSO_POINTS = 3              # of the 4 shoulder and hip points
TORSO_SHRINK = 0.2                # keep the inner 60% of the shoulder-hip box: away from arms and background
MIN_TORSO_PX = 4                  # a torso box narrower or shorter than this has too few pixels to trust
SAMPLE_EVERY_FRAMES = 15          # 2 samples a second is plenty for a shirt colour
SEED = 0
TEAM_NAMES = ("team_A", "team_B")  # team_A is the darker shirt (lower CIELAB lightness), so names are stable


def torso_box(player: dict) -> tuple[int, int, int, int] | None:
    """The inner part of the box around the confident shoulder and hip keypoints (px), or None."""
    kpts = player.get("kpts")
    if not kpts:
        return None
    points = np.array([kpts[i][:2] for i in (*COCO_SHOULDERS, *COCO_HIPS) if kpts[i][2] >= MIN_KEYPOINT_SCORE])
    if len(points) < MIN_TORSO_POINTS:
        return None
    (x1, y1), (x2, y2) = points.min(axis=0), points.max(axis=0)
    dx, dy = TORSO_SHRINK * (x2 - x1), TORSO_SHRINK * (y2 - y1)
    box = (int(x1 + dx), int(y1 + dy), int(x2 - dx), int(y2 - dy))
    return box if box[2] - box[0] >= MIN_TORSO_PX and box[3] - box[1] >= MIN_TORSO_PX else None


def torso_colour(frame_bgr: np.ndarray, box: tuple[int, int, int, int]) -> np.ndarray:
    """Median CIELAB colour (L, a, b; OpenCV's 8-bit scale) of the pixels in a box."""
    x1, y1, x2, y2 = box
    patch = cv2.cvtColor(frame_bgr[y1:y2, x1:x2], cv2.COLOR_BGR2LAB).reshape(-1, 3)
    return np.median(patch, axis=0)


def pair_colours(samples: dict[str, list[np.ndarray]]) -> dict[str, np.ndarray]:
    """{"near": colour, "far": colour}: the median over both slots' samples of each end that has any."""
    pairs = {}
    for end in ("near", "far"):
        colours = samples.get(f"{end}_left", []) + samples.get(f"{end}_right", [])
        if colours:
            pairs[end] = np.median(np.array(colours), axis=0)
    return pairs


def fit_team_centres(shot_pairs: dict[int, dict[str, np.ndarray]]) -> np.ndarray:
    """Two colour centres from every pair colour, ordered darker first (team_A)."""
    colours = np.array([c for pairs in shot_pairs.values() for c in pairs.values()])
    centres = KMeans(n_clusters=2, n_init=10, random_state=SEED).fit(colours).cluster_centers_
    return centres[np.argsort(centres[:, 0])]


def assign_teams(pairs: dict[str, np.ndarray], centres: np.ndarray, spread: float) -> tuple[dict[str, str], float]:
    """({"near": team, "far": team}, confidence) for one shot.

    cost(near = A) = d(near, A) + d(far, B); the other way round swaps A and
    B. confidence = sigmoid(cost difference / spread), where spread is the
    typical distance of a pair colour to its own centre: a difference as big
    as the usual scatter gives about 0.73.
    """
    def cost(near_team: int) -> float:
        total = 0.0
        if "near" in pairs:
            total += float(np.linalg.norm(pairs["near"] - centres[near_team]))
        if "far" in pairs:
            total += float(np.linalg.norm(pairs["far"] - centres[1 - near_team]))
        return total
    straight, swapped = cost(0), cost(1)
    near_team = 0 if straight <= swapped else 1
    confidence = 1.0 / (1.0 + math.exp(-abs(straight - swapped) / spread))
    return {"near": TEAM_NAMES[near_team], "far": TEAM_NAMES[1 - near_team]}, confidence


def colour_spread(shot_pairs: dict[int, dict[str, np.ndarray]], centres: np.ndarray) -> float:
    """Median distance from each pair colour to its nearest centre (CIELAB units)."""
    distances = [min(np.linalg.norm(c - centres[0]), np.linalg.norm(c - centres[1]))
                 for pairs in shot_pairs.values() for c in pairs.values()]
    return max(float(np.median(distances)), 1.0)


def identity_of(slot: str, team: str) -> str:
    """team_A_left etc.: the side as the player sees it, facing the net (far team mirrored)."""
    end, half = slot.split("_")
    own_side = half if end == "near" else ("right" if half == "left" else "left")
    return f"{team}_{own_side}"
