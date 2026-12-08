"""Version 1.3 of the point call (padel.events.calls_v1_3): padel's rules on the contacts that are real, one synthetic
rally per rule and per allowed case, the twins of version 1.1's point tests, and every field but the point's left as
version 1.1 has it."""

import json
from pathlib import Path

import pytest

from padel.events import calls_v1_1 as v11
from padel.events import calls_v1_3 as v13
from padel.io.event_log import Call, Event, RallyLog

REPO = Path(__file__).resolve().parents[1]
FROZEN = REPO / "results" / "rallies"
DERIVED = REPO / "data" / "derived" / "events" / "contacts"
THRESHOLD = 0.9
P = 0.99                                   # every synthetic contact's p; P(real) is then the top step
TOP = v13.p_real(P)


def contact(frame, surface, side, p=P, y=None, slot=None, px=(100.0, 200.0), court_m=None):
    """A logged contact; floor contacts get an in/out call whose court point is y metres down the court."""
    calls = []
    if surface == "floor":
        y = y if y is not None else (5.0 if side == "near" else 15.0)
        calls = [Call("in_out", "in", 1.0, p, {"frame": frame, "court_m": [5.0, y], "sigma_m": [0.1, 0.1]})]
    return Event(f"c{frame}", "contact", frame, frame / 30, p=p, surface=surface, side=side, position_px=list(px),
                 court_m=court_m, player_slot=slot, calls=calls)


def rally(*contacts):
    """A rally log holding these contacts (frames 0 to 999)."""
    return RallyLog({"code_commit": "test"}, "r0", 1, 0, 1000, 0.0, 33.3, list(contacts),
                    Call("rally_outcome", "abstain", 0.0, 0.0, {}, "v1.0"))


def candidate(frame, turn=90.0, before=10.0, after=10.0):
    """A contact stage candidate: only the path features version 1.3 reads."""
    return {"frame": frame, "turn_deg": turn, "speed_before_px": before, "speed_after_px": after}


def revised(*contacts, candidates=(), threshold=THRESHOLD):
    return v13.revise_point(v11.revise_calls(rally(*contacts), threshold, mesh_ends_point=True), list(candidates),
                            threshold)


def outcome_of(*contacts, candidates=(), threshold=THRESHOLD):
    return revised(*contacts, candidates=candidates, threshold=threshold).outcome


# ---- the twins of version 1.1's point tests


def test_two_bounces_on_the_near_side_mean_far_wins():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    assert call.evidence["winner_if_called"] == "far" and call.evidence["fip_rule"] == "13(b)"
    assert call.evidence["rule"] == "Double bounce, near side" and call.evidence["frame"] == 60
    # Two bounces, each P(real) TOP and on its side (5 m from the net, sigma 0.1 m: 1.0). Below 0.90: a leaning.
    assert call.confidence == pytest.approx(TOP ** 2, abs=1e-6) and call.decision == "abstain"


def test_two_bounces_on_the_far_side_mean_near_wins():
    call = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(60, "floor", "far"))
    assert call.evidence["winner_if_called"] == "near"


def test_glass_between_the_bounces_does_not_change_it():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(45, "glass", "near"),
                      contact(70, "floor", "near"))
    assert call.evidence["end_reason"] == "double_bounce" and call.evidence["winner_if_called"] == "far"


def test_a_racket_hit_between_the_bounces_is_no_double_bounce():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(40, "racket", "near"),
                      contact(70, "floor", "far"))
    assert call.evidence.get("end_reason") != "double_bounce"
    assert call.evidence.get("no_call") and "one bounce on the far side" in call.reason


def test_a_bounce_before_the_serve_is_hit_does_not_count():
    call = outcome_of(contact(5, "floor", "near"), contact(20, "racket", "near"), contact(50, "floor", "far"))
    assert call.evidence.get("no_call") and "winner_if_called" not in call.evidence


def test_bounces_further_apart_than_the_limit_are_not_a_double_bounce():
    gap = v13.DOUBLE_BOUNCE_MAX_FRAMES + 1
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(30 + gap, "floor", "near"))
    assert call.evidence.get("no_call") and f"{gap} frames apart" in call.reason


def test_nothing_after_the_last_hit_is_no_call_without_a_leaning():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(50, "racket", "near"))
    assert call.decision == "abstain" and call.confidence == 0.0 and call.p == 0.0
    assert "winner_if_called" not in call.evidence
    assert call.reason == "no call: nothing seen after the near team's last hit"


def test_no_racket_hit_is_no_call():
    assert outcome_of(contact(30, "floor", "near")).reason == "no call: no racket hit seen"


def test_a_bounce_on_the_net_line_lowers_the_confidence():
    sure = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    unsure = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near", y=10.0),
                        contact(60, "floor", "near"))
    assert unsure.confidence == pytest.approx(sure.confidence * 0.5, rel=1e-3)    # on the net line: P(side) 0.5


def test_the_double_bounce_call_sits_on_the_second_bounce_only():
    log = revised(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    assert [e.frame for e in log.events if e.call("double_bounce")] == [60]
    assert log.events[2].call("double_bounce").evidence["calls_version"] == "1.3"


# ---- padel's rules, one rally each (FIP Regulations, revision 1 January 2017)


def test_the_hitters_own_glass_then_over_the_net_play_goes_on():
    call = outcome_of(contact(10, "racket", "near"), contact(20, "glass", "near"), contact(40, "floor", "far"))
    assert call.evidence.get("no_call") and "one bounce on the far side" in call.reason


def test_the_fence_after_a_bounce_play_goes_on():
    # Rule 12: the fence after the bounce is in play (versions 1.0 and 1.1 ended the point there).
    call = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(40, "mesh", "far"))
    assert call.evidence.get("no_call") and "one bounce on the far side" in call.reason
    after = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(40, "mesh", "far"),
                       contact(60, "floor", "far"))
    assert after.evidence["end_reason"] == "double_bounce" and after.evidence["winner_if_called"] == "near"


def test_the_net_then_the_hitters_own_floor_the_hitter_loses():
    call = outcome_of(contact(10, "racket", "near"), contact(20, "net", None), contact(30, "floor", "near"))
    assert call.evidence["winner_if_called"] == "far" and call.evidence["end_reason"] == "net"
    assert call.evidence["rule"] == "Into the net" and call.evidence["fip_rule"] == "13(j)"


def test_the_hitters_own_floor_without_the_net_the_hitter_loses():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "far"))
    assert call.evidence["winner_if_called"] == "near" and call.evidence["rule"] == "Fell on the hitter's side"
    # The hit (P(real) TOP, its team HIT_TEAM_P) and the bounce (TOP, on its side).
    assert call.confidence == pytest.approx(TOP * v13.HIT_TEAM_P * TOP, abs=1e-6)


def test_two_bounces_with_the_glass_between_are_a_double_bounce():
    call = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(40, "glass", "far"),
                      contact(70, "floor", "far"))
    assert call.evidence["end_reason"] == "double_bounce" and call.evidence["rule"] == "Double bounce, far side"


def test_a_hit_between_two_bounces_on_one_side_is_no_double_bounce():
    # The near team hits after its bounce, and the ball lands on its own side: 13(j), not a double bounce.
    call = outcome_of(contact(10, "racket", "far"), contact(30, "floor", "near"), contact(40, "racket", "near"),
                      contact(60, "floor", "near"))
    assert call.evidence["end_reason"] == "own_floor" and call.evidence["winner_if_called"] == "far"


def test_a_high_ball_at_the_net_hit_by_a_near_player_is_the_near_sides_hit():
    # The hit's pixel maps beyond the net (court y 12 m), but the hitter's side is the near player's (their feet):
    # the bounce on the near side after it is the near team's own floor.
    hit = contact(10, "racket", "near", slot="near_right", court_m=[5.0, 12.0])
    call = outcome_of(hit, contact(30, "floor", "near"))
    assert call.evidence["winner_if_called"] == "far" and call.evidence["last_hit"]["who"] == "near_right"


def test_the_other_sides_glass_before_its_floor_the_hitter_loses():
    call = outcome_of(contact(10, "racket", "near"), contact(30, "glass", "far"))
    assert call.evidence["winner_if_called"] == "far" and call.evidence["fip_rule"] == "13(e)"
    assert call.evidence["rule"] == "Hit their glass before bouncing"
    over_the_net = outcome_of(contact(10, "racket", "near"), contact(20, "net", None), contact(30, "mesh", "far"))
    assert over_the_net.evidence["fip_rule"] == "13(f)" and over_the_net.evidence["rule"] == "Hit their fence before bouncing"


def test_the_hitters_own_fence_the_hitter_loses():
    call = outcome_of(contact(10, "racket", "far"), contact(20, "mesh", "far"))
    assert call.evidence["winner_if_called"] == "near" and call.evidence["rule"] == "Hit their own fence"


def test_a_player_touched_loses_the_point_for_their_team():
    own = outcome_of(contact(10, "racket", "near"), contact(15, "player", "near"))
    other = outcome_of(contact(10, "racket", "near"), contact(25, "player", "far"))
    assert own.evidence["winner_if_called"] == "far" and own.evidence["fip_rule"] == "13(h)"
    assert other.evidence["winner_if_called"] == "near" and other.evidence["fip_rule"] == "13(i)"


def test_a_bounce_back_on_the_hitters_side_after_the_bounce_means_a_return_not_seen():
    # Near hits, far bounce, then near bounces twice: the far team returned it (not logged), and the near team
    # let it bounce twice.
    call = outcome_of(contact(10, "racket", "near"), contact(30, "floor", "far"), contact(60, "floor", "near"),
                      contact(80, "floor", "near"))
    assert call.evidence["end_reason"] == "double_bounce" and call.evidence["winner_if_called"] == "far"


def test_the_first_bounce_not_seen_names_the_missing_piece():
    call = outcome_of(contact(10, "racket", "near"), contact(20, "glass", "near"))
    assert call.reason == "no call: the ball's first bounce after the near team's last hit wasn't seen"


# ---- which contacts are real


def test_a_hit_the_balls_path_goes_straight_through_is_set_aside():
    contacts = (contact(10, "racket", "far"), contact(30, "floor", "near"), contact(40, "racket", "near"),
                contact(60, "floor", "near"))
    read = outcome_of(*contacts)
    assert read.evidence["end_reason"] == "own_floor"                 # the near hit read: its own floor
    straight = outcome_of(*contacts, candidates=[candidate(40, turn=1.0, before=30.0, after=27.0)])
    assert straight.evidence["end_reason"] == "double_bounce" and straight.evidence["winner_if_called"] == "far"
    assert straight.evidence["set_aside"][0]["frame"] == 40
    assert straight.evidence["set_aside"][0]["why"] == "the ball's path does not change there"
    # A kink, or a speed change by more than STRAIGHT_SPEED_RATIO, is a contact.
    for kept in (candidate(40, turn=7.0, before=30.0, after=30.0), candidate(40, turn=1.0, before=30.0, after=15.0)):
        assert outcome_of(*contacts, candidates=[kept]).evidence["end_reason"] == "own_floor"


def test_a_contact_at_the_pictures_top_edge_is_set_aside():
    call = outcome_of(contact(10, "racket", "far"), contact(30, "mesh", "far", px=(500.0, 20.0)))
    assert call.evidence.get("no_call") and call.evidence["set_aside"][0]["why"] == "at the picture's top edge"


def test_p_real_is_the_dev_table_and_never_decreases():
    values = [v13.p_real(p) for p in (0.0, 0.2, 0.26, 0.32, 0.4, 0.47, 0.99)]
    assert values == sorted(values) and values[0] == 0.143 and values[-1] == 0.8


def test_a_call_is_made_only_at_the_threshold():
    contacts = (contact(10, "racket", "far"), contact(30, "floor", "near"), contact(60, "floor", "near"))
    assert outcome_of(*contacts).decision == "abstain"                          # TOP ** 2 = 0.64 < 0.90
    assert outcome_of(*contacts, threshold=0.6).decision == "far"


# ---- the frozen logs


@pytest.mark.skipif(not DERIVED.exists(), reason="needs the derived contacts (not in git)")
def test_version_1_3_logs_differ_from_version_1_1_in_the_point_only():
    for path in sorted(FROZEN.glob("shot_*.json")):
        log = RallyLog.from_json(path.read_text())
        candidates = json.loads((DERIVED / path.name).read_text())["contacts"]
        old, new = (json.loads(v13.apply_calls(log, version, candidates).to_json()) for version in ("1.1", "1.3"))
        for d in (old, new):
            d["outcome"] = None
            for event in d["events"]:
                event["calls"] = [c for c in event["calls"] if c["kind"] != "double_bounce"]
        assert old == new, path.name


def test_the_committed_version_1_3_logs_are_the_frozen_logs_revised():
    folder = REPO / "results_v1_3" / "rallies"
    if not folder.exists() or not DERIVED.exists():
        pytest.skip("results_v1_3/rallies or the derived contacts not there")
    for path in sorted(FROZEN.glob("shot_*.json")):
        candidates = json.loads((DERIVED / path.name).read_text())["contacts"]
        log = v13.apply_calls(RallyLog.from_json(path.read_text()), "1.3", candidates)
        assert (folder / path.name).read_text() == log.to_json(), path.name


def test_versions_1_0_and_1_1_are_calls_v1_1s():
    for path in sorted(FROZEN.glob("shot_*.json"))[:5]:
        log = RallyLog.from_json(path.read_text())
        assert v13.apply_calls(log, "1.0") is log
        assert v13.apply_calls(log, "1.1").to_json() == v11.apply_calls_version(log, "1.1").to_json()
