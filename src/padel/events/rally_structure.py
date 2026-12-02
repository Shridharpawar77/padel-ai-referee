"""Where the rally's structure says a far-side floor bounce must be.

Padel: after a team's shot the ball crosses the net and, unless the
receiver volleys it, touches the receiving side's floor once before the
receiver hits it (it may touch that side's glass after the bounce). So
before every far-team hit there is one floor bounce on the far half, after
the near team's shot.

The near team's shots are often not seen (session C2: the ball is lost
near the camera, and only 42 near hits against 145 far ones were found on
dev shots), so each window is anchored on the far hit, the receiver's:
- far hits closer than HIT_CLUSTER_FRAMES are one hit (C2's box test fires
  on several frames of one swing); the last of a cluster is kept, because
  the ball leaves for the near side after it;
- a window runs from the previous far hit (the ball then went to the near
  side, was hit back, and came to the far side again), or from the last
  frame the ball was certainly on the near half if that is later, to the
  far hit. "Certainly": a near player's hit, or a detection whose floor
  point through the homography lies short of the net by NEAR_SURE_MARGIN_M
  (a ball in the air maps further from the camera than it is, never nearer);
- the last window of a shot may end with the track instead (the point
  ended on the far side, or the shot was cut), if a far contact after the
  last near event shows the ball went there.

Units: frames (0-based source frames), metres (court), pixels (1920x1080).
"""

from __future__ import annotations

import numpy as np

from padel.court.model import apply_homography
from padel.events.in_out import FAR_SERVICE_Y_M, NET_Y_M

HIT_TYPES = ("racket", "player")
# A floor point this far short of the net is on the near half even with the
# homography's error (a few centimetres at mid-court) and the ball's size.
NEAR_SURE_MARGIN_M = 0.5
# Far hits this close are one swing: a return needs the ball to fly to the
# near side and back (two 10 m flights at 15 to 25 m/s, about 0.8 s at
# least), while C2's far box test fires on frames 4 to 12 apart in one swing
# (dev shot 32, frames 9785-9803; shot 80, frames 24804-24816).
HIT_CLUSTER_FRAMES = 15
# A window shorter than this (0.4 s) cannot hold a flight over the net, a
# bounce and the run-up to a hit.
MIN_WINDOW_FRAMES = 12
# A receiver standing nearer the net than their service line volleys: padel
# players come to the net to take the ball before it bounces. The margin
# keeps a player standing on the line (who may let it bounce) out.
VOLLEY_LINE_MARGIN_M = 0.5
# A hit this high is an overhead (smash, bandeja or high volley). A ball that
# has bounced is struck lower: it rises off the floor to about 1 to 1.5 m,
# and the C3 hit heights on dev clustered at 0.25 to 1.7 m.
VOLLEY_HIT_HEIGHT_M = 1.8


def is_hit(c: dict, side: str) -> bool:
    """A racket or body contact by a player on the given half."""
    return c["type"] in HIT_TYPES and c.get("side") == side


def floor_y_of_track(track: dict, homography_at) -> np.ndarray:
    """Court y (m) of each detected ball pixel through the floor homography; NaN where there is none.

    homography_at(frame) gives the image-to-court homography near a frame, or None.
    Filled-in points (straight line or flight) are left out: only detections count.
    """
    ys = np.full(len(track["frame"]), np.nan)
    for i, (frame, xy) in enumerate(zip(track["frame"], track["xy"])):
        H = homography_at(int(frame))
        if H is not None and not np.isnan(xy[0]) and not track["interpolated"][i]:
            ys[i] = apply_homography(H, xy[None])[0, 1]
    return ys


def near_event_frames(contacts: list[dict], track: dict, floor_y: np.ndarray) -> list[int]:
    """Frames where the ball is certainly on the near half: near floor points and near players' hits."""
    with np.errstate(invalid="ignore"):
        sure = floor_y < NET_Y_M - NEAR_SURE_MARGIN_M
    frames = {int(f) for f in track["frame"][sure]} | {c["frame"] for c in contacts if is_hit(c, "near")}
    return sorted(frames)


def receiver_hits(contacts: list[dict]) -> list[dict]:
    """The far hits, one per swing: the last of every run closer than HIT_CLUSTER_FRAMES."""
    hits = [c for c in contacts if is_hit(c, "far")]
    return [c for c, after in zip(hits, hits[1:] + [None])
            if after is None or after["frame"] - c["frame"] > HIT_CLUSTER_FRAMES]


def volley_reason(hit: dict, players: list[dict]) -> str | None:
    """Why the far receiver probably volleyed (took the ball before the bounce), or None.

    A receiver whose feet are nearer the net than the far service line, or a
    hit fitted (session C3) higher than VOLLEY_HIT_HEIGHT_M.
    """
    if hit.get("hit_height_m") is not None and hit["hit_height_m"] >= VOLLEY_HIT_HEIGHT_M:
        return f"hit {hit['hit_height_m']:.2f} m high"
    hitter = next((p for p in players if hit.get("player_slot") and p.get("slot") == hit["player_slot"]), None)
    if hitter is not None and hitter.get("foot_m") is not None and \
            hitter["foot_m"][1] < FAR_SERVICE_Y_M - VOLLEY_LINE_MARGIN_M:
        return f"receiver at y {hitter['foot_m'][1]:.1f} m, in front of the service line"
    return None


def window(start: int, end: int, receiver: dict | None, contacts: list[dict], players_by_frame: dict) -> dict:
    """One search window: its frames, the receiver's hit, far floor contacts already in it, and any volley."""
    floors = [c["frame"] for c in contacts
              if start < c["frame"] < end and c["type"] == "floor" and c.get("side") == "far"]
    volley = volley_reason(receiver, players_by_frame.get(receiver["frame"], [])) if receiver else None
    return {"start": start, "end": end, "receiver_hit": receiver["frame"] if receiver else None,
            "receiver_slot": receiver.get("player_slot") if receiver else None, "open": receiver is None,
            "far_floor": floors, "volley": volley, "needs_bounce": not floors and volley is None}


def far_windows(contacts: list[dict], track: dict, floor_y: np.ndarray, players_by_frame: dict) -> list[dict]:
    """Every window where the far half's floor bounce should be (see the module docstring), in frame order.

    Each: start and end frames (exclusive both), receiver_hit (frame, or None
    for the open window at the end), far_floor (far floor contacts already
    there), volley (the reason, or None) and needs_bounce.
    """
    near = near_event_frames(contacts, track, floor_y)
    first_frame, last_frame = int(track["frame"][0]), int(track["frame"][-1])
    windows, previous = [], first_frame - 1
    for hit in receiver_hits(contacts):
        start = max([previous] + [f for f in near if f < hit["frame"]])
        if hit["frame"] - start >= MIN_WINDOW_FRAMES:
            windows.append(window(start, hit["frame"], hit, contacts, players_by_frame))
        previous = hit["frame"]
    start = max([previous] + near)
    went_far = any(c.get("side") == "far" for c in contacts if c["frame"] > start)
    if start > previous and went_far and last_frame + 1 - start >= MIN_WINDOW_FRAMES:
        windows.append(window(start, last_frame + 1, None, contacts, players_by_frame))
    return windows
