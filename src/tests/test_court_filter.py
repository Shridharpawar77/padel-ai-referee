"""Tests for keeping the 4 players and assigning slots (padel.players.court_filter)."""

import numpy as np

from padel.players.court_filter import (foot_point, frame_slots, in_play_area, keep_players, largest_boxes,
                                        shot_slots)


def person(track_id, x, y, score=0.9, box=(0, 0, 10, 10)):
    return {"track_id": track_id, "foot_m": (x, y), "score": score, "box": list(box)}


def test_play_area_margins():
    assert in_play_area((-0.4, 5))        # within 0.5 m of the left wall
    assert not in_play_area((-0.6, 5))    # umpire's chair side
    assert in_play_area((5, 20.9))        # within 1 m behind the far wall
    assert not in_play_area((5, -1.1))


def test_keeps_two_per_side_by_score():
    people = [person(1, 3, 4, 0.9), person(2, 7, 4, 0.8), person(3, 5, 2, 0.4),   # 3 near
              person(4, 3, 15, 0.9), person(5, -2, 15, 0.99)]                      # 5 is off court
    kept = keep_players(people)
    assert sorted(p["track_id"] for p in kept) == [1, 2, 4]


def test_slots_by_side_and_partner():
    kept = [person(1, 7, 4), person(2, 3, 4), person(3, 6, 16)]
    assert frame_slots(kept) == {2: "near_left", 1: "near_right", 3: "far_right"}


def test_slot_stays_with_track_by_majority():
    frames = [{1: "near_left"}, {1: "near_left"}, {1: "near_right"}]
    assert shot_slots(frames) == {1: "near_left"}


def test_foot_point_uses_ankles_only_when_both_are_confident():
    box = [100, 100, 200, 400]
    keypoints = np.zeros((17, 3))
    keypoints[15] = [140, 390, 0.9]
    keypoints[16] = [160, 394, 0.9]
    assert foot_point(box, keypoints) == (150.0, 392.0)
    keypoints[16, 2] = 0.2
    assert foot_point(box, keypoints) == (150.0, 400)
    assert foot_point(box, None) == (150.0, 400)


def test_largest_boxes_fallback():
    people = [person(i, 0, 0, box=(0, 0, i, i)) for i in range(1, 7)]
    assert [p["track_id"] for p in largest_boxes(people)] == [6, 5, 4, 3]
