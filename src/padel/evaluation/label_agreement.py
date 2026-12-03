"""How consistent the labels are: two review passes over the same rallies compared.

Both passes answered the same proposals (data/review/proposals.json), so
contact ids match. Per proposed contact the answer becomes a class: "yes"
resolves to the proposal's type, "not_contact" is "none", and a typed
answer is that type ("other" included). Between the passes one rule changed:
in the first pass a ball in the air was often typed O ("other"); in the
second it is X ("none") and O means only "can't tell". So first-pass other
against second-pass none is reported on its own line, as a rule change, and
agreement is given with and without those contacts.

Units: frames.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from padel.evaluation.events import CONTACT_TOLERANCE_FRAMES, match_contacts

RULE_CHANGE = ("other", "none")          # (first pass, second pass): a ball in the air, typed O then X


def answer_class(answer: dict, proposed_type: str) -> str:
    """One contact answer as a class: the proposal's type for "yes", "none" for not a contact, else the type."""
    verdict = answer["verdict"]
    return proposed_type if verdict == "yes" else "none" if verdict == "not_contact" else verdict


def cohen_kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa of two raters' classes; None with no pairs or when chance agreement is 1."""
    if not pairs:
        return None
    first, second = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    n = len(pairs)
    observed = sum(a == b for a, b in pairs) / n
    chance = sum(first[c] * second[c] for c in set(first) | set(second)) / n ** 2
    return None if chance == 1 else (observed - chance) / (1 - chance)


def contact_pairs(first: dict, second: dict, proposed: dict[str, str]) -> list[tuple[str, str]]:
    """(first class, second class) per proposed contact answered in both passes of one rally.
    proposed: {contact id: proposed type}."""
    both = sorted(set(first["contacts"]) & set(second["contacts"]), key=int)
    return [(answer_class(first["contacts"][i], proposed[i]), answer_class(second["contacts"][i], proposed[i]))
            for i in both]


def in_out_pairs(first: dict, second: dict, proposed: dict[str, str]) -> list[tuple[str, str]]:
    """(first in/out, second in/out) on contacts both passes call floor (in, out or unclear)."""
    out = []
    for i in sorted(set(first["contacts"]) & set(second["contacts"]), key=int):
        a, b = first["contacts"][i], second["contacts"][i]
        if answer_class(a, proposed[i]) == answer_class(b, proposed[i]) == "floor" and "in_out" in a and "in_out" in b:
            out.append((a["in_out"], b["in_out"]))
    return out


def agreement(pairs: list[tuple[str, str]]) -> dict:
    """n, raw agreement and Cohen's kappa of class pairs."""
    n = len(pairs)
    raw = sum(a == b for a, b in pairs) / n if n else None
    kappa = cohen_kappa(pairs)
    return {"n": n, "raw": None if raw is None else round(raw, 4), "kappa": None if kappa is None else round(kappa, 4)}


def confusion(pairs: list[tuple[str, str]]) -> dict:
    """Counts of (first class, second class), as {"first|second": n}."""
    return {f"{a}|{b}": n for (a, b), n in sorted(Counter(pairs).items())}


def rally_differences(firsts: list[dict], seconds: list[dict]) -> dict:
    """Start and end frame differences (median, largest, n) and agreement on winner, end reason, serve seen."""
    out = {}
    for key in ("start_frame", "end_frame"):
        diffs = [abs(a[key] - b[key]) for a, b in zip(firsts, seconds) if a.get(key) is not None
                 and b.get(key) is not None]
        out[key] = {"n": len(diffs), "median": float(np.median(diffs)) if diffs else None,
                    "largest": max(diffs) if diffs else None}
    for key in ("winner", "end_reason"):
        same = [a.get(key) == b.get(key) for a, b in zip(firsts, seconds)]
        out[key] = {"n": len(same), "same": sum(same)}
    seen = [(a.get("serve") is not None) == (b.get("serve") is not None) for a, b in zip(firsts, seconds)]
    out["serve_seen"] = {"n": len(seen), "same": sum(seen)}
    return out


def added_overlap(first: list[dict], second: list[dict]) -> dict:
    """Added misses in each pass and how many of each pass's are in the other within the scorer's tolerance."""
    pairs = match_contacts([m["frame"] for m in first], [m["frame"] for m in second], CONTACT_TOLERANCE_FRAMES)
    return {"first": len(first), "second": len(second), "matched": len(pairs)}
