"""Contact candidates from a ball track: frames where the ball's image velocity turns sharply.

A contact (racket, floor, wall, net, player) changes the ball's velocity
abruptly, while gravity only bends the path gently. At each frame we compare
the mean image velocity over the 3 frames before with the 3 frames after,
and flag the frame if the direction turns by a large angle, if the vertical
image velocity flips from down to up (what a floor bounce looks like), or if
the speed changes by a large factor, or the ball gets an upward kick. Non-maximum suppression keeps the
strongest frame within +-3 frames.

Units: pixels (1920x1080 source), frames (0-based source frames), px/frame.
"""

from __future__ import annotations

import math

import numpy as np

WINDOW_FRAMES = 3           # plan: mean velocity over the 3 frames before and the 3 after
NMS_FRAMES = 3              # plan: one candidate within +-3 frames
# Below this speed the direction of motion is noise (peak jitter is about 1 px).
MIN_SPEED_PX = 1.5
# A direction change of 35 degrees over 0.1 s is far more than gravity bends a
# moving ball; a racket hit or a wall typically reverses it (120-180 degrees).
TURN_MIN_DEG = 35.0
# Down-to-up flip of the vertical image velocity (image y grows downwards):
# both sides must move at least this fast vertically, so jitter is not a flip.
FLIP_MIN_VY_PX = 1.0
# A floor bounce adds upward velocity. In the image that shows as vy
# dropping by at least this much (y grows downwards), whether or not the
# ball also flips from moving down to moving up: a ball moving away from the
# camera already moves up the image before it bounces (seen on dev shot 30).
KICK_MIN_PX = 2.0
# A speed change by this factor (either way) is a contact even without a turn:
# a ball struck along its own line, or stopped dead by the net.
SPEED_RATIO_MIN = 2.0
# The speed-change test only counts when the faster side moves at least this
# fast: a slow ball near the far glass (2 to 4 px/frame) doubles its image speed
# by noise alone, which gave runs of spurious candidates on dev shot 80.
JUMP_MIN_SPEED_PX = 6.0
# The most gravity alone changes the image velocity over the window: 9.8 m/s^2
# at 29.97 fps is 0.011 m/frame^2; times 71 px/m (far baseline) and 3 frames,
# about 2.3 px/frame. A smaller, downward change is gravity bending the path
# (the top of a slow lob turned by 40 degrees on a synthetic far lob), not a
# contact. Near the camera gravity reaches about 4.6 px/frame, so a slow
# near-side lob top can still slip through.
GRAVITY_DV_MAX_PX = 3.0
ARRIVAL_STEPS = 3            # single frame steps in the robust arrival speed (the same 3 frames as the window)
# The step into a frame is a jump when it is this many times the median step
# and at least this long: a ball's speed does not triple between frames
# without a contact, and below 20 px interlacing alone can double a step.
ARRIVAL_JUMP_RATIO = 3.0
ARRIVAL_JUMP_MIN_PX = 20.0


def window_velocities(xy: np.ndarray, i: int) -> tuple[np.ndarray, np.ndarray] | None:
    """Mean velocity (px/frame) over the WINDOW_FRAMES before and after index i, or None if a point is missing."""
    lo, hi = i - WINDOW_FRAMES, i + WINDOW_FRAMES
    if lo < 0 or hi >= len(xy) or np.isnan(xy[[lo, i, hi], 0]).any():
        return None
    return (xy[i] - xy[lo]) / WINDOW_FRAMES, (xy[hi] - xy[i]) / WINDOW_FRAMES


def turn_degrees(before: np.ndarray, after: np.ndarray) -> float:
    """Angle between two velocities in degrees (0 = same direction, 180 = reversed); 0 if either is too slow."""
    nb, na = float(np.linalg.norm(before)), float(np.linalg.norm(after))
    if nb < MIN_SPEED_PX or na < MIN_SPEED_PX:
        return 0.0
    cosine = float(before @ after) / (nb * na)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def motion_features(before: np.ndarray, after: np.ndarray) -> dict:
    """Turn angle, flips, speeds and their ratio for one frame's before/after velocities."""
    speed_before, speed_after = float(np.linalg.norm(before)), float(np.linalg.norm(after))
    ratio = max(speed_after, MIN_SPEED_PX) / max(speed_before, MIN_SPEED_PX)
    return {
        "turn_deg": round(turn_degrees(before, after), 1),
        "down_up_flip": bool(before[1] >= FLIP_MIN_VY_PX and after[1] <= -FLIP_MIN_VY_PX),
        "up_down_flip": bool(before[1] <= -FLIP_MIN_VY_PX and after[1] >= FLIP_MIN_VY_PX),
        "upward_kick": bool(after[1] - before[1] <= -KICK_MIN_PX),
        "downward_kick": bool(after[1] - before[1] >= KICK_MIN_PX),
        "x_flip": bool(before[0] * after[0] < 0 and min(abs(before[0]), abs(after[0])) >= FLIP_MIN_VY_PX),
        "speed_before_px": round(speed_before, 2), "speed_after_px": round(speed_after, 2),
        "speed_ratio": round(ratio, 3),
        "velocity_before_px": [round(float(v), 2) for v in before],
        "velocity_after_px": [round(float(v), 2) for v in after],
    }


def is_gravity_bend(m: dict) -> bool:
    """A small, downward change of velocity: what gravity alone does (not a contact)."""
    dv = np.subtract(m["velocity_after_px"], m["velocity_before_px"])
    return bool(dv[1] >= 0 and np.linalg.norm(dv) <= GRAVITY_DV_MAX_PX)


def strength(m: dict) -> float:
    """How contact-like a frame is, for non-maximum suppression: turn (0-1) + down-up flip (1).

    When the ball turns, the frame with the largest turn is the contact frame
    (its windows are the most symmetric about it). Only when it does not turn
    does the speed change rank frames: a window that straddles the contact
    mixes the two speeds and would otherwise outrank the contact frame.
    """
    turn_part = m["turn_deg"] / 180.0 + float(m["down_up_flip"])
    speed_part = abs(math.log2(m["speed_ratio"])) / 2 if m["turn_deg"] < TURN_MIN_DEG else 0.0
    return turn_part + speed_part


def is_candidate(m: dict) -> bool:
    """A sharp turn, a down-to-up flip, an upward kick or a big speed change, and not just gravity."""
    ratio_jump = m["speed_ratio"] >= SPEED_RATIO_MIN or m["speed_ratio"] <= 1 / SPEED_RATIO_MIN
    jump = ratio_jump and max(m["speed_before_px"], m["speed_after_px"]) >= JUMP_MIN_SPEED_PX
    return (m["turn_deg"] >= TURN_MIN_DEG or m["down_up_flip"] or m["upward_kick"] or jump) and not is_gravity_bend(m)


def suppress(candidates: list[dict]) -> list[dict]:
    """Keep a candidate only if no stronger one lies within +-NMS_FRAMES (ties go to the earlier frame)."""
    kept = []
    for c in sorted(candidates, key=lambda c: (-c["strength"], c["frame"])):
        if all(abs(c["frame"] - k["frame"]) > NMS_FRAMES for k in kept):
            kept.append(c)
    return sorted(kept, key=lambda c: c["frame"])


def arrival_step_px(xy: np.ndarray, i: int, steps: int = ARRIVAL_STEPS) -> float | None:
    """Median image step (px/frame) of the ball over the `steps` frames before index i; None if unknown.

    A median of single steps, not the windowed mean: one false track point
    (the ball's track on the server's raised racket before a serve, dev
    shot 80, frame 24418) moves a 3-frame window's speed but not this.
    Unknown with fewer than 2 known steps, or when the step into frame i
    itself is a jump (ARRIVAL_JUMP_RATIO times the median and at least
    ARRIVAL_JUMP_MIN_PX): then the point at i may be the false one (dev
    shots 12 and 58, frames 2491 and 17178: 106 and 64 px into the frame
    after steps of 3 to 14 px).
    """
    lo = max(i - steps, 0)
    moves = np.linalg.norm(np.diff(xy[lo:i + 1], axis=0), axis=1)
    if len(moves) < 2 or np.isnan(moves).sum() > len(moves) - 2:
        return None
    median = float(np.nanmedian(moves))
    last = moves[-1]
    if not np.isnan(last) and last >= ARRIVAL_JUMP_MIN_PX and last > ARRIVAL_JUMP_RATIO * median:
        return None
    return round(median, 2)


def next_detection_gap(track: dict, i: int) -> int | None:
    """Frames from index i to the next detected (not interpolated) ball point; None if there is none."""
    detected = ~np.isnan(track["xy"][:, 0]) & ~track["interpolated"]
    later = np.nonzero(detected[i + 1:])[0]
    return int(later[0]) + 1 if len(later) else None


def find_candidates(track: dict) -> list[dict]:
    """Contact candidates of one shot's track (padel.io.ball_tracks.read_track), after NMS.

    Each: frame, ball pixel, whether that pixel was interpolated, motion
    features, strength, and the gap to the next detection.
    """
    xy, found = track["xy"], []
    for i in range(len(xy)):
        velocities = window_velocities(xy, i)
        if velocities is None:
            continue
        m = motion_features(*velocities)
        if is_candidate(m):
            found.append({"frame": int(track["frame"][i]), "index": i,
                          "ball_px": [round(float(xy[i, 0]), 1), round(float(xy[i, 1]), 1)],
                          "interpolated": bool(track["interpolated"][i]), **m, "strength": round(strength(m), 3)})
    kept = suppress(found)
    for c in kept:
        c["arrival_step_px"] = arrival_step_px(xy, c["index"])
        c["frames_to_next_detection"] = next_detection_gap(track, c.pop("index"))
    return kept
