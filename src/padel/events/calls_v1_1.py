"""Version 1.1 of the calls (session J, after the freeze): a rally log's calls revised, every other field kept.

Version 1.0 (the frozen pipeline, commit e89f7c5) judged a rally's contacts from its first racket hit and
stopped at the first contact its rules read as point-ending (padel.events.rally.rally_outcome). When racket
hits came after that contact, play had gone on, so the outcome was overruled to abstain at confidence 0.0
(padel.events.rally_builder.overrule_if_play_continues), but it kept the overruled winner as its leaning,
and nothing after that contact was ever judged. On eval that left every point call at "abstained 0.00".

Version 1.1 changes the calls only (span, events and their probabilities stay as the log has them):
- The point is judged on the contacts after the rally's last racket hit (anything before it was followed
  by play), with version 1.0's rules (padel.events.rally.judge), except that its double bounce is replaced
  by padel's: the side on which the ball bounces twice in a row, with no racket hit between the two bounces,
  loses the point. Glass, mesh and net contacts between the bounces do not change that. Bounces before the
  last hit never count, so neither does the server's own bounce before the serve.
- A double bounce's confidence is the product over its two bounces of P(the bounce is real) (the event's
  p) and P(it is on that side of the net) (from its in/out call's court point and sigma), as the pipeline
  multiplies independent probabilities elsewhere. It is called at the usual threshold (0.90).
- No evidence, no leaning: a point with no rule firing after the last hit, a serve check nobody saw and a
  call logged at confidence 0.00 become "no call" (abstain, confidence 0, p 0.5 for a two-answer call, no
  winner), with the reason. The page shows them as "no call", never as a leaning.
CALLS_VERSION = "1.0" gives the frozen logs back unchanged (padel.events.write_rallies, src/scripts/refresh_display.py).
"""

from __future__ import annotations

import copy
import math

from padel.events.decision import default_threshold, load_events_config
from padel.events.rally import RallyState, judge, opposite, outcome_call, update
from padel.events.rally_builder import RULE_TYPES
from padel.io.event_log import ABSTAIN, Call, Event, RallyLog

CALLS_VERSION = "1.1"
NET_Y_M = 10.0
# Two bounces in a row on one side count as a double bounce only this close together (frames at 29.97 fps,
# 2.5 s). Chosen on the dev labels (session J): the labelled point-ending pairs are 17 frames (dev 30), 32
# (dev 7, after the net), 64 (dev 50) and 68 (dev 80) apart; the long ones bounce off the back glass between
# the two bounces. Further apart, a racket hit and a bounce on the other side may have been missed between them.
DOUBLE_BOUNCE_MAX_FRAMES = 75
# The rule each version 1.0 end reason names on the page (padel.events.rally.judge).
RULE_NAMES = {"double_bounce": "double bounce", "wall_first": "wall before the floor",
              "mesh_dead": "mesh after a bounce", "net": "net, then the hitter's own side",
              "player_hit": "ball hit a player", "out_of_court": "left the court",
              "other": "hitter's own side or two hits"}


def apply_calls_version(log: RallyLog, version: str = CALLS_VERSION) -> RallyLog:
    """The log with its calls as `version` makes them: "1.0" returns it unchanged, "1.1" revises them."""
    if version == "1.0":
        return log
    if version != "1.1":
        raise ValueError(f"unknown calls version {version!r}")
    return revise_calls(log)


def side_probability(event: Event) -> float:
    """P(a floor contact is on its logged side of the net), from its in/out call's court y and sigma (m).

    1.0 when the contact has no in/out call to read it from (every logged floor contact has one)."""
    call = event.call("in_out")
    if call is None or "court_m" not in call.evidence or "sigma_m" not in call.evidence:
        return 1.0
    y, sigma = call.evidence["court_m"][1], max(call.evidence["sigma_m"][1], 1e-6)
    beyond_net = (NET_Y_M - y) if event.side == "near" else (y - NET_Y_M)
    return 0.5 * (1.0 + math.erf(beyond_net / (sigma * math.sqrt(2.0))))


def rule_contact(event: Event) -> dict:
    """A logged contact in the rules engine's form, with side_p (P(on its side)) for floor contacts."""
    x, y = event.position_px or (None, None)
    side_p = side_probability(event) if event.surface == "floor" else 1.0
    return {"frame": event.frame, "type": event.surface, "side": event.side, "p": event.p, "x": x, "y": y,
            "side_p": side_p}


def double_bounce_pair(after_hit: list[dict]) -> tuple[dict, dict] | None:
    """The first two floor contacts in a row (walls and net between them allowed) on one side, at most
    DOUBLE_BOUNCE_MAX_FRAMES apart; None if there is no such pair. Contacts come after the last hit, in order."""
    floors = [c for c in after_hit if c["type"] == "floor"]
    for first, second in zip(floors, floors[1:]):
        if first["side"] == second["side"] and second["frame"] - first["frame"] <= DOUBLE_BOUNCE_MAX_FRAMES:
            return first, second
    return None


def double_bounce_outcome(pair: tuple[dict, dict], threshold: float) -> Call:
    """The point call of a double bounce (padel's rule): the side it bounced on twice loses."""
    first, second = pair
    loser = first["side"]
    confidence = first["p"] * first["side_p"] * second["p"] * second["side_p"]
    evidence = {"frame": second["frame"], "end_reason": "double_bounce", "winner_if_called": opposite(loser),
                "contact_frames": [first["frame"], second["frame"]], "rule": f"double bounce, {loser} side",
                "calls_version": "1.1"}
    if second["x"] is not None:
        evidence["contact_px"] = [second["x"], second["y"]]
    reason = (f"bounces at frames {first['frame']} and {second['frame']} on the {loser} side with no racket hit "
              f"between: the {loser} side loses")
    decision = evidence["winner_if_called"] if confidence >= threshold else ABSTAIN
    return Call("rally_outcome", decision, confidence, confidence, evidence, reason)


def no_point_call(reason: str, n_contacts: int) -> Call:
    """A point call with no evidence: no winner, no leaning, the reason."""
    return Call("rally_outcome", ABSTAIN, 0.0, 0.0,
                {"no_call": True, "contacts": n_contacts, "calls_version": "1.1"}, f"no call: {reason}")


def why_no_rule(after_hit: list[dict]) -> str:
    """Why no rule decides the point from the contacts after the last hit, in a few words."""
    floors = [c for c in after_hit if c["type"] == "floor"]
    if not after_hit:
        return "nothing logged after the last hit"
    if not floors:
        return "no bounce after the last hit"
    if len(floors) == 1:
        return f"one bounce after the last hit ({floors[0]['side']} side)"
    return (f"no two bounces in a row on one side within {DOUBLE_BOUNCE_MAX_FRAMES} frames after the last hit "
            f"({', '.join(c['side'] for c in floors)})")


def point_call(contacts: list[dict], threshold: float, mesh_ends_point: bool) -> Call:
    """Version 1.1's point call from the typed contacts (rule form, in frame order); see the module docstring."""
    hits = [c for c in contacts if c["type"] == "racket"]
    if not hits:
        return no_point_call("no racket hit seen", len(contacts))
    after_hit = [c for c in contacts if c["frame"] > hits[-1]["frame"]]
    pair = double_bounce_pair(after_hit)
    state = RallyState()
    state.new_hit(hits[-1])
    for contact in after_hit:
        if pair and contact is pair[1]:
            return double_bounce_outcome(pair, threshold)
        verdict = judge(contact, state, mesh_ends_point)
        if verdict and verdict[1] != "double_bounce":      # version 1.0's double bounce is replaced by padel's
            call = outcome_call(verdict, contact, state.chain + [contact], threshold)
            call.evidence.update(rule=f"{RULE_NAMES.get(verdict[1], verdict[1])}, {contact['side']} side",
                                 calls_version="1.1")
            return call
        update(contact, state)
    return no_point_call(why_no_rule(after_hit), len(contacts))


def no_call_if_no_evidence(call: Call) -> Call:
    """A serve check nobody saw, or any call logged at confidence 0.00, as "no call" (p 0.5: no leaning)."""
    unseen = call.evidence.get("seen") is False          # padel.events.serve.not_seen_call
    if call.evidence.get("no_call") or call.decision != ABSTAIN or not (unseen or call.confidence == 0.0):
        return call
    return Call(call.kind, ABSTAIN, 0.5, 0.0, {**call.evidence, "no_call": True, "calls_version": "1.1"},
                f"no call: {call.reason}")


def revise_calls(log: RallyLog, threshold: float | None = None, mesh_ends_point: bool | None = None) -> RallyLog:
    """A copy of the log with version 1.1's calls: the point call (and its double-bounce call on the deciding
    bounce), and no-call for calls without evidence. Every other field is the log's own."""
    threshold = default_threshold() if threshold is None else threshold
    if mesh_ends_point is None:
        mesh_ends_point = load_events_config()["rules"]["mesh_after_bounce_ends_point"]
    revised = copy.deepcopy(log)
    contacts = [rule_contact(e) for e in revised.contacts() if e.surface in RULE_TYPES]
    revised.outcome = point_call(contacts, threshold, mesh_ends_point)
    for event in revised.events:
        event.calls = [no_call_if_no_evidence(c) for c in event.calls if c.kind != "double_bounce"]
    mark_double_bounce(revised.events, revised.outcome)
    return revised


def mark_double_bounce(events: list[Event], outcome: Call) -> None:
    """When a double bounce decides the point, restate it as a double_bounce call on the second bounce's
    floor contact (the first floor contact at that frame), as version 1.0 did on its deciding bounce."""
    if outcome.evidence.get("end_reason") != "double_bounce":
        return
    second = next((e for e in events if e.type == "contact" and e.surface == "floor"
                   and e.frame == outcome.evidence["frame"]), None)
    if second is not None:
        decision = "yes" if outcome.decision != ABSTAIN else ABSTAIN
        second.calls.append(Call("double_bounce", decision, outcome.p, outcome.confidence, dict(outcome.evidence),
                                 outcome.reason))
