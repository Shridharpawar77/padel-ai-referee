"""Tests for the dev/eval split rule in configs/splits.yaml."""

from padel.splits import split_for_frame


def test_first_frame_is_dev():
    assert split_for_frame(0) == "dev"


def test_edge_at_120_seconds():
    # At 30000/1001 fps, frame 3596 starts at 119.987 s and frame 3597 at 120.020 s.
    assert split_for_frame(3596) == "dev"
    assert split_for_frame(3597) == "eval"


def test_edge_at_240_seconds():
    # Frame 7192 starts at 239.973 s and frame 7193 at 240.006 s, just past the
    # edge. Float seconds would put both within 0.03 s of 240.
    assert split_for_frame(7192) == "eval"
    assert split_for_frame(7193) == "dev"


def test_blocks_alternate_over_the_whole_clip():
    # The middle frame of each 2-minute block of the 928.8 s clip.
    fps = 30000 / 1001
    for block, expected in enumerate(["dev", "eval"] * 4):
        middle_frame = round((block * 120 + 60) * fps)
        assert split_for_frame(middle_frame) == expected


def test_last_frame_of_clip_is_eval():
    # Frame 27834 starts at 928.728 s, inside block 7 (840-960 s).
    assert split_for_frame(27834) == "eval"
