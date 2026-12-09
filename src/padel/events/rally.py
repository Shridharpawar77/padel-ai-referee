"""Who won the rally, from its ordered ball contacts (padel rules as the brief states them).

A contact is a dict with `frame`, `type` (floor, glass, mesh, net, racket,
player, other), `side` (near, far; None for net) and optionally `p`, the
probability that the contact was detected correctly (1.0 for hand labels).

Rules, applied contact by contact after each racket hit:
- The first contact on the other side must be the floor; anything else
  (glass, mesh, a player...) loses the point for the hitter ("wall_first").
- A second floor contact on the receiving side with no hit between is a
  double bounce: the hitter wins. Glass between the bounces does not reset it.
- After a legal bounce, glass keeps the ball live; the metal mesh makes it
  dead and the hitter wins (the brief; FIP lets play go on, see
  MESH_AFTER_BOUNCE_ENDS_POINT in src/configs/events.yaml).
- The ball landing back on the hitter's own floor before crossing loses the
  point for the hitter ("net" if it touched the net).
- A ball that hits a player's body loses the point for that player's side.
- The same side hitting twice in a row loses the point for that side.
Contacts before the first racket hit (a rally joined mid-way) are skipped:
without the hitter, nothing can be judged.

Confidence: the product of `p` over the contacts the decision rests on
(from the last hit to the deciding contact), since all of them must be right.
"""

from __future__ import annotations

from padel.events.decision import load_events_config
from padel.io.event_log import ABSTAIN, Call

DEFAULT_P = 1.0


def opposite(side: str) -> str:
    """near <-> far."""
    return "far" if side == "near" else "near"


class RallyState:
    """What the rules need to remember between contacts."""

    def __init__(self):
        self.hitter: str | None = None     # side of the last racket hit
        self.bounces = 0                   # floor contacts on the receiving side since that hit
        self.chain: list[dict] = []        # contacts since that hit, the hit included

    def new_hit(self, contact: dict) -> None:
        """A racket contact by the receiving side starts a new shot."""
        self.hitter, self.bounces, self.chain = contact["side"], 0, [contact]


def judge(contact: dict, state: RallyState, mesh_ends_point: bool) -> tuple[str, str, str] | None:
    """(winner side, end_reason, explanation) if this contact ends the point, else None."""
    kind, side, hitter = contact["type"], contact.get("side"), state.hitter
    if kind == "player":
        return opposite(side), "player_hit", f"ball hit a {side} player"
    if hitter is None or kind == "net":
        return None
    if kind == "racket":
        return (opposite(side), "other", f"{side} hit the ball twice in a row") if side == hitter else None
    receiving = side != hitter
    if kind == "floor":
        if receiving and state.bounces == 1:
            return hitter, "double_bounce", f"second bounce on the {side} side"
        if not receiving and state.bounces == 0:
            crossed_net = any(c["type"] == "net" for c in state.chain)
            return side_loses(hitter, "net" if crossed_net else "other", "ball fell on the hitter's own side")
        return None
    if receiving and state.bounces == 0:
        return side_loses(hitter, "wall_first", f"{kind} on the {side} side before the floor")
    if kind == "mesh" and mesh_ends_point:
        if receiving:
            return hitter, "mesh_dead", "mesh after a legal bounce: dead ball (brief rule)"
        return side_loses(hitter, "other", "own mesh: dead ball (brief rule)")
    if kind == "other" and receiving:
        return hitter, "out_of_court", "left play after a legal bounce"
    return None


def side_loses(side: str, reason: str, explanation: str) -> tuple[str, str, str]:
    """The point goes to the other side."""
    return opposite(side), reason, explanation


def update(contact: dict, state: RallyState) -> None:
    """Move the state on after a contact that did not end the point."""
    if contact["type"] == "racket":
        state.new_hit(contact)
        return
    if state.hitter is None:
        return
    state.chain.append(contact)
    if contact["type"] == "floor" and contact["side"] != state.hitter:
        state.bounces += 1


def rally_outcome(contacts: list[dict], threshold: float, mesh_ends_point: bool | None = None) -> Call:
    """The point's winner as a call: decision near or far (or abstain), with the end reason.

    p and confidence are both the probability that the stated winner is
    right; a wrong contact chain says nothing about the other side winning.
    """
    if mesh_ends_point is None:
        mesh_ends_point = load_events_config()["rules"]["mesh_after_bounce_ends_point"]
    state = RallyState()
    for contact in sorted(contacts, key=lambda c: c["frame"]):
        verdict = judge(contact, state, mesh_ends_point)
        if verdict:
            evidence_contacts = state.chain + [contact]
            return outcome_call(verdict, contact, evidence_contacts, threshold)
        update(contact, state)
    return Call("rally_outcome", ABSTAIN, 0.0, 0.0, {"contacts": len(contacts)}, "no contact decides the point")


def outcome_call(verdict: tuple[str, str, str], deciding: dict, evidence_contacts: list[dict],
                 threshold: float) -> Call:
    """Wrap a verdict with its confidence and evidence, abstaining below the threshold."""
    winner, end_reason, explanation = verdict
    confidence = 1.0
    for contact in {id(c): c for c in evidence_contacts}.values():
        confidence *= contact.get("p", DEFAULT_P)
    evidence = {"frame": deciding["frame"], "end_reason": end_reason, "winner_if_called": winner,
                "contact_frames": sorted({c["frame"] for c in evidence_contacts})}
    for key in ("x", "y"):
        if deciding.get(key) is not None:
            evidence.setdefault("contact_px", []).append(deciding[key])
    decision = winner if confidence >= threshold else ABSTAIN
    return Call("rally_outcome", decision, confidence, confidence, evidence, explanation)
