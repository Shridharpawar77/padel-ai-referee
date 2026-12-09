"""Compare two review passes over the same rallies (padel.evaluation.label_agreement).

The first pass (still pictures only) and the second (with the lead-up video)
answered the same proposals. For every rally finished in both passes: the
contact answers' agreement and kappa, the confusion between the passes, the
first-pass "other" against second-pass "not a contact" (a rule change) on
its own line, in/out on contacts both call floor, start and end frames,
winner, end reason, serve seen, and the added misses. Every score in the
project uses the second pass.

The first-pass file holds eval answers: run this only after the freeze, and
tune nothing on it.

Usage:
    python src/scripts/label_agreement.py --first ~/padel-overnight/review_backup/answers_first_pass.json \\
        [--second data/review/answers.json] [--proposals data/review/proposals.json] [--out docs/results/label_agreement]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation import label_agreement as la
from padel.splits import split_for_frame


def finished_in_both(first: dict, second: dict) -> list[str]:
    """Rally keys ("rally:<shot>") done in both passes."""
    def done(answers):
        return {k for k, v in answers.items() if k.startswith("rally:") and v.get("status") == "done"}
    return sorted(done(first) & done(second), key=lambda k: int(k.split(":")[1]))


def compare(first: dict, second: dict, proposals: dict) -> dict:
    """Every agreement number over the rallies finished in both passes."""
    keys = finished_in_both(first, second)
    contacts, in_out, added = [], [], {"first": 0, "second": 0, "matched": 0}
    per_rally = []
    for key in keys:
        shot = key.split(":")[1]
        proposed = {str(c["id"]): c["type"] for c in proposals["pool"][shot]["contacts"]}
        pairs = la.contact_pairs(first[key], second[key], proposed)
        contacts += pairs
        in_out += la.in_out_pairs(first[key], second[key], proposed)
        overlap = la.added_overlap(first[key].get("added", []), second[key].get("added", []))
        added = {k: added[k] + overlap[k] for k in added}
        per_rally.append({"shot_id": int(shot), "split": split_for_frame(first[key]["start_frame"]),
                          "contacts": len(pairs), **la.agreement(pairs),
                          "rule_change": sum(p == la.RULE_CHANGE for p in pairs)})
    without = [p for p in contacts if p != la.RULE_CHANGE]
    return {"rallies": keys, "per_rally": per_rally,
            "contacts_with_rule_change": la.agreement(contacts), "contacts_without_rule_change": la.agreement(without),
            "rule_change_count": sum(p == la.RULE_CHANGE for p in contacts), "confusion": la.confusion(contacts),
            "in_out_on_floor_in_both": la.agreement(in_out),
            "rally": la.rally_differences([first[k] for k in keys], [second[k] for k in keys]), "added": added,
            "first_pass_only": sorted(set(k for k in first if k.startswith("rally:")) - set(keys)),
            "skipped_in_second": [k for k in keys if second[k].get("status") == "skipped"]}


def pct(value) -> str:
    """0.871 -> "87.1%"; None -> "n/a"."""
    return "n/a" if value is None else f"{100 * value:.1f}%"


def markdown(r: dict, first_path: str) -> str:
    """docs/results/label_agreement.md."""
    w, wo, io = r["contacts_with_rule_change"], r["contacts_without_rule_change"], r["in_out_on_floor_in_both"]
    rally = r["rally"]
    lines = [
        "# How consistent the labels are: two review passes over the same rallies", "",
        f"First pass: still pictures only (`{first_path}`); second pass: with the 1.5 s lead-up video "
        "(`data/review/answers.json`). Both answered the same proposals. **Every score in the project uses the "
        "second pass.** Compared: the rallies finished in both passes "
        f"({len(r['rallies'])}: shots {', '.join(k.split(':')[1] for k in r['rallies'])}).", "",
        "## Contacts", "",
        f"- With every contact: raw agreement {pct(w['raw'])}, Cohen's kappa {w['kappa']} (n={w['n']}).",
        f"- **Rule change, not a disagreement:** first-pass \"other\" against second-pass \"not a contact\": "
        f"{r['rule_change_count']} contacts (in the first pass a ball in the air was often typed O; in the second "
        "it is X, and O means only \"can't tell\").",
        f"- Without those: raw agreement {pct(wo['raw'])}, kappa {wo['kappa']} (n={wo['n']}).",
        f"- In/out on contacts both passes call floor: agreement {pct(io['raw'])} (n={io['n']}).", "",
        "Per rally:", "", "| Shot | Split | Contacts | Raw agreement | Kappa | Rule-change contacts |",
        "| --- | --- | --- | --- | --- | --- |",
        *[f"| {p['shot_id']} | {p['split']} | {p['contacts']} | {pct(p['raw'])} | {p['kappa']} | {p['rule_change']} |"
          for p in r["per_rally"]], "",
        "Confusion (first pass | second pass: contacts):", "",
        "| First | Second | n |", "| --- | --- | --- |",
        *[f"| {k.split('|')[0]} | {k.split('|')[1]} | {n} |" for k, n in r["confusion"].items()], "",
        "## Rallies", "",
        f"- Start frame: median difference {rally['start_frame']['median']}, largest "
        f"{rally['start_frame']['largest']} (n={rally['start_frame']['n']}).",
        f"- End frame: median difference {rally['end_frame']['median']}, largest {rally['end_frame']['largest']} "
        f"(n={rally['end_frame']['n']}).",
        f"- Winner the same in {rally['winner']['same']} of {rally['winner']['n']}; end reason in "
        f"{rally['end_reason']['same']} of {rally['end_reason']['n']}; serve seen or not in "
        f"{rally['serve_seen']['same']} of {rally['serve_seen']['n']}.",
        f"- Added misses: {r['added']['first']} in the first pass, {r['added']['second']} in the second, "
        f"{r['added']['matched']} in both within 3 frames.", "",
        f"Rallies answered in the first pass but not finished in both: {', '.join(r['first_pass_only']) or 'none'}.",
        ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--second", type=Path, default=Path("data/review/answers.json"))
    parser.add_argument("--proposals", type=Path, default=Path("data/review/proposals.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/results/label_agreement"))
    args = parser.parse_args()
    first = json.loads(args.first.read_text())["answers"]
    second = json.loads(args.second.read_text())["answers"]
    result = compare(first, second, json.loads(args.proposals.read_text()))
    args.out.with_suffix(".json").write_text(json.dumps(result, indent=1) + "\n")
    args.out.with_suffix(".md").write_text(markdown(result, "~/padel-overnight/review_backup/" + args.first.name))
    print(args.out.with_suffix(".md").read_text())


if __name__ == "__main__":
    main()
