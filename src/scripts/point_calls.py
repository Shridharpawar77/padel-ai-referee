"""Per-rally point calls (session J): why version 1.0 abstained at 0.00, and version 1.1 beside it on dev.

For every rally log: the version 1.0 point call (leaning, confidence, the rule that fired and whether play
going on overruled it), the last racket hit (who, side, frame) and every typed contact after it (kind, side,
frame, p, P(on that side) for floor contacts). With --dev-compare, the dev rallies' version 1.0 and 1.1 calls
beside the labelled winner (docs/labels/dev only: nothing here reads eval labels).

Usage:
    python src/scripts/point_calls.py --out docs/point_calls_v1_0.md
    python src/scripts/point_calls.py --dev-compare
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel import paths
from padel.events.calls_v1_1 import rule_contact, revise_calls
from padel.events.rally_builder import RULE_TYPES
from padel.io.event_log import RallyLog
from padel.viz.inputs import InputLog, read_names

REPO = paths.ROOT
SOURCES = {"Rotterdam": (paths.OUTPUTS / "v1_0" / "rallies", REPO / "data" / "derived"),
           "Kuwait": (REPO / "data" / "runs" / "kuwait_2026" / "derived" / "events" / "rallies",
                      REPO / "data" / "runs" / "kuwait_2026" / "derived")}


def load_logs() -> list[tuple[str, RallyLog, dict]]:
    """(match, log, slot -> player name) for every rally log, Rotterdam's frozen ones then Kuwait's."""
    out = []
    for match, (folder, derived) in SOURCES.items():
        for path in sorted(folder.glob("shot_*.json")):
            log = RallyLog.from_json(path.read_text())
            names = read_names(derived / "events", log.shot_id, InputLog(derived.parent))
            out.append((match, log, names))
    return out


def call_words(call) -> str:
    """A point call in a few words: decision or leaning, confidence, rule; "no call" with its reason."""
    ev = call.evidence
    if ev.get("no_call") or "winner_if_called" not in ev:
        return f"no call ({call.reason.removeprefix('no call: ')})"
    lean = call.decision if call.decision != "abstain" else f"abstained, leans {ev['winner_if_called']}"
    rule = ev.get("rule") or ev.get("end_reason", "?")
    overruled = ""
    if "rules_deciding_frame" in ev:
        overruled = f"; overruled: play went on after frame {ev['rules_deciding_frame']}"
    return f"{lean} {call.confidence:.2f} ({rule}{overruled})"


def contact_words(c: dict) -> str:
    """One contact after the last hit: kind, side, frame, p (and P(side) for floor contacts)."""
    side = f" P(side) {c['side_p']:.2f}" if c["type"] == "floor" else ""
    return f"{c['type']} {c['side'] or '-'} {c['frame']} (p {c['p']:.2f}{side})"


def rally_line(match: str, log: RallyLog, names: dict) -> str:
    """One table row for a rally's version 1.0 point call."""
    contacts = [rule_contact(e) for e in log.contacts() if e.surface in RULE_TYPES]
    hits = [c for c in contacts if c["type"] == "racket"]
    last = hits[-1] if hits else None
    slot = next((e.player_slot for e in log.contacts()
                 if last and e.frame == last["frame"] and e.surface == "racket"), None)
    who = names.get(slot or "", slot or "?")
    after = [contact_words(c) for c in contacts if last and c["frame"] > last["frame"]]
    hit = f"{who}, {last['side']}, {last['frame']}" if last else "none"
    return (f"| {match} {log.meta.get('split', '?')} | {log.shot_id} | {call_words(log.outcome)} | {hit} | "
            f"{'; '.join(after) or 'none'} |")


def dev_compare() -> None:
    """Dev rallies: version 1.0 and 1.1 point calls beside the labelled winner (dev labels only)."""
    labels = {r["shot_id"]: r for r in json.loads((paths.LABELS / "dev/rallies.json").read_text())["rallies"]}
    print("| Shot | Version 1.0 | Version 1.1 | Labelled winner (end) |\n| --- | --- | --- | --- |")
    for match, log, _ in load_logs():
        if match != "Rotterdam" or log.meta.get("split") != "dev":
            continue
        label = labels.get(log.shot_id)
        truth = f"{label['point_won_by']} ({label['end_reason']})" if label else "not labelled"
        print(f"| {log.shot_id} | {call_words(log.outcome)} | {call_words(revise_calls(log).outcome)} | {truth} |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="write the version 1.0 table here")
    parser.add_argument("--dev-compare", action="store_true")
    args = parser.parse_args()
    if args.dev_compare:
        dev_compare()
    if args.out:
        rows = [rally_line(*item) for item in load_logs()]
        head = ("| Rally | Shot | Version 1.0 point call (rule; overruled?) | Last racket hit (who, side, frame) | "
                "Typed contacts after it (kind, side, frame, p, P(side)) |\n| --- | --- | --- | --- | --- |")
        args.out.write_text(head + "\n" + "\n".join(rows) + "\n")
        print(f"wrote {args.out}: {len(rows)} rallies")


if __name__ == "__main__":
    main()
