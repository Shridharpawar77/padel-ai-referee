"""Tests for session L's serve check (padel.viz.serve_bounce): a dropped ball against one that came over the net."""

import numpy as np

from padel.viz import serve_bounce as sb

FPS = 30.0
BOX = [900.0, 300.0, 960.0, 470.0]          # a near-ish player 170 px tall
FOOT_M = [3.0, 1.5]                         # behind the near service line, left of the centre line


def track_of(points: dict) -> dict:
    """A track over frames 0..199 with detections at the given {frame: (x, y)}."""
    frames = np.arange(200)
    xy = np.array([points.get(int(f), (np.nan, np.nan)) for f in frames], dtype=float)
    return {"frame": frames, "xy": xy, "interpolated": np.zeros(200, dtype=bool)}


def dropped_points(bounce: int, hit: int) -> dict:
    """A ball falling beside the box to the floor at `bounce`, then rising to the hit, 5 px sideways in all."""
    points = {f: (965.0, 380.0 + 5.0 * (f - (bounce - 15))) for f in range(bounce - 15, bounce + 1)}
    points.update({f: (968.0, 455.0 - 4.0 * (f - bounce)) for f in range(bounce + 1, hit + 1)})
    return points


def clip_of(points: dict, contacts: list[dict], fit_points: dict | None = None) -> dict:
    player = {"slot": "near_left", "box": BOX, "foot_m": FOOT_M}
    return {"track": track_of(points), "players": {f: [player] for f in range(200)}, "contacts": contacts,
            "fit_points": fit_points or {}, "fit_floor": [], "fps": FPS, "H_at": lambda f: None}


def racket(frame: int, slot: str = "near_left", side: str = "near") -> dict:
    return {"frame": frame, "type": "racket", "player_slot": slot, "side": side, "ball_px": [968.0, 400.0]}


PLAYER = {"slot": "near_left", "box": BOX, "foot_m": FOOT_M}


def test_a_dropped_ball_is_the_servers_own_bounce():
    clip = clip_of(dropped_points(100, 115), [racket(115), {"frame": 140, "type": "floor", "side": "far"}])
    row = sb.test_bounce({"frame": 100, "ball_px": [965.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.OWN
    assert row["crossing_after"] == "contact floor at 140" and sb.is_serve(row)
    assert row["sideways_cm"] < 10


def test_a_ball_from_the_other_half_came_over_the_net():
    contacts = [racket(60, "far_right", "far"), racket(115)]
    clip = clip_of(dropped_points(100, 115), contacts)
    row = sb.test_bounce({"frame": 100, "ball_px": [965.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.OVER


def test_a_fitted_point_on_the_other_half_also_counts():
    clip = clip_of(dropped_points(100, 115), [racket(115)], fit_points={70: [4.0, 14.0, 1.0]})
    row = sb.test_bounce({"frame": 100, "ball_px": [965.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.OVER


def test_a_ball_arriving_sideways_was_not_dropped():
    points = {f: (600.0 + 20.0 * (f - 85), 455.0) for f in range(85, 101)}
    points.update({f: (920.0 + 20.0 * (f - 100), 455.0 - 4.0 * (f - 100)) for f in range(101, 116)})
    clip = clip_of(points, [racket(115)])
    row = sb.test_bounce({"frame": 100, "ball_px": [920.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.ARRIVED


def test_too_few_detections_before_the_bounce_is_not_tracked():
    points = {f: p for f, p in dropped_points(100, 115).items() if f >= 98}
    clip = clip_of(points, [racket(115)])
    row = sb.test_bounce({"frame": 100, "ball_px": [965.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.NOT_TRACKED


def test_no_hit_by_that_player_within_a_second():
    clip = clip_of(dropped_points(100, 115), [racket(115, "near_right")])
    row = sb.test_bounce({"frame": 100, "ball_px": [965.0, 455.0], "source": "test"}, PLAYER, clip)
    assert row["verdict"] == sb.NO_HIT


def test_the_diagonal_box_follows_where_the_server_stands():
    assert sb.diagonal_of({"slot": "far_left", "foot_m": [5.36, 18.7]}) == "near_left"
    assert sb.diagonal_of({"slot": "near_left", "foot_m": [3.0, 1.5]}) == "far_right"


def test_a_serve_by_its_landing_needs_the_diagonal_box():
    server = {"slot": "near_left", "box": BOX, "foot_m": FOOT_M}
    clip = clip_of({}, [{"frame": 40, "type": "floor", "side": "far", "ground_m": [7.0, 14.0]}])
    assert sb.serve_by_landing(clip, 10, server)["box"] == "far_right"
    clip = clip_of({}, [{"frame": 40, "type": "floor", "side": "far", "ground_m": [2.0, 14.0]}])
    assert sb.serve_by_landing(clip, 10, server) is None
