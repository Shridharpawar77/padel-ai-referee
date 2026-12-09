"""Session L, item 2: what padel's logic says about the logged racket hits, measured on dev only.

For the rally logs in --rallies (default docs/outputs/v1_1/rallies) of the dev split, against
docs/labels/dev/rallies.json, matched as the scorer matches (padel.evaluation.events: one to one within 3 frames, unsure labels left out):
- every logged racket hit and what its label says (racket, floor, glass, mesh, net, player, or nothing);
- every pair of consecutive racket hits by the same team (the same end: a team plays one half) with no contact on
  the other half between them, with the labels of both and the evidence each has in the contacts file: the
  ball's height at the contact (the flight's 3D point or the hitter-plane lift), the distance from the ball to the
  hitter's wrist (m), the floor cost against the free flight's (the type stage's flight evidence) and P(real).
Writes markdown to stdout. Reads only; nothing under data/derived/ is written.

Usage:
    python src/scripts/hits_check.py [--rallies docs/outputs/v1_1/rallies] [--compare] [--out docs/hits_check_dev.md]
"""

from __future__ import annotations

import argparse
import contextlib
import json
from collections import Counter
from pathlib import Path

from score_eval import evaluate

from padel import paths
from padel.evaluation import events as score
from padel.events.hits_v1_2 import apply_v1_2
from padel.events.shot_contacts import contacts_path, load_calibration
from padel.events.write_rallies import build_one, pipeline_models
from padel.io.derived import ball_model_name, load_cameras, load_players, load_shots, set_derived_dir
from padel.io.event_log import RallyLog

REPO = paths.ROOT
DEV_LABELS = paths.LABELS / "dev" / "rallies.json"


def load_logs(folder: Path) -> list[RallyLog]:
    """Every rally log of the dev split in a folder."""
    logs = [RallyLog.from_json(p.read_text()) for p in sorted(folder.glob("shot_*.json"))]
    return [log for log in logs if log.meta.get("split") == "dev"]


def matched_labels(labelled: list[dict], logs: list[RallyLog]) -> dict[tuple[int, int], str]:
    """{(shot, logged frame): label type} for every logged contact the scorer would match to a label."""
    out = {}
    for rally in labelled:
        events = score.contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
        labels, events, _ = score.without_unsure(rally["contacts"], events)
        for i, j in score.match_contacts([c["frame"] for c in labels], [e.frame for e in events]):
            out[(rally["shot_id"], events[j].frame)] = labels[i]["type"]
    return out


def evidence(c: dict | None) -> dict:
    """The contact's height (m), wrist distance (m), floor-minus-free flight cost and P(real)."""
    if c is None:
        return {}
    costs = (c.get("flight") or {}).get("costs") or {}
    floor_gap = round(costs["floor"] - costs["free"], 1) if "floor" in costs and "free" in costs else None
    hitter = c.get("hitter") or {}
    return {"height_m": c.get("hit_height_m"), "wrist_m": hitter.get("distance_m"), "floor_minus_free": floor_gap,
            "p": c.get("p")}


def same_team_pairs(log: RallyLog) -> list[tuple]:
    """Consecutive racket hits by the same end with no contact on the other half between them."""
    contacts = sorted(log.contacts(), key=lambda e: e.frame)
    hits = [k for k, e in enumerate(contacts) if e.surface == "racket"]
    pairs = []
    for a, b in zip(hits, hits[1:]):
        end = contacts[a].side
        between = contacts[a + 1:b]
        if contacts[b].side == end and not any(e.side and e.side != end for e in between):
            pairs.append((contacts[a], contacts[b]))
    return pairs


def rebuilt_dev_logs(version: str, shot_ids: list[int]) -> list[RallyLog]:
    """The dev shots' rally logs built again from data/derived (read only) under a pipeline version, calls 1.1."""
    shots, ball_model, calibration = load_shots(), ball_model_name(), load_calibration()
    models = pipeline_models(ball_model)
    calibrated = "fitted on dev rallies" if calibration else "not calibrated (no reviewed labels yet)"
    return [build_one(s, shots[s], ball_model, calibration, models, calibrated, "1.1", version)[0] for s in shot_ids]


def racket_and_floor(labelled: list[dict], logs: list[RallyLog]) -> dict:
    """The scorer's racket and floor counts (padel.evaluation via score_eval.evaluate): predicted, true positives,
    precision, and labelled racket hits matched (the recall's numerator)."""
    surfaces = evaluate(labelled, logs)["surfaces"]["per_surface"]
    return {k: {f: surfaces[k][f] for f in ("labelled", "predicted", "true_positives", "precision", "recall")}
            for k in ("racket", "floor")}


def compare(labelled: list[dict]) -> None:
    """Versions 1.1 and 1.2 on dev: the retypes with their labels, and the brief's three checks."""
    dev_ids = sorted({log.shot_id for log in load_logs(paths.OUTPUTS / "v1_1" / "rallies")})
    old, new = rebuilt_dev_logs("1.1", dev_ids), rebuilt_dev_logs("1.2", dev_ids)
    labels = matched_labels(labelled, old)
    print("\n## Version 1.2 on dev: every retype and its label\n")
    print("| Shot | Frame | Was | Now | Why | Label |\n| --- | --- | --- | --- | --- | --- |")
    right = wrong = 0
    for shot_id in dev_ids:
        for r in shot_retypes(shot_id):
            label = labels.get((shot_id, r["frame"]), "nothing")
            in_rally = any(x["shot_id"] == shot_id and x["start_frame"] - 3 <= r["frame"] < x["end_frame"] + 3
                           for x in labelled)
            if in_rally:
                ok = label == r["now"] or (label == "nothing" and r["now"] == "other")
                right, wrong = right + ok, wrong + (not ok)
            print(f"| {shot_id} | {r['frame']} | {r['was']} | {r['now']} | {r['why']} | "
                  f"{label if in_rally else 'outside the labelled rallies'} |")
    a, b = racket_and_floor(labelled, old), racket_and_floor(labelled, new)
    print(f"\n## The three checks (labelled dev rallies only)\n")
    print(f"1. Retypes right {right}, wrong {wrong} (right: the label is the new type, or no label and \"other\").")
    print(f"2. Labelled floor bounces matched by a logged floor contact: {a['floor']['true_positives']} under 1.1, "
          f"{b['floor']['true_positives']} under 1.2 (of {a['floor']['labelled']}).")
    print(f"3. Racket precision {a['racket']['precision']:.3f} -> {b['racket']['precision']:.3f} "
          f"({a['racket']['true_positives']}/{a['racket']['predicted']} -> {b['racket']['true_positives']}/"
          f"{b['racket']['predicted']}); labelled racket hits matched {a['racket']['true_positives']} -> "
          f"{b['racket']['true_positives']} (of {a['racket']['labelled']}).")
    passed = [right >= 2 * wrong, b["floor"]["true_positives"] > a["floor"]["true_positives"],
              b["racket"]["precision"] > a["racket"]["precision"]
              and a["racket"]["true_positives"] - b["racket"]["true_positives"] <= 2]
    print(f"\nPassed: {', '.join(f'check {k + 1} ' + ('yes' if ok else 'NO') for k, ok in enumerate(passed))}. "
          f"Version 1.2 goes on to eval only if all three pass.")


def shot_retypes(shot_id: int) -> list[dict]:
    """Version 1.2's retypes of one shot's contacts, with the rule's reason (padel.events.hits_v1_2)."""
    contacts = json.loads(contacts_path(shot_id).read_text())["contacts"]
    return apply_v1_2(contacts, load_players(shot_id), load_cameras(shot_id))[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rallies", type=Path, default=paths.OUTPUTS / "v1_1" / "rallies")
    parser.add_argument("--compare", action="store_true", help="then rebuild dev under 1.1 and 1.2 and compare")
    parser.add_argument("--out", type=Path, help="write the markdown here instead of to stdout")
    args = parser.parse_args()
    set_derived_dir(REPO / "data" / "derived")
    if args.out:
        with args.out.open("w") as handle, contextlib.redirect_stdout(handle):
            report(args)
    else:
        report(args)


def report(args) -> None:
    """The measure, then (with --compare) versions 1.1 and 1.2 on dev."""
    labelled = [r for r in json.loads(DEV_LABELS.read_text())["rallies"] if r.get("end_frame") is not None]
    logs = load_logs(args.rallies)
    labels = matched_labels(labelled, logs)
    labelled_shots = {r["shot_id"] for r in labelled}
    racket = [(log.shot_id, e) for log in logs if log.shot_id in labelled_shots for e in log.contacts()
              if e.surface == "racket" and any(r["shot_id"] == log.shot_id and r["start_frame"] - 3 <= e.frame <
                                               r["end_frame"] + 3 for r in labelled)]
    counts = Counter(labels.get((shot, e.frame), "nothing") for shot, e in racket)
    print("# Racket hits checked by padel's logic: the dev measure (session L, item 2)\n")
    print(f"Logs: `{args.rallies.relative_to(REPO)}`, dev split; labels: `docs/labels/dev/rallies.json` "
          f"({len(labelled)} labelled rallies: shots {sorted(labelled_shots)}). Matched as the scorer matches.\n")
    print("## Logged racket hits inside the labelled rallies, by what the label says\n")
    print("| Label | Logged racket hits |\n| --- | --- |")
    for kind, n in counts.most_common():
        print(f"| {kind} | {n} |")
    print(f"| total | {len(racket)} |\n")
    print("## Consecutive racket hits by the same team (no contact on the other half between)\n")
    print("| Shot | First hit (frame, end) | Its label | Its evidence | Second hit | Its label | Its evidence |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    files = {}
    for log in logs:
        if log.shot_id not in labelled_shots:
            continue
        contacts = files.setdefault(log.shot_id, {c["frame"]: c for c in
                                                  json.loads(contacts_path(log.shot_id).read_text())["contacts"]})
        for a, b in same_team_pairs(log):
            cells = []
            for e in (a, b):
                cells += [f"{e.frame} ({e.side}, {e.player_slot})", labels.get((log.shot_id, e.frame), "nothing"),
                          json.dumps(evidence(contacts.get(e.frame)))]
            print(f"| {log.shot_id} | " + " | ".join(cells) + " |")
    if args.compare:
        compare(labelled)


if __name__ == "__main__":
    main()
