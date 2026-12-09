"""Tests for the dev/eval split rule in src/configs/splits.yaml."""

import pytest

from padel.splits import split_for_frame, split_for_span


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


def test_span_inside_one_dev_block():
    assert split_for_span(0, 3597) == "dev"  # frames 0..3596, the whole first block


def test_span_inside_one_eval_block():
    assert split_for_span(3597, 4000) == "eval"


def test_span_ending_exactly_at_block_edge_is_not_straddle():
    # end_frame is exclusive, so frame 3597 (the first eval frame) is not in the span.
    assert split_for_span(3500, 3597) == "dev"


def test_span_crossing_block_edge_is_straddle():
    assert split_for_span(3500, 3598) == "straddle"


def test_span_covering_two_edges_is_straddle():
    # Starts in block 0 (dev) and ends in block 2 (dev again): still neither split.
    assert split_for_span(100, 7300) == "straddle"


def test_empty_span_is_an_error():
    with pytest.raises(ValueError):
        split_for_span(10, 10)
