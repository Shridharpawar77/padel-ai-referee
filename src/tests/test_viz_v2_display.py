"""The whole-rally fit on the page (padel.viz.v2_display, sessions K2 and K3): which flights draw, the fit's own
turns, the checked pieces that fill its gaps, and the jumps between paths."""

import numpy as np

from padel.viz.v2_display import (OFF_DETECTIONS, fill_pieces, flight_detections, frames_covered, joins_without_jump,
                                  jump_count, page_flight, points_by_frame, turn_points)

FPS = 30.0


def line_path(first: int, last: int, y0: float = 0.0, step: float = 0.5) -> dict:
    """A straight path along the court, one point per frame, step metres apart."""
    return {"first": first, "last": last,
            "points_m": [[5.0, y0 + step * k, 1.0] for k in range(last - first + 1)]}


def test_a_flight_draws_only_within_the_bound_and_every_check():
    flight = line_path(10, 20) | {"failed": []}
    assert page_flight(flight, 8.0, 12.0)["drawn"]
    assert page_flight(flight, 12.5, 12.0)["failed"] == [OFF_DETECTIONS]
    assert not page_flight(flight, None, 12.0)["drawn"]          # no detection: nothing confirms it
    assert not page_flight(flight | {"failed": ["passes under the net"]}, 3.0, 12.0)["drawn"]


def test_a_flight_explains_its_detections_up_to_not_including_its_last_frame():
    frames = np.array([9, 10, 15, 20, 21])
    assert list(flight_detections(frames, 10, 20, False)) == [1, 2]
    assert list(flight_detections(frames, 10, 20, True)) == [1, 2, 3]    # the chain's last flight keeps its end


def test_turns_are_the_fits_own_knots_and_drawn_with_a_drawn_flight():
    a = line_path(10, 20) | {"drawn": True}
    b = line_path(20, 30, y0=5.0) | {"drawn": False}
    chain = {"knots": [{"frame": 10, "source": "asserted"}, {"frame": 20, "source": "turn"},
                       {"frame": 30, "source": "chain_end"}]}
    turns = turn_points(chain, [a, b])
    assert [(t["frame"], t["drawn"]) for t in turns] == [(20, True)]
    assert turns[0]["point_m"] == b["points_m"][0]


def test_fill_pieces_cover_only_the_frames_the_fit_leaves_empty():
    path = line_path(10, 30)
    pieces = fill_pieces(path, covered=set(range(15, 25)) | {28}, dashed=False)
    assert [(p["first"], p["last"]) for p in pieces] == [(10, 14), (25, 27), (29, 30)]
    assert pieces[0]["points_m"] == path["points_m"][:5]
    assert not pieces[0]["dashed"]


def test_a_one_frame_run_is_not_a_fill_piece():
    pieces = fill_pieces(line_path(10, 12), covered={11}, dashed=True)
    assert pieces == []


def test_points_by_frame_takes_the_later_path_where_two_share_a_frame():
    points = points_by_frame([line_path(10, 12, y0=0.0), line_path(12, 13, y0=7.0)])
    assert points[12] == [5.0, 7.0, 1.0]
    assert sorted(points) == [10, 11, 12, 13]


def test_a_jump_is_a_step_faster_than_the_speed_cap():
    slow = points_by_frame([line_path(0, 5, step=1.4)])           # 42 m/s at 30 fps: under the 45 m/s cap
    assert jump_count(slow, FPS) == 0
    fast = points_by_frame([line_path(0, 2), line_path(3, 5, y0=10.0)])   # 9 m between frames 2 and 3
    assert jump_count(fast, FPS) == 1


def test_a_fill_piece_that_meets_the_fit_with_a_jump_is_left_out():
    fit = points_by_frame([line_path(0, 9, step=0.5)])           # ends at y = 4.5 m on frame 9
    near = line_path(10, 15, y0=5.0)
    far = line_path(10, 15, y0=12.0)
    assert joins_without_jump(near, fit, FPS)
    assert not joins_without_jump(far, fit, FPS)
    assert joins_without_jump(line_path(40, 45), fit, FPS)       # meets nothing: nothing to contradict


def test_frames_covered_counts_each_frame_once():
    assert frames_covered([line_path(0, 3), line_path(3, 5)]) == set(range(6))
