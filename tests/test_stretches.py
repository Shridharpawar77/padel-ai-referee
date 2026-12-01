"""Tests for the bake-off stretch selection rule."""

from fractions import Fraction

from padel.ball.stretches import pick_stretches

FPS = Fraction(30000, 1001)
BLOCK = 3597  # frames per 2-minute block at 30000/1001 (block 1 starts at frame 3597)


def shot(shot_id, start, seconds):
    return {"shot_id": shot_id, "start_frame": start, "end_frame": start + round(seconds * FPS)}


def test_short_shots_and_eval_shots_are_skipped():
    shots = [shot(0, 0, 5.0),            # too short
             shot(1, BLOCK + 100, 10.0),  # eval block 1
             shot(2, 1000, 8.0)]          # ok, dev block 0
    picked = pick_stretches(shots, {0: 0.9, 1: 0.9, 2: 0.5}, FPS)
    assert [p["shot_id"] for p in picked] == [2]


def test_stretch_starts_one_second_in_and_labels_every_third_frame():
    picked = pick_stretches([shot(0, 1000, 8.0)], {0: 0.9}, FPS)[0]
    assert picked["start_frame"] == 1030
    assert picked["end_frame"] == 1150
    assert picked["label_frames"][:3] == [1030, 1033, 1036]
    assert len(picked["label_frames"]) == 40


def test_stretch_crossing_into_eval_is_skipped():
    # Starts 30 frames in, so frames 3530..3649 cross the edge at 3597.
    assert pick_stretches([shot(0, 3500, 8.0)], {0: 0.9}, FPS) == []


def test_spreads_over_blocks_before_taking_second_best_in_a_block():
    shots = [shot(0, 100, 8.0), shot(1, 1000, 8.0), shot(2, 2000, 8.0),   # block 0
             shot(3, 2 * BLOCK + 100, 8.0),                              # block 2
             shot(4, 4 * BLOCK + 100, 8.0)]                              # block 4
    p_live = {0: 0.99, 1: 0.98, 2: 0.97, 3: 0.5, 4: 0.4}
    picked = pick_stretches(shots, p_live, FPS)
    assert [p["shot_id"] for p in picked] == [0, 3, 4, 1, 2]
    assert [p["backup"] for p in picked] == [False, False, False, True, True]
