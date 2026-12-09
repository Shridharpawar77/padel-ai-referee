"""Small pure parts of session E's scripts: player proxies, dev checks' answers, pooled reliability bins."""

import pytest

from conftest import load_script


def test_player_proxy_counts_two_players_per_half():
    proxies = load_script("player_proxies")
    players = {10: [{"slot": "near_left"}, {"slot": "near_right"}, {"slot": "far_left"}, {"slot": "far_right"}],
               11: [{"slot": "near_left"}, {"slot": "far_left"}, {"slot": "far_right"}]}
    counts = proxies.frame_counts(players, 10, 13)
    assert counts["frames"] == 3 and counts["two_per_half"] == 1 and counts["fewer_than_four"] == 2


def test_an_answer_resolves_to_the_reviewed_type():
    checks = load_script("dev_checks")
    assert checks.answered_type({"proposed": "floor", "verdict": "yes"}) == "floor"
    assert checks.answered_type({"proposed": "floor", "verdict": "not_contact"}) == "none"
    assert checks.answered_type({"proposed": "floor", "verdict": "glass"}) == "glass"


def test_reliability_bins_pool_by_calls():
    figures = load_script("call_figures")
    reliability = {"a": {"stored": [{"low": 0.5, "n": 1, "mean_confidence": 0.5, "share_right": 0.0}]},
                   "b": {"stored": [{"low": 0.5, "n": 3, "mean_confidence": 0.7, "share_right": 1.0}]}}
    (pooled,) = figures.pooled_bins(reliability, ("a", "b"), "stored")
    assert pooled["n"] == 4 and pooled["mean_confidence"] == pytest.approx(0.65)
    assert pooled["share_right"] == pytest.approx(0.75)
