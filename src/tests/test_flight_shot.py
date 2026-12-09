"""Per-shot flight logic (padel.ball.flight_shot): cutting a track, splitting a segment that hides a hit, gap filling."""

import numpy as np

from flight_world import FPS, make_rally
from padel.ball import flight as fl
from padel.ball import flight_shot as fs


def track_of(frames: np.ndarray, pixels: np.ndarray, first: int, last: int) -> dict:
    """A read_track-style dict over frames first..last with the given detections."""
    all_frames = np.arange(first, last + 1)
    xy = np.full((len(all_frames), 2), np.nan)
    xy[frames - first] = pixels
    return {"frame": all_frames, "xy": xy, "score": np.full(len(all_frames), 0.9),
            "interpolated": np.zeros(len(all_frames), dtype=bool)}


def test_cut_segments_splits_at_cuts_and_long_gaps():
    frames = np.array([10, 11, 12, 13, 15, 16, 17, 30, 31, 32])
    track = track_of(frames, np.column_stack([frames * 3.0, frames * 2.0]), 10, 32)
    P = {f: np.eye(3, 4) for f in range(10, 33)}
    segments = fs.cut_segments(track, [14], P, FPS)
    assert [list(s.segment.frames) for s in segments] == [[10, 11, 12, 13], [15, 16, 17], [30, 31, 32]]
    assert (segments[0].end_cut, segments[1].start_cut, segments[2].start_cut) == (14, 14, None)


def test_an_unexplained_segment_is_split_at_the_hidden_hit():
    rally = make_rally(np.array([4.0, 15.0, 2.0, 0.0, -12.0, 1.0]), "free", seed=5, drop=0, frames_each_side=10,
                       hit_velocity=[1.0, 12.5, 6.0])
    hidden = np.abs(rally.frames - rally.contact_frame) < 2.0        # the ball is lost at the racket
    segment = fl.Segment(rally.frames[~hidden], rally.pixels[~hidden], rally.P[~hidden], FPS)
    whole = fs.SegmentFit(None, None, segment)
    fs.fit_segments([whole])
    assert not fs.explained(whole)
    parts, found = fs.split_unexplained([whole])
    assert len(found) == 1 and found[0]["found_by"] == "flight"
    assert abs(found[0]["frame"] - rally.contact_frame) <= 2
    assert all(fs.explained(p) for p in parts)


def test_without_removes_only_the_rejected_candidates():
    candidates = {5: [(100.0, 200.0, 0.9), (300.0, 50.0, 0.4)], 6: [(110.0, 190.0, 0.8)]}
    kept = fs.without(candidates, [{"frame": 5, "x": 300.0, "y": 50.0}])
    assert kept == {5: [(100.0, 200.0, 0.9)], 6: [(110.0, 190.0, 0.8)]}


def test_hitter_foot_is_the_nearest_box_within_reach():
    players = [{"box": [100, 100, 150, 250], "foot_m": [2.0, 3.0]}, {"box": [600, 100, 650, 250], "foot_m": [8.0, 4.0]}]
    assert fs.hitter_foot_of((160, 150), players) == (2.0, 3.0)
    assert fs.hitter_foot_of((400, 150), players) is None


def test_first_surface_of_an_incoming_flight():
    towards_wall = fl.Flight(0.0, np.array([5.0, 1.0, 1.2, 0.0, -12.0, 0.0]), np.zeros(5), np.zeros((6, 6)))
    assert fs.first_surface(towards_wall, 0, FPS) == "near_back"
    dropping = fl.Flight(0.0, np.array([5.0, 8.0, 0.8, 0.0, -2.0, -3.0]), np.zeros(5), np.zeros((6, 6)))
    assert fs.first_surface(dropping, 0, FPS) == "floor"


def test_a_racket_fit_with_no_wrist_near_the_hit_is_refused():
    from types import SimpleNamespace

    from conftest import broadcast_camera
    from padel.ball import contact_fit as cf

    free = cf.JointFit("free", 100.2, np.array([2.0, 2.0, 1.2]), np.zeros(3), np.zeros(3), np.zeros(10),
                       np.zeros((10, 10)), 10, 1.0, True)
    contact = fs.ContactFit(100, {"type": "racket"}, "free", (2.0, 2.0), free, [free], {"free": 1.0})
    keypoints = [[0.0, 0.0, 0.0]] * 17                     # no confident wrist
    players = {100: [{"slot": "near_left", "foot_m": [2.0, 2.0], "kpts": keypoints, "box": [0, 0, 10, 10]}]}
    data = SimpleNamespace(players=players, cameras=(np.array([100]), [broadcast_camera()]))
    fs.require_wrist(contact, data)
    assert not free.valid and contact.best is None and not contact.good
