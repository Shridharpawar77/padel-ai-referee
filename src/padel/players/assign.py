"""Choose the 4 players and their slots across one shot, from tracked people and court samples.

Pure logic (no video, no files), used by src/scripts/run_players_assign.py.
Rows are the raw tracker output: [{frame, people: [{track_id, box, score}]}].
Court samples are the frames and homographies (image px -> court m) of the
shot's good court fits.
"""

from __future__ import annotations

import numpy as np

from padel.players import court_filter as cf

MAX_H_GAP_FRAMES = 30     # use a court sample up to 1 s away; the main camera moves little in that time


def homography_at(frame: int, frames: np.ndarray, homographies: list[np.ndarray]) -> np.ndarray | None:
    """H of the nearest good court sample within MAX_H_GAP_FRAMES of the frame, or None."""
    if len(frames) == 0:
        return None
    nearest = int(np.argmin(np.abs(frames - frame)))
    return homographies[nearest] if abs(frames[nearest] - frame) <= MAX_H_GAP_FRAMES else None


def keep_with_court(people: list[dict], H: np.ndarray) -> list[dict]:
    """People with box-bottom foot points in court metres, filtered to the 4 players."""
    located = [dict(p, foot_m=cf.to_court(H, cf.box_bottom_centre(p["box"]))) for p in people]
    return cf.keep_players(located)


def select_players(rows: list[dict], frames: np.ndarray, homographies: list) -> tuple[dict, dict, int]:
    """Kept people and their slot per frame, and the number of frames with a slot conflict.

    Returns ({frame: [person, ...]}, {frame: {track_id: slot}}, conflicts).
    Each track gets the slot it held most often in the shot. A frame with no
    homography nearby keeps the people whose track got a slot elsewhere in
    the shot. If two tracks in one frame claim the same slot, that frame
    falls back to its own per-frame slots and counts as a conflict.
    """
    kept, per_frame_slots = {}, {}
    for row in rows:
        H = homography_at(row["frame"], frames, homographies)
        if H is not None:
            kept[row["frame"]] = keep_with_court(row["people"], H)
            per_frame_slots[row["frame"]] = cf.frame_slots(kept[row["frame"]])
    track_slots = cf.shot_slots(list(per_frame_slots.values()))
    slots, conflicts = {}, 0
    for row in rows:
        if row["frame"] not in kept:
            kept[row["frame"]] = [p for p in row["people"] if p["track_id"] in track_slots][:2 * cf.MAX_PER_SIDE]
        claimed = {p["track_id"]: track_slots.get(p["track_id"]) for p in kept[row["frame"]]}
        taken = [s for s in claimed.values() if s is not None]
        if len(taken) != len(set(taken)):
            conflicts += 1
            claimed = {t: per_frame_slots.get(row["frame"], {}).get(t) for t in claimed}
        slots[row["frame"]] = claimed
    return kept, slots, conflicts


def select_without_court(rows: list[dict]) -> tuple[dict, dict]:
    """The plan's fallback for a shot with no homography: the 4 largest boxes, slot null."""
    kept = {row["frame"]: cf.largest_boxes(row["people"]) for row in rows}
    return kept, {frame: {p["track_id"]: None for p in people} for frame, people in kept.items()}
