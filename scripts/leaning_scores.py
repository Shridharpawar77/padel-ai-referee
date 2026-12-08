"""Point and serve calls of versions 1.0, 1.1 and 1.3 against the rally labels, leanings included (sessions J, S).

score_eval.py scores calls made (at 0.90); this adds what it does not count: each call's leaning, and how many
of version 1.0's leanings were the 0.00 default (an outcome overruled because play went on, or a serve verdict
with a check not seen) rather than a reading of the log. Rallies pair by shot id (one rally log per live shot).

Usage:
    python scripts/leaning_scores.py --split dev
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation.events import serve_label_legality
from padel.io.event_log import RallyLog

REPO = Path(__file__).resolve().parents[1]
FOLDERS = {"1.0": REPO / "results" / "rallies", "1.1": REPO / "results_v1_1" / "rallies",
           "1.3": REPO / "results_v1_3" / "rallies"}


def point_leaning(call) -> str | None:
    """The winner a point call names (called or leaning), or None for a no-call."""
    if call.evidence.get("no_call") or "winner_if_called" not in call.evidence:
        return None
    return call.evidence["winner_if_called"]


def serve_leaning(call) -> str | None:
    """legal or fault as the serve verdict leans (p is P(legal)), or None for a no-call."""
    if call.evidence.get("no_call"):
        return None
    return "legal" if call.p >= 0.5 else "fault"


def tally(pairs: list[tuple[str | None, str, bool, bool]]) -> dict:
    """pairs: (leaning, truth, called at 0.90, a 0.00 default). Counts of each, and right ones."""
    leaned = [(lean, truth, default) for lean, truth, _, default in pairs if lean is not None]
    called = [(lean, truth) for lean, truth, made, _ in pairs if made]
    return {"n": len(pairs), "called": len(called), "called_right": sum(l == t for l, t in called),
            "leaning": len(leaned), "leaning_right": sum(l == t for l, t, _ in leaned),
            "defaults": sum(d for _, _, d in leaned),
            "leaning_without_defaults": sum(not d for _, _, d in leaned),
            "right_without_defaults": sum(l == t and not d for l, t, d in leaned)}


def scores(split: str, version: str) -> dict:
    """Point and serve tallies of one calls version on one split's labelled rallies."""
    labels = json.loads((REPO / "labels" / split / "rallies.json").read_text())["rallies"]
    points, serves = [], []
    for rally in labels:
        path = FOLDERS[version] / f"shot_{rally['shot_id']:03d}.json"
        if rally["end_frame"] is None or not path.exists():
            continue
        log = RallyLog.from_json(path.read_text())
        if rally["point_won_by"] in ("near", "far") and log.outcome is not None:
            default = log.outcome.confidence == 0.0 and point_leaning(log.outcome) is not None
            called = log.outcome.decision != "abstain"
            points.append((point_leaning(log.outcome), rally["point_won_by"], called, default))
        verdict = log.serve().call("serve") if log.serve() else None
        truth = serve_label_legality(rally["serve"]["checks"]) if rally.get("serve") else None
        if verdict is not None and truth is not None:
            default = verdict.confidence == 0.0 and serve_leaning(verdict) is not None
            serves.append((serve_leaning(verdict), truth, verdict.decision not in ("abstain",), default))
    return {"points": tally(points), "serves": tally(serves)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    args = parser.parse_args()
    print(json.dumps({version: scores(args.split, version) for version in FOLDERS}, indent=1))


if __name__ == "__main__":
    main()
