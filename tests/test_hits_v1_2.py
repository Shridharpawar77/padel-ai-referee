"""Tests for pipeline version 1.2's typing (padel.events.hits_v1_2): padel's logic and the ball's height and reach."""

import numpy as np

from padel.court.camera import Camera
from padel.events import hits_v1_2 as hv

# A broadcast-like camera: 8 m up, 17.5 m behind the near back wall, looking down the court.
CAMERA = Camera(1500.0, np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]]) @
                np.array([[1.0, 0.0, 0.0], [0.0, np.cos(0.35), np.sin(0.35)], [0.0, -np.sin(0.35), np.cos(0.35)]]).T,
                np.zeros(3))


def hit(frame: int, end: str, p: float, *, height: float = 1.0, wrist: float | None = 0.2) -> dict:
    """A racket contact whose height comes from its flight point (so no camera is needed)."""
    return {"frame": frame, "type": "racket", "side": end, "player_slot": f"{end}_left", "p": p,
            "wrist_reach": wrist, "type_source": "flight", "point_m": [3.0, 5.0 if end == "near" else 15.0, height],
            "ground_m": [3.0, 5.0 if end == "near" else 15.0], "ball_px": [900.0, 500.0]}


def floor(frame: int, end: str) -> dict:
    return {"frame": frame, "type": "floor", "side": end, "p": 0.5, "ground_m": [3.0, 5.0 if end == "near" else 15.0],
            "ball_px": [900.0, 600.0]}


def run(contacts: list[dict]) -> tuple[list[dict], list[dict]]:
    return hv.apply_v1_2(contacts, {}, (np.array([0]), [CAMERA]))


def test_two_hits_in_a_row_by_the_same_team_get_one_retyped():
    out, retypes = run([hit(10, "near", 0.8), hit(40, "near", 0.4, wrist=0.9)])
    assert [c["type"] for c in out] == ["racket", "other"]
    assert retypes == [{"frame": 40, "was": "racket", "now": "other",
                        "why": "second racket hit in a row by the near team"}]


def test_a_hit_at_floor_height_out_of_reach_is_a_floor_bounce():
    out, _ = run([hit(10, "far", 0.6, height=0.05, wrist=0.9)])
    assert out[0]["type"] == "floor" and out[0]["player_slot"] is None and out[0]["side"] == "far"


def test_a_hit_beside_a_wrist_well_above_the_floor_stays_a_hit():
    out, retypes = run([hit(10, "far", 0.6, height=1.2, wrist=0.1)])
    assert out[0]["type"] == "racket" and retypes == []


def test_alternating_hits_are_untouched():
    contacts = [hit(10, "near", 0.5), floor(25, "far"), hit(40, "far", 0.5), hit(70, "near", 0.5)]
    out, retypes = run(contacts)
    assert [c["type"] for c in out] == ["racket", "floor", "racket", "racket"] and retypes == []


def test_a_contact_on_the_other_half_between_breaks_the_pair():
    out, retypes = run([hit(10, "near", 0.8), floor(25, "far"), hit(40, "near", 0.3, wrist=0.9)])
    assert retypes == []


def test_no_evidence_and_close_probabilities_keep_both():
    out, retypes = run([hit(10, "near", 0.52), hit(40, "near", 0.5)])
    assert retypes == []


def test_version_1_1_leaves_the_contacts_as_they_are():
    contacts = [hit(10, "near", 0.8), hit(40, "near", 0.4, wrist=0.9)]
    assert hv.contacts_for("1.1", contacts, {}, (np.array([0]), [CAMERA])) is contacts
