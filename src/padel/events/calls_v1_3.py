"""Version 1.3 of the point call (session S): padel's rules as a referee reads them, on the contacts that are real.

Only the point call changes. Every other call (in/out, serve, the no-calls without evidence) is version 1.1's
(padel.events.calls_v1_1.revise_calls, unchanged), and every event, frame and probability is the log's own.

The rules are FIP's Regulations of the Padel Game (revision 1 January 2017), as the LTA publishes them. After team S
hits the ball (T is the other team):
1. The ball must first touch the floor on T's side. Its first contact decides:
   - S's own floor (it never reached the net, or it hit the net and fell back): S loses, 13(j).
   - S's own fence: S loses, 13(j). S's own glass: allowed ("hitting it off the walls of their court", 13(e)).
   - T's glass or fence before T's floor: S loses, 13(e) (after the net, 13(f)).
   - A player before the floor: that player's team loses, 13(h) for S's player, 13(i) for T's.
2. After its first bounce on T's side, T must hit it before it touches T's floor again: a second floor contact on
   T's side with no hit between loses the point for T, 13(b). Glass and fence between are allowed: the ball stays in
   play when, after its bounce, it hits the walls or the metal fence, rule 12. (Version 1.0 and 1.1 ended the point
   at the fence after a bounce, the brief's simplification in src/configs/events.yaml; padel's rule 12 does not.)
   A floor contact on S's side after that bounce means T returned the ball with a hit the log does not have
   ("the ball will be hit alternately by each pair", rule 12): the rules read on with T as the hitters.
3. The first rule that fires after the rally's last real racket hit decides the point (as in version 1.1).
Not read in this version: a ball stuck in the fence after the bounce (15(a)) and a ball that leaves the court after
the bounce (13(c)); LIMITATIONS.md says so.

Which contacts are real (measurement rules, each measured on the 5 labelled dev rallies, docs/decisions.md, session S):
- Something touched the ball only where its image path changes. A logged contact where the path turns by at most
  STRAIGHT_TURN_DEG and the speed changes by less than STRAIGHT_SPEED_RATIO is the ball passing a player or a wall
  in the picture, not a contact.
- A contact within TOP_EDGE_PX of the picture's top is the top of a lob at the picture's edge: its wall point is a
  guess, so it is not read.
- Who hit and where it landed are the log's own: the hitter's team is the side their feet stand on (the player's
  court slot), a floor contact's side is its court point's. Both were right on every matched dev contact.

Confidence: the product, over the contacts the deciding rule reads, of P(the contact is real) (the contact
finder's p, calibrated on dev: P_REAL_STEPS) and P(its side, or its hitter's team, is right) (a floor's from its
court point and sigma, as version 1.1; a hit's or a player's HIT_TEAM_P). Called at the usual 0.90.
"""

from __future__ import annotations

import copy

from padel.events.calls_v1_1 import DOUBLE_BOUNCE_MAX_FRAMES, apply_calls_version, mark_double_bounce, revise_calls
from padel.events.calls_v1_1 import side_probability
from padel.events.decision import default_threshold
from padel.events.rally import opposite
from padel.events.rally_builder import RULE_TYPES
from padel.io.event_log import ABSTAIN, Call, Event, RallyLog

CALLS_VERSION = "1.3"
VERSIONS = ("1.0", "1.1", "1.3")
# The version the page and the app use (session S's default decision, docs/decisions.md).
DEFAULT_CALLS_VERSION = "1.1"

# A contact the ball's image path goes straight through (dev, session S: the 10 logged contacts with a turn of at
# most 6 degrees and a speed ratio within [2/3, 3/2] have no labelled contact within 2 frames; the labelled contacts
# with so small a turn all change speed by a factor of 2 or more).
STRAIGHT_TURN_DEG = 6.0
STRAIGHT_SPEED_RATIO = 1.5
# The picture's top band, in source pixels of a 1080-px frame (dev: the 3 logged contacts within 60 px of the top
# have no label; the highest labelled contact is at 146 px). Assumes 1080-px broadcast, as both matches are.
TOP_EDGE_PX = 60.0
# P(real) from the contact finder's p: the share of logged contacts (read by these rules) within 2 frames of a
# labelled contact of the same kind, on the 5 labelled dev rallies, non-decreasing in p, each step at least 5
# contacts. (p below, P(real)); the last step has no upper bound.
P_REAL_STEPS = ((0.258, 0.143), (0.311, 0.200), (0.358, 0.333), (0.461, 0.500), (float("inf"), 0.800))
# P(a hit's or a player's team is right): 13 of 13 logged hits matched to labelled hits on dev had the right team;
# the rule of succession, (13 + 1) / (13 + 2), since 13 of 13 cannot show an error rate below about 1 in 14.
HIT_TEAM_P = 14 / 15
# The page's words for each rule (with the side where it names one), and FIP's rule numbers.
RULE_WORDS = {"own_floor": "Fell on the hitter's side", "net": "Into the net", "own_fence": "Hit their own fence",
              "wall_first": "Hit their {wall} before bouncing", "player_hit": "Hit a player",
              "double_bounce": "Double bounce, {side} side"}
FIP_RULES = {"own_floor": "13(j)", "net": "13(j)", "own_fence": "13(j)", "wall_first": "13(e)",
             "wall_first_net": "13(f)", "player_own": "13(h)", "player_other": "13(i)", "double_bounce": "13(b)"}


def apply_calls(log: RallyLog, version: str, contacts: list[dict] | None = None) -> RallyLog:
    """The log with its calls as `version` makes them. "1.0" and "1.1" are padel.events.calls_v1_1's; "1.3" needs
    the shot's contact candidates (data/derived/events/contacts/shot_NNN.json's "contacts") for the path test."""
    if version != CALLS_VERSION:
        return apply_calls_version(log, version)
    if contacts is None:
        raise ValueError("calls version 1.3 needs the shot's contact candidates")
    return revise_point(revise_calls(log), contacts)


def revise_point(log: RallyLog, candidates: list[dict], threshold: float | None = None) -> RallyLog:
    """A copy of a version 1.1 log with version 1.3's point call (and its double-bounce call on the deciding
    bounce); every other field is the log's own."""
    threshold = default_threshold() if threshold is None else threshold
    revised = copy.deepcopy(log)
    by_frame = {c["frame"]: c for c in candidates}
    contacts = [read_contact(e, by_frame.get(e.frame)) for e in revised.contacts() if e.surface in RULE_TYPES]
    revised.outcome = point_call(contacts, threshold)
    for event in revised.events:
        event.calls = [c for c in event.calls if c.kind != "double_bounce"]
    mark_double_bounce(revised.events, revised.outcome)
    return revised


def p_real(p: float) -> float:
    """P(the contact is real) from the contact finder's p (P_REAL_STEPS)."""
    return next(value for below, value in P_REAL_STEPS if p < below)


def not_real(event: Event, candidate: dict | None) -> str | None:
    """Why a logged contact is not read (a measurement rule above), or None when it is read."""
    if event.position_px and event.position_px[1] < TOP_EDGE_PX:
        return "at the picture's top edge"
    if candidate is None:
        return None
    ratio = candidate["speed_after_px"] / max(candidate["speed_before_px"], 1e-6)
    if candidate["turn_deg"] <= STRAIGHT_TURN_DEG and 1 / STRAIGHT_SPEED_RATIO <= ratio <= STRAIGHT_SPEED_RATIO:
        return "the ball's path does not change there"
    return None


def read_contact(event: Event, candidate: dict | None) -> dict:
    """A logged contact as the rules read it: kind, side, who, P(real), P(side or team right), and why it is set
    aside if it is."""
    side_p = side_probability(event) if event.surface == "floor" else \
        HIT_TEAM_P if event.surface in ("racket", "player") else 1.0
    return {"frame": event.frame, "kind": event.surface, "side": event.side, "who": event.player_slot,
            "p": event.p, "p_real": p_real(event.p), "p_side": side_p, "set_aside": not_real(event, candidate),
            "px": event.position_px}


def point_call(contacts: list[dict], threshold: float) -> Call:
    """Version 1.3's point call from the logged contacts as read_contact reads them, in frame order."""
    read = [c for c in contacts if c["set_aside"] is None]
    hits = [c for c in read if c["kind"] == "racket"]
    if not hits:
        return no_point_call("no racket hit seen", contacts, None)
    last = hits[-1]
    found, missing = first_rule(last, [c for c in read if c["frame"] > last["frame"]])
    if found is None:
        return no_point_call(missing, contacts, last)
    return verdict_call(found, contacts, last, threshold)


def first_rule(hit: dict, after: list[dict]) -> tuple[dict | None, str]:
    """(the first rule that fires after the hit, or None; and if none, which piece was not seen), rules 1 and 2 of
    the module docstring, contact by contact."""
    bounce, net, hitter = None, False, hit["side"]
    for c in after:
        if c["kind"] == "player":        # 13(h) for the hitting team's own player, 13(i) for the other's
            rule = "player_own" if c["side"] == hitter else "player_other"
            return verdict("player_hit", c["side"], [c], rule), ""
        if c["kind"] == "net":
            net = True
            continue
        if bounce is None:
            found = before_bounce(c, hit, net)
            if found == "bounce":
                bounce = c
            elif found is not None:
                return found, ""
            continue
        if c["kind"] == "floor" and c["side"] == hitter:
            # After its bounce on the receiving side, the ball on the hitter's floor means the receiving team
            # returned it (a hit not seen): read on with them as the hitters and this as the first bounce.
            hitter, bounce = opposite(hitter), c
            continue
        found, stop = after_bounce(c, bounce, opposite(hitter))
        if found is not None or stop:
            return found, stop
    return None, what_was_not_seen(hitter, after, bounce)


def before_bounce(c: dict, hit: dict, net: bool) -> dict | str | None:
    """Rule 1, for a contact before the ball's first bounce on the other side: a verdict, "bounce" for that first
    bounce, or None when play goes on (the hitter's own glass)."""
    own = c["side"] == hit["side"]
    if c["kind"] == "floor":            # 13(j): the hitter's own floor (after the net: into the net)
        return verdict("net" if net else "own_floor", hit["side"], [hit, c], "own_floor") if own else "bounce"
    if c["kind"] == "glass" and own:    # 13(e): "hitting it off the walls of their court" is allowed
        return None
    if c["kind"] == "mesh" and own:     # 13(j): the hitter's own fence
        return verdict("own_fence", hit["side"], [hit, c], "own_fence")
    # 13(e), or 13(f) after the net: the other side's glass or fence before its floor
    return verdict("wall_first", hit["side"], [hit, c], "wall_first_net" if net else "wall_first",
                   wall="glass" if c["kind"] == "glass" else "fence")


def after_bounce(c: dict, bounce: dict, receiver: str) -> tuple[dict | None, str]:
    """Rule 2, for a contact (not on the hitter's floor) after the first bounce on the receiver's side: (a verdict
    or None, and a reason to stop reading with no call, or "")."""
    if c["kind"] != "floor":             # rule 12: walls and fence after the bounce are in play
        return None, ""
    if c["frame"] - bounce["frame"] > DOUBLE_BOUNCE_MAX_FRAMES:
        return None, (f"two bounces on the {receiver} side {c['frame'] - bounce['frame']} frames apart: a hit "
                      f"between may have been missed")
    return verdict("double_bounce", receiver, [bounce, c], "double_bounce", side=receiver), ""     # 13(b)


def what_was_not_seen(hitter: str, after: list[dict], bounce: dict | None) -> str:
    """The missing piece when no rule fires, in a few words (hitter: the side of the last hit, seen or implied)."""
    team, other = f"the {hitter} team", opposite(hitter)
    if not after:
        return f"nothing seen after {team}'s last hit"
    if bounce is None:
        return f"the ball's first bounce after {team}'s last hit wasn't seen"
    return f"one bounce on the {other} side; the {other} team's return or a second bounce wasn't seen"


def verdict(rule: str, loser: str, chain: list[dict], fip: str, **words: str) -> dict:
    """A rule that fired: which, the side that loses, the contacts it reads (the deciding one last)."""
    return {"rule": rule, "loser": loser, "chain": chain, "fip": FIP_RULES[fip],
            "words": RULE_WORDS[rule].format(**words)}


def verdict_call(v: dict, contacts: list[dict], last: dict, threshold: float) -> Call:
    """The point call of a verdict: its confidence is the product over its contacts of P(real) and P(side)."""
    confidence = 1.0
    for c in v["chain"]:
        confidence *= c["p_real"] * c["p_side"]
    deciding = v["chain"][-1]
    evidence = {"frame": deciding["frame"], "end_reason": v["rule"], "winner_if_called": opposite(v["loser"]),
                "contact_frames": [c["frame"] for c in v["chain"]], "rule": v["words"], "fip_rule": v["fip"],
                "calls_version": CALLS_VERSION, "chain": [chain_entry(c) for c in v["chain"]],
                **context(contacts, last)}
    if deciding["px"]:
        evidence["contact_px"] = list(deciding["px"])
    reason = f"{v['words']} at frame {deciding['frame']} ({v['fip']}): the {v['loser']} side loses"
    decision = evidence["winner_if_called"] if confidence >= threshold else ABSTAIN
    return Call("rally_outcome", decision, confidence, confidence, evidence, reason)


def no_point_call(missing: str, contacts: list[dict], last: dict | None) -> Call:
    """A point call no rule could make from what was seen: no winner, no leaning, the missing piece."""
    evidence = {"no_call": True, "contacts": len(contacts), "calls_version": CALLS_VERSION,
                **context(contacts, last)}
    return Call("rally_outcome", ABSTAIN, 0.0, 0.0, evidence, f"no call: {missing}")


def context(contacts: list[dict], last: dict | None) -> dict:
    """The last real hit and the contacts after it that were set aside, with why (for the page's chain)."""
    after = [c for c in contacts if last is None or c["frame"] > last["frame"]]
    return {"last_hit": None if last is None else chain_entry(last),
            "set_aside": [{"frame": c["frame"], "kind": c["kind"], "side": c["side"], "who": c["who"],
                           "why": c["set_aside"]} for c in after if c["set_aside"]]}


def chain_entry(c: dict) -> dict:
    """A contact the call reads, as the evidence lists it."""
    return {"frame": c["frame"], "kind": c["kind"], "side": c["side"], "who": c["who"], "p": c["p"],
            "p_real": c["p_real"], "p_side": round(c["p_side"], 4)}
