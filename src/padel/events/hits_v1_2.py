"""Pipeline version 1.2 (session L, a fix after the freeze): racket hits checked by padel's logic.

Version 1.2 changes only how contacts are typed, between the type stage (padel.events.shot_contacts) and the
rally builder; everything after it (the rally structure, calls version 1.1) runs unchanged.
- Padel's logic: a team never hits the ball twice in a row. After a racket hit, the next racket hit belongs to
  the other team (the other end of the court), unless the point ended between them. So of two consecutive racket
  hits by the same end, at most PAIR_MAX_FRAMES apart, with no contact on the other half between them, one is
  not a hit: the weaker one, by its evidence, is retyped.
- The evidence: the ball's height at the contact (the flight's 3D point where the type stage used the flight,
  else the ball's pixel lifted onto the vertical plane through the hitter's feet, as the serve's waist check
  does), the distance from the ball to the nearest wrist (the type stage's wrist_reach, in box heights), and the
  contact's P(real). At floor height (FLOOR_HEIGHT_M) it is a floor bounce; with no wrist within REACH_BOX it is
  "other" (hidden as untyped); when neither says anything, the one with the lower P(real) becomes "other".
- Physics on its own: a racket hit at floor height with no wrist within REACH_BOX is a floor bounce, pair or not.

PIPELINE_VERSION "1.1" (the default) leaves the contacts as the type stage wrote them, so the builder gives
docs/outputs/v1_1/rallies/ (src/scripts/calls_versions.py --check, src/tests/test_hits_v1_2.py). Version 1.2 failed
its dev check (docs/hits_check_dev.md): it is not scored and not on the page.

ASSUMPTION (LIMITATIONS.md): the lifted height assumes the ball is level with the hitter's feet along the court
(one camera); a ball 0.5 m in front of or behind them moves it by 0.1 to 0.2 m.
"""

from __future__ import annotations

import copy

from padel.events import serve_calls as sc
from padel.events.contact_type import side_of_y
from padel.io.derived import nearest_sample

PIPELINE_VERSION = "1.1"
VERSIONS = ("1.1", "1.2")
# Floor height: a ball whose centre is this low is touching the floor or about to (radius 3.3 cm, plus the lift's
# error, CAMERA_LIFT_SIGMA_M = 0.15 m). The dev hits go down to 0.20 m (dev 80, 24816: a labelled low pick-up).
FLOOR_HEIGHT_M = 0.15
# A racket meets the ball 0.2 to 0.5 m from the wrist, about 0.3 of a body (RACKET_REACH = 0.35 in the type stage,
# which also types far players by their box). On dev the labelled hits reach 0.07 to 0.41 box heights but one
# (dev 30, 8894: 0.55); the hits with no label 0.39 to 0.81. 0.6 keeps every labelled dev hit.
REACH_BOX = 0.6
# Two hits further apart than this are not "in a row": a point can end and a new one start (dev 30's second serve
# came 7.3 s after the first).
PAIR_MAX_FRAMES = 90
# With no evidence against either hit of a pair, the one with the lower P(real) is retyped only if it is lower by
# this much. First 0 (always retype): on dev it retyped two labelled hits on a P(real) difference of 0.0002
# (dev 80, 24816 against 24848) and 0.16 (dev 30, 8894 against the second serve 8819). The one try allowed: 0.2.
P_MARGIN = 0.2


def contact_height(c: dict, players: list[dict], camera) -> float | None:
    """The ball's height (m) at a contact: the flight's 3D point where used, else lifted onto the hitter's plane."""
    if c.get("type_source") == "flight" and c.get("point_m") is not None:
        return float(c["point_m"][2])
    return sc.hit_height(c, sc.player_in_slot(players, c.get("player_slot")), camera)


def out_of_reach(c: dict) -> bool:
    """No confident wrist within REACH_BOX box heights of the ball (or no wrist at all)."""
    return c.get("wrist_reach") is None or c["wrist_reach"] > REACH_BOX


def evidence_type(c: dict, height: float | None) -> str | None:
    """What a racket hit's own evidence says it is instead: "floor", "other", or None (nothing against it)."""
    if height is not None and height <= FLOOR_HEIGHT_M:
        return "floor"
    return "other" if out_of_reach(c) else None


def retype(c: dict, new_type: str, why: str) -> None:
    """Retype a contact in place, keeping what it was; a floor contact's side comes from its floor point."""
    c["v1_2"] = {"was": c["type"], "was_slot": c.get("player_slot"), "why": why}
    c["type"] = new_type
    c["type_source"] = "v1.2"
    if new_type != "racket":
        c["player_slot"] = None
    if new_type == "floor" and c.get("ground_m"):
        c["side"] = side_of_y(c["ground_m"][1])


def is_hit(c: dict) -> bool:
    """A racket hit the type stage kept (not a merged frame of another, padel.events.physical_rules)."""
    return c["type"] == "racket" and not c.get("physical_rule")


def same_end_pairs(contacts: list[dict]) -> list[tuple[dict, dict]]:
    """Consecutive kept racket hits by the same end, at most PAIR_MAX_FRAMES apart, no contact between them on
    the other half (a contact with the other end's side)."""
    hits = [k for k, c in enumerate(contacts) if is_hit(c)]
    pairs = []
    for a, b in zip(hits, hits[1:]):
        first, second, end = contacts[a], contacts[b], contacts[a]["side"]
        between = [c for c in contacts[a + 1:b] if not c.get("physical_rule")]
        if second["side"] == end and second["frame"] - first["frame"] <= PAIR_MAX_FRAMES \
                and not any(c.get("side") and c["side"] != end for c in between):
            pairs.append((first, second))
    return pairs


def weaker(a: dict, b: dict, height_of) -> tuple[dict, str] | None:
    """The weaker hit of a pair and what to retype it to: the one with evidence against it (both: the lower
    P(real)); with none against either, the lower P(real), to "other", if it is lower by P_MARGIN; else None."""
    said = {id(c): evidence_type(c, height_of(c)) for c in (a, b)}
    against = [c for c in (a, b) if said[id(c)]]
    if not against and abs(a["p"] - b["p"]) < P_MARGIN:
        return None
    loser = min(against or [a, b], key=lambda c: c["p"])
    return loser, said[id(loser)] or "other"


def apply_v1_2(contacts: list[dict], players_by_frame: dict, cameras) -> tuple[list[dict], list[dict]]:
    """Version 1.2's contacts (a copy, in frame order) and the list of retypes ({frame, was, now, why}).
    cameras: (frames, cameras) as padel.io.derived.load_cameras gives them."""
    out = copy.deepcopy(sorted(contacts, key=lambda c: c["frame"]))
    height_of = lambda c: contact_height(c, players_by_frame.get(c["frame"], []),  # noqa: E731 (used twice)
                                         nearest_sample(c["frame"], *cameras))
    for c in out:
        if is_hit(c) and evidence_type(c, height_of(c)) == "floor" and out_of_reach(c):
            retype(c, "floor", "at floor height, no wrist within reach")
    for a, b in same_end_pairs(out):
        choice = weaker(a, b, height_of) if is_hit(a) and is_hit(b) else None   # a pair may share a retyped hit
        if choice is not None:
            retype(choice[0], choice[1], f"second racket hit in a row by the {a['side']} team")
    return out, [{"frame": c["frame"], "was": c["v1_2"]["was"], "now": c["type"], "why": c["v1_2"]["why"]}
                 for c in out if "v1_2" in c]


def contacts_for(version: str, contacts: list[dict], players_by_frame: dict, cameras) -> list[dict]:
    """The contacts the rally builder reads under a pipeline version: "1.1" as written, "1.2" retyped."""
    if version not in VERSIONS:
        raise ValueError(f"unknown pipeline version {version!r}")
    return contacts if version == "1.1" else apply_v1_2(contacts, players_by_frame, cameras)[0]
