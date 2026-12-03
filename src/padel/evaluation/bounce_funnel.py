"""Where each labelled bounce was lost: a funnel from the ball detector to the in/out call.

For every labelled bounce (floor, glass, mesh, net) in finished labelled
rallies, each stage is a yes or no:
1. wasb_peak: one of WASB's raw peaks (any of its top 3) lies within
   FUNNEL_PX of the labelled ball pixel, within FUNNEL_FRAMES frames;
2. tracknet_peak: the same for TrackNetV3's raw peaks (a side comparison:
   the pipeline runs on WASB);
3. in_track: the final ball track (the flight stage's, else C2's) has a
   point there, detected or filled in;
4. candidate: a contact candidate lies within the scorer's 3 frames;
5. type_right: the nearest such candidate has the labelled type;
6. in_out_right: for floor bounces labelled in or out, the rally log's
   in/out call on that contact leans the labelled way (abstained calls
   count by their leaning).
The pipeline chain is 1, 3, 4, 5, 6; a bounce is "lost at" the first stage
of the chain that says no. A stage that does not apply is None: bounces
whose label has no pixel (the contact was certain but hidden) skip the
pixel stages, and only floor bounces labelled in or out reach stage 6.

A bounce's half (near or far) comes from its labelled pixel through the
shot's nearest homography, not from the label's `side`: the review page let
the reviewer correct a guess's type but not its side, so `side` is the
pipeline's own guess. The label's side is kept beside it, to count how often
the two disagree. A wall contact's pixel is above the floor, and a point in
the air maps further from the camera than it is, so a near wall contact high
up can be placed on the far half; floor bounces have no such bias.

Units: frames, pixels at 1080p.
"""

from __future__ import annotations

import math

import numpy as np

from padel.ball.scoring import WITHIN_PX_1080P
from padel.evaluation.events import CONTACT_TOLERANCE_FRAMES
from padel.evaluation.rally_scores import BOUNCE_SURFACES
from padel.events.in_out import NET_Y_M, apply_homography
from padel.io.derived import nearest_sample

# The ball can be a frame off the labelled contact (the label is the nearest
# frame), and moves 10 to 30 px in a frame near a bounce, so the looser of
# the ball scorer's two tolerances is used, over +-1 frame.
FUNNEL_FRAMES = 1
FUNNEL_PX = WITHIN_PX_1080P[1]
CHAIN = ("wasb_peak", "in_track", "candidate", "type_right", "in_out_right")
STAGES = ("wasb_peak", "tracknet_peak", "in_track", "candidate", "type_right", "in_out_right")


def near_peak(peaks: dict[int, list], frame: int, pixel: tuple[float, float]) -> bool:
    """Is any raw peak ({frame: [(x, y, score)]}) within FUNNEL_PX of pixel, within FUNNEL_FRAMES frames?"""
    return any(math.dist(pixel, peak[:2]) <= FUNNEL_PX
               for f in range(frame - FUNNEL_FRAMES, frame + FUNNEL_FRAMES + 1) for peak in peaks.get(f, []))


def near_track(track: dict | None, frame: int, pixel: tuple[float, float]) -> bool:
    """Does the track (padel.io.ball_tracks.read_track) have a point within FUNNEL_PX, within FUNNEL_FRAMES?"""
    if track is None:
        return False
    close = np.abs(track["frame"] - frame) <= FUNNEL_FRAMES
    points = track["xy"][close]
    points = points[~np.isnan(points[:, 0])]
    return bool(len(points)) and bool((np.hypot(*(points - np.array(pixel)).T) <= FUNNEL_PX).any())


def nearest_candidate(contacts: list[dict], frame: int) -> dict | None:
    """The contact candidate nearest the frame within the scorer's tolerance, or None."""
    close = [c for c in contacts if abs(c["frame"] - frame) <= CONTACT_TOLERANCE_FRAMES]
    return min(close, key=lambda c: abs(c["frame"] - frame), default=None)


def in_out_leaning(events: list, frame: int) -> str | None:
    """The leaning ("in" or "out") of the in/out call on the floor event nearest the frame, or None."""
    floors = [e for e in events if e.surface == "floor" and e.call("in_out")
              and abs(e.frame - frame) <= CONTACT_TOLERANCE_FRAMES]
    nearest = min(floors, key=lambda e: abs(e.frame - frame), default=None)
    return None if nearest is None else ("in" if nearest.call("in_out").p >= 0.5 else "out")


def labelled_half(label: dict, court: tuple) -> str:
    """near or far from the labelled pixel through the nearest court sample ((frames, homographies)); "net" for a
    net contact; "unplaced" when the label has no pixel or the shot has no court fit near the frame."""
    if label["type"] == "net":
        return "net"
    H = nearest_sample(label["frame"], *court) if court else None
    if label.get("x") is None or H is None:
        return "unplaced"
    return "near" if apply_homography(H, (label["x"], label["y"]))[1] < NET_Y_M else "far"


def bounce_stages(label: dict, shot: dict) -> dict:
    """One labelled bounce through the funnel. shot: wasb and tracknet peaks, track, contacts, events, and the
    court samples (frames, homographies) for the bounce's half.

    A stage that does not apply is None: the pixel stages for a label with no
    pixel, in/out for anything but a floor bounce labelled in or out.
    """
    frame, pixel = label["frame"], (label["x"], label["y"]) if label.get("x") is not None else None
    candidate = nearest_candidate(shot["contacts"], frame)
    stages = {"wasb_peak": None if pixel is None else near_peak(shot["wasb"], frame, pixel),
              "tracknet_peak": None if pixel is None else near_peak(shot["tracknet"], frame, pixel),
              "in_track": None if pixel is None else near_track(shot["track"], frame, pixel),
              "candidate": candidate is not None,
              "type_right": candidate is not None and candidate["type"] == label["type"],
              "in_out_right": None}
    if label["type"] == "floor" and label.get("in_out") in ("in", "out"):
        stages["in_out_right"] = in_out_leaning(shot["events"], frame) == label["in_out"]
    lost = next((stage for stage in CHAIN if stages[stage] is False), None)
    return {"frame": frame, "type": label["type"], "half": labelled_half(label, shot.get("court")),
            "side_in_label": label.get("side"), "has_pixel": pixel is not None, **stages, "lost_at": lost}


def funnel_rows(labelled: list[dict], shot_data) -> list[dict]:
    """Every labelled bounce of finished rallies through the funnel. shot_data(shot_id) gives bounce_stages' shot."""
    rows = []
    for rally in labelled:
        if rally["end_frame"] is None:
            continue
        shot = shot_data(rally["shot_id"])
        rows += [dict(bounce_stages(c, shot), shot_id=rally["shot_id"]) for c in rally["contacts"]
                 if c["type"] in BOUNCE_SURFACES]
    return rows


def half_disagreements(rows: list[dict]) -> dict:
    """How often the half from the labelled pixel and the label's side (the pipeline's guess) disagree,
    over the near and far bounces that have both."""
    both = [r for r in rows if r["half"] in ("near", "far") and r["side_in_label"] in ("near", "far")]
    return {"compared": len(both), "disagree": sum(r["half"] != r["side_in_label"] for r in both)}


def funnel_table(rows: list[dict]) -> dict:
    """Per half (near, far, net, and unplaced if any) and overall: bounces, those with a pixel, yes-counts per
    stage, losses per stage."""
    table = {}
    halves = ("near", "far", "net") + (("unplaced",) if any(r["half"] == "unplaced" for r in rows) else ())
    for half in (*halves, "all"):
        group = [r for r in rows if half == "all" or r["half"] == half]
        table[half] = {"bounces": len(group), "with_pixel": sum(r["has_pixel"] for r in group),
                       "yes": {s: sum(r[s] is True for r in group) for s in STAGES},
                       "asked": {s: sum(r[s] is not None for r in group) for s in STAGES},
                       "lost_at": {s: sum(r["lost_at"] == s for r in group) for s in CHAIN},
                       "kept_to_the_end": sum(r["lost_at"] is None for r in group)}
    return table
