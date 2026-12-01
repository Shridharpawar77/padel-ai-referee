"""Tests for choosing players and slots across a shot (padel.players.assign)."""

import cv2
import numpy as np

from padel.players.assign import homography_at, select_players, select_without_court

# A simple top-down view: 1 m of court = 50 px, near wall (y = 0 m) at image y = 1000.
IMAGE_CORNERS = np.float32([[100, 1000], [600, 1000], [600, 0], [100, 0]])
COURT_CORNERS = np.float32([[0, 0], [10, 0], [10, 20], [0, 20]])
H = cv2.getPerspectiveTransform(IMAGE_CORNERS, COURT_CORNERS)


def person_at(track_id, x_m, y_m, score=0.9):
    """A 20x60 px box whose bottom centre is at court (x_m, y_m)."""
    px, py = 100 + 50 * x_m, 1000 - 50 * y_m
    return {"track_id": track_id, "box": [px - 10, py - 60, px + 10, py], "score": score}


def four_players(frame, umpire=True):
    people = [person_at(1, 3, 4), person_at(2, 7, 4), person_at(3, 3, 16), person_at(4, 7, 16)]
    if umpire:
        people.append(person_at(9, -2, 10, score=0.95))   # beside the court: dropped
    return {"frame": frame, "people": people}


def test_homography_only_within_the_gap():
    frames = np.array([0, 10, 20])
    assert homography_at(24, frames, [H, H, "h20"]) == "h20"
    assert homography_at(60, frames, [H, H, H]) is None
    assert homography_at(5, np.array([]), []) is None


def test_select_players_keeps_four_with_fixed_slots():
    rows = [four_players(f) for f in range(5)]
    kept, slots, conflicts = select_players(rows, np.array([0]), [H])
    assert conflicts == 0
    assert sorted(p["track_id"] for p in kept[3]) == [1, 2, 3, 4]
    assert slots[3] == {1: "near_left", 2: "near_right", 3: "far_left", 4: "far_right"}


def test_frame_without_homography_keeps_tracks_with_a_slot():
    rows = [four_players(f) for f in range(0, 100, 10)]
    kept, slots, _ = select_players(rows, np.array([0]), [H])   # frames past 30 have no H
    assert sorted(p["track_id"] for p in kept[90]) == [1, 2, 3, 4]
    assert slots[90][4] == "far_right"


def test_without_court_keeps_largest_boxes_and_no_slots():
    kept, slots = select_without_court([four_players(0)])
    assert len(kept[0]) == 4
    assert set(slots[0].values()) == {None}
