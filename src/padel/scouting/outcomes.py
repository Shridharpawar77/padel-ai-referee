"""Outcomes: winners and errors per player, and points won by court side, from rallies.

Rallies are in the docs/labels/SCHEMA.md rally format (hand labels, or predicted
logs converted by rally_from_log). Who gets the credit:
- double_bounce, mesh_dead, out_of_court: a winner for the last hitter;
- wall_first, net: an error by the last hitter;
- double_fault: an error by the server.
Forced vs unforced errors are a judgement about the shot before; we do not
compute them (report.py flags them unreliable).
"""

from __future__ import annotations

from collections import Counter
from typing import Callable

from padel.io.event_log import ABSTAIN, RallyLog

WINNER_REASONS = ("double_bounce", "mesh_dead", "out_of_court")
ERROR_REASONS = ("wall_first", "net")
SLOTS = ("near_left", "near_right", "far_left", "far_right")

# (shot_id, slot) -> who that is; the identity function by default.
PlayerOf = Callable[[int, str], str]


def last_hitter(rally: dict) -> str | None:
    """Slot of the last racket contact with a known player, if any."""
    hits = [c for c in rally["contacts"] if c["type"] == "racket" and c.get("player_slot") in SLOTS]
    return hits[-1]["player_slot"] if hits else None


def credited_player(rally: dict) -> tuple[str, str] | None:
    """(slot, "winners" or "errors") for the player the point's end is credited to, if any."""
    reason = rally.get("end_reason")
    if reason == "double_fault" and rally.get("serve"):
        return rally["serve"]["server_slot"], "errors"
    hitter = last_hitter(rally)
    if hitter is None:
        return None
    if reason in WINNER_REASONS:
        return hitter, "winners"
    if reason in ERROR_REASONS:
        return hitter, "errors"
    return None


def winners_and_errors(rallies: list[dict], player_of: PlayerOf) -> dict[str, Counter]:
    """{player: Counter(winners=n, errors=n)} over finished rallies."""
    counts: dict[str, Counter] = {}
    for rally in rallies:
        credit = credited_player(rally)
        if credit and credit[0] in SLOTS:
            player = player_of(rally["shot_id"], credit[0])
            counts.setdefault(player, Counter())[credit[1]] += 1
    return counts


def points_by_side(rallies: list[dict]) -> dict:
    """Points won from the near and the far end, and their shares, over rallies with a known winner."""
    won = Counter(r["point_won_by"] for r in rallies if r.get("point_won_by") in ("near", "far"))
    total = won["near"] + won["far"]
    return {"points": total, "near": won["near"], "far": won["far"],
            "near_share": won["near"] / total if total else None,
            "far_share": won["far"] / total if total else None}


def rally_from_log(log: RallyLog) -> dict:
    """A predicted log in the label rally format, as far as outcomes need it (abstained outcome: no winner)."""
    contacts = [{"frame": e.frame, "type": e.surface, "side": e.side, "player_slot": e.player_slot}
                for e in log.contacts()]
    called = log.outcome is not None and log.outcome.decision != ABSTAIN
    serve = log.serve()
    return {"shot_id": log.shot_id, "contacts": contacts,
            "serve": {"server_slot": serve.player_slot} if serve and serve.player_slot else None,
            "point_won_by": log.outcome.decision if called else None,
            "end_reason": log.outcome.evidence.get("end_reason") if called else None}
