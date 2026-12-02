"""Player identity (padel.scouting.identity) and the scouting script's naming and trust cap, on synthetic data."""

import numpy as np
import pytest

from conftest import load_script
from padel.scouting import identity

DARK, LIGHT = np.array([50.0, 128.0, 122.0]), np.array([165.0, 124.0, 127.0])


def player(slot: str, shoulders_y: float = 100.0, hips_y: float = 200.0, score: float = 0.9) -> dict:
    kpts = [[0.0, 0.0, 0.0]] * 17
    kpts[5], kpts[6] = [100.0, shoulders_y, score], [160.0, shoulders_y, score]
    kpts[11], kpts[12] = [105.0, hips_y, score], [155.0, hips_y, score]
    return {"slot": slot, "box": [80, 60, 180, 320], "kpts": kpts}


def test_torso_box_is_the_inner_part_of_the_shoulder_hip_box():
    assert identity.torso_box(player("near_left")) == (112, 120, 148, 180)
    assert identity.torso_box(player("near_left", score=0.1)) is None        # keypoints not confident
    assert identity.torso_box({"slot": "near_left", "kpts": None}) is None


def test_torso_colour_is_the_median_lab_colour():
    image = np.zeros((300, 300, 3), dtype=np.uint8)
    image[:, :] = (255, 255, 255)                                            # white shirt
    image[130:135, 115:120] = (0, 0, 0)                                      # a dark logo is outvoted
    colour = identity.torso_colour(image, (112, 120, 148, 180))
    assert colour[0] == pytest.approx(255, abs=1)


def test_teams_follow_the_shirts_and_partners_follow_their_side():
    rng = np.random.default_rng(0)
    shot_pairs = {}
    for shot in range(10):
        near, far = (DARK, LIGHT) if shot % 2 else (LIGHT, DARK)             # teams change ends between shots
        shot_pairs[shot] = {"near": near + rng.normal(0, 3, 3), "far": far + rng.normal(0, 3, 3)}
    centres = identity.fit_team_centres(shot_pairs)
    assert centres[0][0] < centres[1][0]                                     # team_A is the darker shirt
    spread = identity.colour_spread(shot_pairs, centres)
    teams, confidence = identity.assign_teams(shot_pairs[1], centres, spread)
    assert teams == {"near": "team_A", "far": "team_B"} and confidence > 0.99
    teams, _ = identity.assign_teams(shot_pairs[2], centres, spread)
    assert teams == {"near": "team_B", "far": "team_A"}


def test_missing_pair_still_decides_but_with_less_margin():
    centres = np.array([DARK, LIGHT])
    teams, confidence = identity.assign_teams({"far": LIGHT}, centres, 10.0)
    assert teams["far"] == "team_B" and 0.5 < confidence < 1.0


def test_identity_names_the_side_as_the_player_sees_it():
    assert identity.identity_of("near_left", "team_A") == "team_A_left"
    assert identity.identity_of("near_right", "team_A") == "team_A_right"
    assert identity.identity_of("far_left", "team_B") == "team_B_right"      # facing the camera: mirrored
    assert identity.identity_of("far_right", "team_B") == "team_B_left"


def test_pair_colours_use_both_slots_of_an_end():
    pairs = identity.pair_colours({"near_left": [DARK], "near_right": [DARK + 2], "far_left": [LIGHT]})
    assert pairs["near"] == pytest.approx(DARK + 1) and pairs["far"] == pytest.approx(LIGHT)


def test_scouting_names_uncertain_slots_unknown_and_caps_trust():
    script = load_script("build_scouting")
    identities = {"shots": {"3": {"near_left": {"identity": "team_A_left", "confidence": 0.95},
                                  "far_left": {"identity": "team_B_right", "confidence": 0.6}}}}
    player_of = script.player_of_from(identities)
    assert player_of(3, "near_left") == "team_A_left"
    assert player_of(3, "far_left") == script.UNKNOWN and player_of(9, "near_left") == script.UNKNOWN
    report = {"a": {"value": 1, "trust": "reliable", "reason": "ok"},
              "b": [{"value": 2, "trust": "indicative", "reason": "short"}]}
    script.cap_trust(report)
    assert report["a"]["trust"] == "indicative" and "identity" in report["a"]["reason"]
    assert report["b"][0]["reason"].startswith("short; identity")             # grades inside lists too
