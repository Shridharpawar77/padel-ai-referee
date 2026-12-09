"""The learned type step (padel.events.type_model) on synthetic candidates."""

import numpy as np

from padel.events.contact_model import FEATURE_NAMES
from padel.events.type_model import (apply_type_model, decide, f1_scores, feature_names, learned_classes,
                                     train_type_model, type_features)


def candidate(frame: int, pipeline_type: str, rng, glass_like: bool) -> dict:
    """A candidate whose motion says floor (a down-up flip near mid-court) or glass (an x flip by a wall)."""
    c = {name: 0.0 for name in FEATURE_NAMES}
    c.update(frame=frame, type=pipeline_type, speed_ratio=1.0, flight=None, notes=[],
             down_up_flip=not glass_like, x_flip=glass_like, upward_kick=False, interpolated=False,
             inside_box=False, at_feet=False, near_wall=glass_like, net_hit=False,
             wall_distance_m=float(rng.uniform(0.0, 0.4) if glass_like else rng.uniform(2.0, 4.0)),
             turn_deg=float(rng.normal(120 if glass_like else 60, 10)),
             ground_m=[float(rng.uniform(0.1, 0.5) if glass_like else rng.uniform(3, 7)), float(rng.uniform(2, 8))])
    return c


def world(n_rallies: int = 6, per_rally: int = 8):
    """Rallies of floor and glass contacts that the pipeline typed all "floor" (its rules miss the glass)."""
    rng = np.random.default_rng(0)
    rows, targets, groups = [], [], []
    for r in range(n_rallies):
        for k in range(per_rally):
            glass = k % 2 == 1
            rows.append(candidate(100 * r + k, "floor", rng, glass))
            targets.append("glass" if glass else "floor")
            groups.append(f"r{r}")
    return rows, targets, groups


def test_features_have_names():
    rows, _, _ = world(1, 2)
    assert len(type_features(rows[0])) == len(feature_names())


def test_a_type_under_five_examples_is_left_out():
    assert learned_classes(["floor"] * 5 + ["net"] * 4 + ["glass"] * 6) == ["floor", "glass"]


def test_the_decision_rule_needs_the_gain_and_no_floor_loss():
    assert decide({"macro_f1": 0.50, "floor_f1": 0.8}, {"macro_f1": 0.55, "floor_f1": 0.8})
    assert not decide({"macro_f1": 0.50, "floor_f1": 0.8}, {"macro_f1": 0.54, "floor_f1": 0.9})
    assert not decide({"macro_f1": 0.50, "floor_f1": 0.8}, {"macro_f1": 0.70, "floor_f1": 0.79})


def test_f1_is_over_the_scored_types_present_in_the_labels():
    scores = f1_scores(["floor", "floor", "glass"], ["floor", "floor", "floor"])
    assert scores["types_scored"] == ["floor", "glass"] and scores["floor_f1"] == 0.8 and scores["macro_f1"] == 0.4


def test_learned_step_beats_rules_that_miss_a_type_and_is_used():
    rows, targets, groups = world()
    model = train_type_model(rows, targets, groups)
    assert model["cv"]["rallies"] == 6 and model["cv"]["learned"]["macro_f1"] > model["cv"]["rules"]["macro_f1"]
    assert model["used"]
    fresh, truth, _ = world(1, 6)
    assert apply_type_model(model, fresh) == 3
    assert [c["type"] for c in fresh] == truth
    assert fresh[1]["type_source"] == "learned" and fresh[1]["type_before_learned"]["type"] == "floor"


def test_unused_or_retyped_contacts_are_left_alone():
    rows, targets, groups = world()
    model = train_type_model(rows, targets, groups)
    fresh, _, _ = world(1, 2)
    assert apply_type_model(dict(model, used=False), fresh) == 0
    fresh[1]["physical_rule"] = {"rule": "one bounce"}
    assert apply_type_model(model, fresh) == 0 and fresh[1]["type"] == "floor"


def test_a_left_out_surface_keeps_its_rule_but_other_may_be_typed():
    rows, targets, groups = world()
    model = train_type_model(rows, targets, groups)
    fresh, truth, _ = world(1, 2)
    fresh[0]["type"], fresh[1]["type"] = "net", "other"        # net has no dev examples; "other" is not a surface
    apply_type_model(model, fresh)
    assert fresh[0]["type"] == "net" and fresh[1]["type"] == truth[1]


def test_one_type_only_is_not_fitted():
    rows, _, groups = world(2, 6)
    model = train_type_model(rows, ["floor"] * len(rows), groups)
    assert not model["used"] and "weights" not in model
