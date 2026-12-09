"""Flight evidence beside C2's contact candidates (padel.events.flight_contacts)."""

import numpy as np
import pytest

from conftest import broadcast_camera
from padel.events import flight_contacts as fc

CAMERA = broadcast_camera()


def candidate(frame: int, kind: str = "floor", slot=None) -> dict:
    """A C2 candidate with the fields the merge reads."""
    return {"frame": frame, "type": kind, "ball_px": [900.0, 600.0], "side": "near", "player_slot": slot,
            "ground_m": [4.0, 5.0], "wall_point_m": None}


def flight_contact(frame: int, kind: str, point, good: bool = True, tau: float | None = None) -> dict:
    """A flights-file contact as src/scripts/fit_flights.py writes it."""
    return {"candidate_frame": frame, "found_by": "c2_candidates", "kind": kind, "good": good, "pixels_good": good,
            "type_by_fit": {"free": "racket", "far_back": "glass"}.get(kind, kind), "weight": 0.95,
            "weights": {kind: 0.95}, "tau_frame": frame + 0.4 if tau is None else tau, "point_m": point,
            "point_sigma_m": [0.05, 0.1, 0.0], "point_cov_xy": [[0.0025, 0.0], [0.0, 0.01]],
            "speed_in_mps": 12.0, "types": {kind: {"score": 40.0}}}


def player(slot: str, foot, wrist_height: float, box=(800, 400, 900, 700)) -> dict:
    """A player whose right wrist is drawn at a height above their foot point (on their foot's y plane)."""
    keypoints = [[0.0, 0.0, 0.0]] * 17
    wrist = CAMERA.project(np.array([[foot[0] + 0.4, foot[1], wrist_height]]))[0]
    keypoints[10] = [float(wrist[0]), float(wrist[1]), 0.9]
    return {"slot": slot, "foot_m": list(foot), "kpts": keypoints, "box": list(box)}


def test_matching_is_one_to_one_and_nearest_first():
    candidates = [candidate(100), candidate(103)]
    flights = [flight_contact(102, "floor", [4.0, 5.0, 0.0])]
    assert fc.match(candidates, flights) == {1: flights[0]}


def test_a_good_floor_fit_replaces_the_frame_and_gives_a_landing_point():
    merged = fc.attach_flights([candidate(100)], {"contacts": [flight_contact(100, "floor", [4.2, 5.1, 0.0])]},
                               {}, lambda frame: CAMERA)
    c = merged[0]
    assert c["type"] == "floor" and c["type_source"] == "flight" and c["rule_type"] == "floor"
    assert c["frame"] == 100 and c["frame_c2"] == 100
    assert c["landing_m"] == [4.2, 5.1] and c["landing_cov_m2"][1][1] == pytest.approx(0.01)


def test_a_weak_fit_keeps_the_rules_answer_but_is_recorded():
    merged = fc.attach_flights([candidate(100)], {"contacts": [flight_contact(100, "floor", [4.2, 5.1, 0.0], False)]},
                               {}, lambda frame: CAMERA)
    c = merged[0]
    assert c["type_source"] == "rules" and "landing_m" not in c and c["flight"]["good"] is False


def test_the_hitter_is_the_player_whose_lifted_wrist_is_nearest_the_hit():
    players = {101: [player("near_left", (2.0, 2.0), 1.0), player("near_right", (7.0, 2.5), 1.1)]}
    merged = fc.attach_flights([candidate(100, "racket", "near_left")],
                               {"contacts": [flight_contact(100, "free", [7.4, 2.5, 1.1], tau=100.6)]},
                               players, lambda frame: CAMERA)
    c = merged[0]
    assert c["type"] == "racket" and c["player_slot"] == "near_right" and c["hitter"]["by"] == "wrist"
    assert c["hitter"]["distance_m"] < 0.05 and c["hit_height_m"] == pytest.approx(1.1)


def test_a_body_hit_stays_a_player_contact():
    merged = fc.attach_flights([candidate(100, "player", "near_left")],
                               {"contacts": [flight_contact(100, "free", [2.0, 2.0, 1.2])]},
                               {100: [player("near_left", (2.0, 2.0), 1.0)]}, lambda frame: CAMERA)
    assert merged[0]["type"] == "player"


def test_wrist_swing_is_the_fastest_wrist_in_box_heights_per_frame():
    still = player("near_left", (2.0, 2.0), 1.0)
    moved = player("near_left", (2.0, 2.0), 1.0)
    moved["kpts"][10] = [moved["kpts"][10][0] + 60.0, moved["kpts"][10][1], 0.9]
    swing = fc.wrist_swing("near_left", 100, {97: [still], 103: [moved]})
    assert swing == pytest.approx(60.0 / 6 / 300.0, abs=1e-4)
    assert fc.wrist_swing("near_left", 100, {97: [still]}) is None


def test_a_fit_that_disagrees_with_the_rules_keeps_the_rules_answer_with_a_note():
    merged = fc.attach_flights([candidate(100, "racket", "near_left")],
                               {"contacts": [flight_contact(100, "far_back", [5.0, 20.0, 1.5])]}, {}, lambda f: CAMERA)
    c = merged[0]
    assert c["type"] == "racket" and c["type_source"] == "rules" and "the flight fit says glass" in c["notes"]


def test_a_fit_is_used_where_the_rules_gave_up():
    merged = fc.attach_flights([candidate(100, "other")],
                               {"contacts": [flight_contact(100, "far_back", [5.0, 20.0, 1.5])]}, {}, lambda f: CAMERA)
    assert merged[0]["type"] == "glass" and merged[0]["wall_point_m"] == [5.0, 20.0, 1.5]
