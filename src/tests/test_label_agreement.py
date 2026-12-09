"""Two review passes compared (padel.evaluation.label_agreement, src/scripts/label_agreement.py) on synthetic
answers."""

import pytest

from conftest import load_script
from padel.evaluation import label_agreement as la

PROPOSED = {"0": "floor", "1": "racket", "2": "glass", "3": "floor"}


def rally(contacts, start=100, end=400, winner="near", serve=True, added=()):
    return {"status": "done", "contacts": contacts, "added": list(added), "start_frame": start, "end_frame": end,
            "winner": winner, "end_reason": "net", "serve": {"hit_frame": start} if serve else None}


def test_answers_resolve_to_classes():
    assert la.answer_class({"verdict": "yes"}, "floor") == "floor"
    assert la.answer_class({"verdict": "not_contact"}, "floor") == "none"
    assert la.answer_class({"verdict": "other"}, "floor") == "other"


def test_kappa_is_one_for_perfect_agreement_and_zero_at_chance():
    assert la.cohen_kappa([("a", "a"), ("b", "b")]) == 1.0
    assert la.cohen_kappa([("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")]) == pytest.approx(0.0)


def test_the_rule_change_is_counted_apart_and_in_out_compared_on_floors():
    first = {"rally:7": rally({"0": {"verdict": "yes", "in_out": "in"}, "1": {"verdict": "yes"},
                               "2": {"verdict": "other"}, "3": {"verdict": "floor", "in_out": "out"}}, added=[{"frame": 200}])}
    second = {"rally:7": rally({"0": {"verdict": "floor", "in_out": "in"}, "1": {"verdict": "yes"},
                                "2": {"verdict": "not_contact"}, "3": {"verdict": "yes", "in_out": "in"}},
                               end=410, winner="far", added=[{"frame": 202}])}
    proposals = {"pool": {"7": {"contacts": [{"id": int(i), "type": t} for i, t in PROPOSED.items()]}}}
    result = load_script("label_agreement").compare(first, second, proposals)
    assert result["contacts_with_rule_change"]["n"] == 4 and result["contacts_with_rule_change"]["raw"] == 0.75
    assert result["rule_change_count"] == 1 and result["contacts_without_rule_change"]["raw"] == 1.0
    assert result["in_out_on_floor_in_both"] == {"n": 2, "raw": 0.5, "kappa": 0.0}
    assert result["rally"]["end_frame"]["largest"] == 10 and result["rally"]["winner"]["same"] == 0
    assert result["added"] == {"first": 1, "second": 1, "matched": 1}
