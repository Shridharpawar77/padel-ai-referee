"""One bounce and one swing at a time (padel.events.physical_rules), and the serve's front foot and verdict."""

import numpy as np
import pytest

from conftest import broadcast_camera, image_to_court_of
from padel.court.model import apply_homography
from padel.events import serve
from padel.events.decision import load_events_config
from padel.events.physical_rules import apply_physical_rules
from padel.events.serve_calls import looks_like_a_bounce, server_behind_line_3d
from padel.io.event_log import ABSTAIN, Call

CAMERA = broadcast_camera()
SERVE_CFG = load_events_config()["serve"]


def floor(frame: int, strength: float, side: str = "near", source: str = "rules") -> dict:
    return {"frame": frame, "type": "floor", "side": side, "strength": strength, "type_source": source,
            "landing_m": [5.0, 5.0], "notes": []}


def hit(frame: int, side: str, swing: float, strength: float = 1.0) -> dict:
    return {"frame": frame, "type": "racket", "side": side, "strength": strength, "wrist_swing": swing,
            "type_source": "rules", "notes": []}


def types(contacts: list[dict]) -> list[str]:
    return [c["type"] for c in contacts]


def test_a_run_of_floor_contacts_along_one_flight_keeps_one():
    # Dev shot 80, 24613-24626: four "bounces" in 13 frames; the strongest (frame 4) stays.
    contacts = [floor(0, 1.0, "far"), floor(4, 2.0), floor(9, 1.5), floor(13, 0.5)]
    counts = apply_physical_rules(contacts)
    assert types(contacts) == ["other", "floor", "other", "other"] and counts["one bounce"] == 3
    assert contacts[0]["physical_rule"] == {"rule": "one bounce", "was": "floor", "was_source": "rules",
                                            "kept_frame": 4}
    assert "landing_m" not in contacts[0] and contacts[0]["type_source"] == "physical rule"
    assert contacts[0]["notes"]


def test_a_flight_floor_beats_a_rally_structure_bounce_which_beats_a_stronger_candidate():
    contacts = [floor(0, 5.0), floor(5, 1.0, source="rally structure"), floor(8, 0.1, source="flight")]
    apply_physical_rules(contacts)
    assert types(contacts) == ["other", "other", "floor"]
    contacts = [floor(0, 5.0), floor(5, 1.0, source="rally structure")]
    apply_physical_rules(contacts)
    assert types(contacts) == ["other", "floor"]


def test_floors_far_enough_apart_or_split_by_a_hit_both_stay():
    contacts = [floor(0, 1.0), floor(12, 2.0)]
    apply_physical_rules(contacts)
    assert types(contacts) == ["floor", "floor"]
    contacts = [floor(0, 1.0), hit(5, "far", 0.2), floor(10, 2.0, "far")]
    apply_physical_rules(contacts)
    assert types(contacts) == ["floor", "racket", "floor"]


def test_one_swing_merges_a_teams_close_hits_and_keeps_the_fastest_wrist():
    contacts = [hit(0, "far", 0.05, strength=3.0), hit(8, "far", 0.30), hit(14, "far", 0.10)]
    counts = apply_physical_rules(contacts)
    assert types(contacts) == ["other", "racket", "other"] and counts["one swing"] == 2
    assert contacts[0]["physical_rule"]["kept_frame"] == 8


def test_hits_by_different_teams_or_split_by_the_other_half_both_stay():
    contacts = [hit(0, "near", 0.2), hit(8, "far", 0.1)]
    apply_physical_rules(contacts)
    assert types(contacts) == ["racket", "racket"]
    contacts = [hit(0, "far", 0.2), floor(5, 1.0, "near"), hit(10, "far", 0.1)]
    apply_physical_rules(contacts)
    assert types(contacts) == ["racket", "floor", "racket"]


def test_close_net_contacts_are_one_touch():
    contacts = [{"frame": f, "type": "net", "side": None, "strength": s, "notes": []} for f, s in ((0, 1.0), (3, 2.0))]
    assert apply_physical_rules(contacts)["one net touch"] == 1
    assert types(contacts) == ["other", "net"]


def server_with_ankles(points_m) -> dict:
    """A server whose two ankle keypoints are the camera's image of 3D points."""
    keypoints = [[0.0, 0.0, 0.0]] * 17
    for k, point in zip((15, 16), points_m):
        px = CAMERA.project(np.array([point], dtype=float))[0]
        keypoints[k] = [float(px[0]), float(px[1]), 0.9]
    return {"slot": "near_right", "kpts": keypoints, "foot_m": [7.0, 3.3]}


def test_the_front_ankle_is_placed_at_ankle_height_not_on_the_floor():
    z = SERVE_CFG["ankle_height_m"]
    server = server_with_ankles([(7.0, 2.7, z), (7.3, 2.2, z)])
    call = server_behind_line_3d(5, server, CAMERA, "near", SERVE_CFG, 0.9)
    assert call.evidence["front_ankle_m"] == pytest.approx([7.0, 2.7], abs=0.01)
    assert call.decision == "yes"                       # front foot at 2.8 m, 2 sigma behind 3.05 m
    # The floor homography puts the same ankle about 0.2 m towards the net.
    ankle_px = np.array([server["kpts"][15][:2]])
    assert apply_homography(image_to_court_of(CAMERA), ankle_px)[0, 1] > 2.85


def test_a_far_servers_front_foot_is_the_ankle_nearer_the_net():
    z = SERVE_CFG["ankle_height_m"]
    server = dict(server_with_ankles([(3.0, 17.3, z), (3.2, 18.0, z)]), slot="far_left")
    call = server_behind_line_3d(5, server, CAMERA, "far", SERVE_CFG, 0.9)
    assert call.evidence["front_ankle_m"][1] == pytest.approx(17.3, abs=0.02)
    assert call.evidence["front_foot_y_m"] == pytest.approx(17.2, abs=0.02)


def test_without_ankles_the_midpoint_call_is_used():
    server = {"slot": "near_right", "kpts": [[0.0, 0.0, 0.0]] * 17, "foot_m": [7.0, 2.0]}
    call = server_behind_line_3d(5, server, CAMERA, "near", SERVE_CFG, 0.9)
    assert call.decision == "yes" and "method" not in call.evidence


def checks(**decisions) -> dict:
    out = {}
    for name in serve.CHECKS:
        decision = decisions.get(name, "yes")
        if decision == "unseen":
            out[name] = serve.not_seen_call(name, 1, "not seen")
            continue
        p = {"yes": 0.99, "no": 0.02, ABSTAIN: 0.6}[decision]
        out[name] = Call(name, decision, p, max(p, 1 - p))
    return out


def test_an_unseen_check_makes_the_serve_abstain_and_leaves_p():
    verdict = serve.serve_verdict(1, checks(lands_in_box="unseen"), False, False)
    assert verdict.decision == ABSTAIN and verdict.reason == "not seen: lands in box"
    assert verdict.p == pytest.approx(0.99 ** 3)        # not 0.99^3 * 0.5, which leaned FAULT
    assert verdict.evidence["not_seen"] == ["lands_in_box"]


def test_a_seen_confident_fail_is_still_a_fault_and_nothing_seen_is_a_coin_flip():
    assert serve.serve_verdict(1, checks(lands_in_box="unseen", server_behind_line="no"), False, False).decision \
        == "fault"
    nothing = {name: serve.not_seen_call(name, 1, "not seen") for name in serve.CHECKS}
    assert serve.serve_verdict(1, nothing, False, False).p == 0.5


def test_a_retyped_contact_is_never_a_serves_self_bounce():
    merged = {"frame": 5, "type": "other", "upward_kick": True, "physical_rule": {"rule": "one swing"}}
    assert not looks_like_a_bounce(merged)
    assert looks_like_a_bounce({"frame": 5, "type": "other", "upward_kick": True})
