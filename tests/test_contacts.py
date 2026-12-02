"""Contact candidates, their type rules and the learned step, on synthetic tracks and a synthetic camera."""

import numpy as np
import pytest

from conftest import broadcast_camera, image_to_court_of
from padel.events import contact_type, contacts
from padel.events.contact_model import UNTRAINED_P, contact_probability, match_to_labels, train_contact_model


def make_track(points: list[tuple[float, float]], start: int = 100) -> dict:
    """A track dict like padel.io.ball_tracks.read_track, every frame detected."""
    xy = np.array(points, dtype=float)
    return {"frame": np.arange(start, start + len(xy)), "xy": xy, "score": np.full(len(xy), 0.9),
            "interpolated": np.zeros(len(xy), dtype=bool)}


def test_floor_bounce_gives_one_candidate_with_a_flip():
    track = make_track([(900 + 8 * t, 800 - 6 * abs(t - 10)) for t in range(21)])
    found = contacts.find_candidates(track)
    assert [c["frame"] for c in found] == [110]
    assert found[0]["down_up_flip"] and found[0]["upward_kick"]


def test_bounce_of_a_ball_moving_away_is_an_upward_kick_without_a_flip():
    # Moving up the image throughout (away from the camera), faster after the bounce.
    track = make_track([(900, 800 - 2 * t) if t <= 10 else (900, 780 - 8 * (t - 10)) for t in range(21)])
    found = contacts.find_candidates(track)
    assert len(found) == 1 and abs(found[0]["frame"] - 110) <= 1
    assert found[0]["upward_kick"] and not found[0]["down_up_flip"]


def test_racket_reversal_is_a_candidate():
    points = [(900 + 5 * t, 300 + 10 * t) for t in range(11)]
    points += [(points[-1][0] - 4 * t, points[-1][1] - 12 * t) for t in range(1, 11)]
    found = contacts.find_candidates(make_track(points))
    assert [c["frame"] for c in found] == [110]
    assert found[0]["turn_deg"] > 150


def test_straight_flight_and_a_lob_top_give_nothing():
    straight = make_track([(400 + 7 * t, 600 - 3 * t) for t in range(30)])
    # Gravity at the far side of the court is about 0.65 px/frame^2 in the image.
    lob = make_track([(500 + 2 * t, 300 + 0.33 * (t - 15) ** 2) for t in range(30)])
    assert contacts.find_candidates(straight) == []
    assert contacts.find_candidates(lob) == []


def test_missing_points_give_no_velocity():
    track = make_track([(900 + 8 * t, 800 - 6 * abs(t - 10)) for t in range(21)])
    track["xy"][8] = np.nan
    assert contacts.window_velocities(track["xy"], 11) is None      # 11 - 3 = 8 is missing
    assert contacts.window_velocities(track["xy"], 12) is not None


def candidate_at(point_m, motion: dict, players=None) -> dict:
    """A described candidate whose ball pixel is the synthetic camera's image of a 3D court point."""
    camera = broadcast_camera()
    ball = camera.project(np.array([point_m], dtype=float))[0]
    c = {"frame": 100, "ball_px": [float(ball[0]), float(ball[1])], "interpolated": False,
         "turn_deg": 0.0, "down_up_flip": False, "up_down_flip": False, "upward_kick": False,
         "downward_kick": False, "x_flip": False, "speed_ratio": 1.0, **motion}
    c.update(contact_type.geometry_features(c, image_to_court_of(camera), camera, players or []))
    c.update(contact_type.classify(c))
    return c


def test_floor_bounce_in_the_court():
    c = candidate_at((5.0, 15.0, 0.0), {"upward_kick": True, "turn_deg": 40.0})
    assert c["type"] == "floor" and c["side"] == "far"
    assert c["ground_m"] == pytest.approx([5.0, 15.0], abs=1e-3)


def test_side_wall_contact_takes_the_panel_material():
    glass = candidate_at((0.0, 17.0, 1.5), {"x_flip": True, "turn_deg": 120.0})    # second step from the far end
    mesh = candidate_at((10.0, 10.0, 2.0), {"x_flip": True, "turn_deg": 120.0})    # centre fence
    assert glass["type"] == "glass" and glass["wall"] == "left" and glass["side"] == "far"
    assert glass["wall_point_m"] == pytest.approx([0.0, 17.0, 1.5], abs=1e-3)
    assert mesh["type"] == "mesh" and mesh["wall"] == "right"


def test_far_back_wall_needs_the_ball_to_come_back():
    hit = candidate_at((4.0, 20.0, 2.0), {"downward_kick": True, "turn_deg": 60.0})
    assert hit["type"] == "glass" and hit["wall"] == "far_back"
    away = candidate_at((4.0, 20.0, 2.0), {"upward_kick": True, "turn_deg": 60.0})
    assert away["type"] != "glass"


def test_racket_by_wrist_and_net_by_the_ray():
    camera = broadcast_camera()
    ball = camera.project(np.array([[3.0, 5.0, 1.2]]))[0]
    keypoints = [[0.0, 0.0, 0.0]] * 17
    keypoints[10] = [ball[0] + 10.0, ball[1] + 10.0, 0.9]                       # right wrist beside the ball
    player = {"slot": "near_left", "box": [ball[0] - 60, ball[1] - 80, ball[0] + 60, ball[1] + 200], "kpts": keypoints}
    racket = candidate_at((3.0, 5.0, 1.2), {"turn_deg": 160.0}, [player])
    assert racket["type"] == "racket" and racket["player_slot"] == "near_left" and racket["side"] == "near"
    net = candidate_at((5.0, 10.0, 0.5), {"speed_ratio": 0.3})
    assert net["net_hit"] and net["type"] == "net" and net["side"] is None


def test_floor_near_the_near_back_wall_is_flagged_ambiguous():
    c = candidate_at((5.0, 2.0, 0.0), {"upward_kick": True})
    c["notes"] = contact_type.ambiguity_notes(c)
    assert c["type"] == "floor" and "could be the near back glass" in c["notes"]


def synthetic_dev_candidates(n: int = 40) -> tuple[list[dict], list[bool]]:
    """Real contacts turn sharply near a wrist; false ones turn a little, far from anyone. Dev frames only."""
    rng = np.random.default_rng(0)
    found, real = [], []
    for i in range(n):
        is_real = i % 2 == 0
        found.append({"frame": 100 + 50 * i, "turn_deg": rng.normal(150 if is_real else 45, 15),
                      "down_up_flip": is_real, "upward_kick": is_real, "x_flip": False, "speed_ratio": 1.5,
                      "speed_before_px": 10.0, "speed_after_px": 12.0, "wrist_reach": 0.2 if is_real else 2.0,
                      "box_reach": None, "inside_box": False, "at_feet": False, "wall_distance_m": 3.0,
                      "near_wall": False, "net_hit": False, "interpolated": False,
                      "frames_to_next_detection": 1, "strength": 1.0})
        real.append(is_real)
    return found, real


def test_learned_step_separates_and_is_calibrated_on_dev_only():
    found, real = synthetic_dev_candidates()
    model = train_contact_model(found, real)
    p = [contact_probability(model, c) for c in found]
    assert np.mean([q for q, r in zip(p, real) if r]) > 0.8
    assert np.mean([q for q, r in zip(p, real) if not r]) < 0.2
    assert contact_probability(None, found[0]) == UNTRAINED_P
    found[3]["frame"] = 5000          # an eval frame (block 1)
    with pytest.raises(ValueError):
        train_contact_model(found, real)


def test_candidates_are_matched_to_labels_within_tolerance():
    found = [{"frame": f} for f in (100, 120, 200)]
    assert match_to_labels(found, [102, 205]) == [True, False, False]
