"""Tests for turning TransNetV2 transition probabilities into shots."""

import numpy as np

from padel.shots.boundaries import shots_from_probabilities


def test_no_transition_is_one_shot():
    assert shots_from_probabilities(np.zeros(10)) == [(0, 10)]


def test_hard_cut_splits_into_two_shots_with_no_gap():
    # Frame 4 is the last frame of the first shot (the official rule keeps the
    # first frame above threshold in the outgoing shot).
    probabilities = np.zeros(10)
    probabilities[4] = 0.9
    assert shots_from_probabilities(probabilities) == [(0, 5), (5, 10)]


def test_multi_frame_transition_leaves_a_gap():
    # Frames 4, 5 and 6 are a dissolve: 4 closes shot 0, 5 and 6 are in no shot.
    probabilities = np.zeros(12)
    probabilities[4:7] = 0.8
    assert shots_from_probabilities(probabilities) == [(0, 5), (7, 12)]


def test_threshold_is_strictly_greater():
    probabilities = np.zeros(10)
    probabilities[4] = 0.5
    assert shots_from_probabilities(probabilities, threshold=0.5) == [(0, 10)]


def test_single_frame_jump_is_a_spike_on_the_frame_before():
    from padel.shots.boundaries import difference_spikes
    differences = np.full(60, 0.3, dtype=np.float32)
    differences[30] = 6.0     # frame 30 differs a lot from frame 29
    marks = difference_spikes(differences)
    assert np.nonzero(marks)[0].tolist() == [29]


def test_small_change_in_calm_shot_is_not_a_spike():
    from padel.shots.boundaries import difference_spikes
    differences = np.full(60, 0.3, dtype=np.float32)
    differences[30] = 2.0     # under SPIKE_MIN_GREY
    assert not difference_spikes(differences).any()


def test_cut_into_busy_close_up_uses_the_quiet_side():
    from padel.shots.boundaries import difference_spikes
    differences = np.r_[np.full(30, 0.3), [25.0], np.full(29, 10.0)].astype(np.float32)
    assert difference_spikes(differences)[29]


def test_both_rules_record_which_rule_cut():
    from padel.shots.boundaries import shots_from_both_rules
    probabilities = np.zeros(100, dtype=np.float32)
    probabilities[19] = 0.9                    # TransNetV2 cut after frame 19
    differences = np.full(100, 0.3, dtype=np.float32)
    differences[60] = 6.0                      # jump cut between frames 59 and 60
    shots = shots_from_both_rules(probabilities, differences)
    assert [(s["start_frame"], s["end_frame"], s["cut_rule"]) for s in shots] == [
        (0, 20, "start"), (20, 60, "transnetv2"), (60, 100, "diff_spike")]


def test_frames_after_cut_into_busy_close_up_are_not_spikes():
    from padel.shots.boundaries import difference_spikes
    differences = np.r_[np.full(30, 0.3), [25.0], np.tile([8.0, 10.0, 9.0, 11.0], 8)].astype(np.float32)
    assert np.nonzero(difference_spikes(differences))[0].tolist() == [29]


def test_dissolve_gives_one_mark_at_its_peak():
    from padel.shots.boundaries import difference_spikes
    differences = np.full(60, 0.3, dtype=np.float32)
    differences[30:34] = [9.4, 9.9, 9.8, 8.3]
    assert np.nonzero(difference_spikes(differences))[0].tolist() == [30]
