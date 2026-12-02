"""Two physical rules on a shot's contact candidates: one bounce at a time, one swing at a time.

Both come from the demo's QA (docs/demo_report_D2.md, "Pipeline mistakes
seen on these clips"), not from labels:

- **One bounce at a time.** Between two floor bounces t seconds apart the
  ball rises at most g t^2 / 8: under 0.2 m for t = 0.4 s (9.81 * 0.16 / 8).
  A ball in play does not do that, so two floor contacts under
  ONE_BOUNCE_FRAMES apart, with no racket or body contact between them, are
  not both bounces (D2: four "bounces" in 13 frames along one flight on dev
  shot 80, 24613-24626).
- **One swing at a time.** After a team hits, the ball must cross the net and
  come back before that team can hit again, so the same team cannot hit
  twice within 0.5 s. Racket and body contacts by the same team (the same
  half) under ONE_SWING_FRAMES apart, with no contact on the other half
  between them, are one hit (C2's box test fires on several frames of one
  swing). Net contacts under ONE_NET_FRAMES apart, with no hit between,
  are one net touch.

Each rule keeps the best contact and retypes the others "other", with a
note and a `physical_rule` record (the rule, the old type, the kept frame),
so the review's answers can say later how many of them were real. A
contact is dropped only when a better one of the same kind lies within the
window with nothing between that would allow both (greedy suppression, best
first): no two kept contacts break the rule, and nothing else is removed.

Units: frames (0-based source frames, 29.97 fps).
"""

from __future__ import annotations

ONE_BOUNCE_FRAMES = 12     # 0.4 s: a ball rises under 0.2 m between two bounces this close
ONE_SWING_FRAMES = 15      # 0.5 s, C4's one-swing window (padel.events.rally_structure.HIT_CLUSTER_FRAMES)
# One touch of the net lasts a frame or two; a ball that touches it twice
# within 0.2 s is the same touch seen on several candidates.
ONE_NET_FRAMES = 6
HIT_TYPES = ("racket", "player")
SOURCE = "physical rule"
# Contact fields that place a contact in 3D or on the floor. A retyped
# contact is not that event any more, so they go (as in padel.events.enclosure).
PLACED_KEYS = ("landing_m", "landing_cov_m2", "point_m")


def bounce_rank(c: dict) -> tuple:
    """Which of two floor contacts to keep: a good flight fit's floor, then a rally-structure bounce,
    then the stronger candidate (C2's turn strength)."""
    return (c.get("type_source") == "flight", c.get("type_source") == "rally structure", c.get("strength", 0.0))


def swing_rank(c: dict) -> tuple:
    """Which of one team's close hits to keep: a good flight fit's hit, then the fastest wrist swing
    (box heights per frame), then the stronger candidate."""
    return (c.get("type_source") == "flight", c.get("wrist_swing") or 0.0, c.get("strength", 0.0))


def net_rank(c: dict) -> tuple:
    """Which of two close net contacts to keep: a good flight fit's, then the stronger candidate."""
    return (c.get("type_source") == "flight", c.get("strength", 0.0))


def hit_between(contacts: list[dict], a: dict, b: dict) -> bool:
    """Is there a racket or body contact strictly between two contacts?"""
    low, high = sorted((a["frame"], b["frame"]))
    return any(low < c["frame"] < high and c["type"] in HIT_TYPES for c in contacts)


def other_half_between(contacts: list[dict], a: dict, b: dict) -> bool:
    """Is there any contact on the other half than a's strictly between two contacts?"""
    low, high = sorted((a["frame"], b["frame"]))
    return any(low < c["frame"] < high and c.get("side") not in (None, a.get("side")) for c in contacts)


def retype(c: dict, rule: str, kept: dict) -> None:
    """Retype a contact the rule removes as "other", recording the rule, its old type and the kept frame."""
    c["physical_rule"] = {"rule": rule, "was": c["type"], "was_source": c.get("type_source"),
                          "kept_frame": kept["frame"]}
    c["notes"] = c.get("notes", []) + [f"{rule}: not a second {c['type']} beside frame {kept['frame']}"]
    for key in PLACED_KEYS:
        c.pop(key, None)
    c.update(type="other", type_source=SOURCE)


def suppress(contacts: list[dict], members: list[dict], window: int, rank, allows_both, rule: str) -> int:
    """Keep the best of members closer than `window` frames; retype the rest. Returns how many were retyped.

    Best first: a member is retyped when a kept member lies under `window`
    frames from it and allows_both(contacts, kept, member) is False.
    """
    kept, retyped = [], 0
    for c in sorted(members, key=rank, reverse=True):
        rival = next((k for k in kept if abs(k["frame"] - c["frame"]) < window
                      and not allows_both(contacts, k, c)), None)
        if rival is None:
            kept.append(c)
        else:
            retype(c, rule, rival)
            retyped += 1
    return retyped


def apply_physical_rules(contacts: list[dict]) -> dict:
    """Apply both rules to a shot's contacts in place (frame order); returns counts retyped per rule.

    Swings first, per half, so a merged hit no longer separates two floor
    contacts in the bounce rule; then net touches; then bounces.
    """
    counts = {}
    counts["one swing"] = sum(
        suppress(contacts, [c for c in contacts if c["type"] in HIT_TYPES and c.get("side") == side],
                 ONE_SWING_FRAMES, swing_rank, other_half_between, "one swing")
        for side in ("near", "far"))
    counts["one net touch"] = suppress(contacts, [c for c in contacts if c["type"] == "net"], ONE_NET_FRAMES,
                                       net_rank, hit_between, "one net touch")
    counts["one bounce"] = suppress(contacts, [c for c in contacts if c["type"] == "floor"], ONE_BOUNCE_FRAMES,
                                    bounce_rank, hit_between, "one bounce")
    return counts
