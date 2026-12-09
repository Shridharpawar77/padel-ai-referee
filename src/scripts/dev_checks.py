"""Dev-only checks that session E's brief adds to docs/results/eval_dev.md, from the review's dev answers.

1. Contact scores split by how the type was chosen (`type_source` of the
   candidate behind each logged contact: rules, flight, rally structure,
   physical rule).
2. The reviewed serves the pipeline did not propose.
3. C4's rally-structure bounces and side-wall retypes, and E1's physical-rule
   retypes (one bounce, one swing, one net touch), against the reviewer's
   answer to the proposal at the same frame.

Only finished dev rallies are read (docs/labels/dev/rallies.json, and the dev
rallies' entries of data/review/answers.json); eval answers are never opened.
The answers are to C4's proposals (built before E1's physical rules), so a
retyped candidate's answer says whether its old type was right.

Writes docs/results/dev_checks.json and replaces the section after
SECTION_MARK in docs/results/eval_dev.md (score_eval.py writes the rest).

Usage:
    python src/scripts/dev_checks.py
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from padel.evaluation.events import UNSURE_TYPE, contacts_in_span, match_contacts
from padel.events.shot_contacts import contacts_path
from padel.io.event_log import RallyLog
from padel.io.labels import load_rallies
from padel.splits import split_for_frame

# The heading is matched in the committed eval_dev.md, so it keeps the path it was written with (before session
# W's move).
SECTION_MARK = "## Dev-only checks (scripts/dev_checks.py)"


def dev_rallies(labels_dir: Path) -> list[dict]:
    """Finished dev rallies; anything not dev is refused."""
    rallies = load_rallies(labels_dir / "dev" / "rallies.json")["rallies"]
    assert all(r["split"] == "dev" and split_for_frame(r["start_frame"]) == "dev" for r in rallies)
    return [r for r in rallies if r["end_frame"] is not None]


def dev_answers(answers_path: Path, rallies: list[dict]) -> dict[int, dict]:
    """{shot_id: the rally's answers} for the given dev rallies only."""
    answers = json.loads(answers_path.read_text())["answers"]
    return {r["shot_id"]: answers[f"rally:{r['shot_id']}"] for r in rallies}


def answer_by_frame(proposals: dict, answers: dict, shot_id: int) -> dict[int, dict]:
    """{frame: {"proposed": type, "verdict": ...}} for every proposed contact of a reviewed shot."""
    contacts = proposals["pool"][str(shot_id)]["contacts"]
    return {c["frame"]: {"proposed": c["type"], **answers["contacts"].get(str(c["id"]), {"verdict": "unanswered"})}
            for c in contacts}


def answered_type(answer: dict) -> str:
    """The type the reviewer gave: the proposal's when confirmed, "none" for not a contact."""
    verdict = answer["verdict"]
    return answer["proposed"] if verdict == "yes" else "none" if verdict == "not_contact" else verdict


def type_source_scores(rally: dict, logs: list[RallyLog]) -> Counter:
    """Per type_source: logged contacts, matched to a sure label (every type, within tolerance), type right."""
    candidates = {c["frame"]: c for c in json.loads(contacts_path(rally["shot_id"]).read_text())["contacts"]}
    events = contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
    labels = [c for c in rally["contacts"] if c["type"] != UNSURE_TYPE]
    pairs = dict((j, i) for i, j in match_contacts([c["frame"] for c in labels], [e.frame for e in events]))
    counts = Counter()
    for j, event in enumerate(events):
        source = candidates.get(event.frame, {}).get("type_source", "unknown")
        counts[(source, "logged")] += 1
        if j in pairs:
            counts[(source, "matched")] += 1
            counts[(source, "type_right")] += labels[pairs[j]]["type"] == event.surface
    return counts


def checked_candidates(rally: dict, answers: dict[int, dict]) -> list[dict]:
    """The rally's candidates that C4's or E1's rules made, with the reviewer's answer at the same frame."""
    out = []
    for c in json.loads(contacts_path(rally["shot_id"]).read_text())["contacts"]:
        if not rally["start_frame"] - 3 <= c["frame"] < rally["end_frame"] + 3:
            continue
        rule = ("rally structure" if c.get("type_source") == "rally structure" else
                "side wall" if c.get("floor_point_outside_m") else
                c["physical_rule"]["rule"] if c.get("physical_rule") else None)
        if rule is None:
            continue
        answer = answers.get(c["frame"])
        out.append({"shot_id": rally["shot_id"], "frame": c["frame"], "rule": rule, "type_now": c["type"],
                    "type_before": c.get("physical_rule", {}).get("was"),
                    "kept_frame": c.get("physical_rule", {}).get("kept_frame"),
                    "proposed": answer["proposed"] if answer else None,
                    "answer": answered_type(answer) if answer else "not proposed",
                    "kept_answer": answered_type(answers[c["physical_rule"]["kept_frame"]])
                    if c.get("physical_rule") and c["physical_rule"]["kept_frame"] in answers else None})
    return out


def serve_rows(rallies: list[dict], proposals: dict, logs: list[RallyLog]) -> list[dict]:
    """Per finished dev rally: labelled serve frame, C4's proposed serve, and the serve in today's log."""
    rows = []
    for r in rallies:
        proposed = proposals["pool"][str(r["shot_id"])]["rally"].get("serve")
        logged = [e.frame for log in logs if log.shot_id == r["shot_id"] for e in log.events if e.type == "serve"]
        rows.append({"shot_id": r["shot_id"], "labelled": r["serve"]["hit_frame"] if r.get("serve") else None,
                     "proposed": proposed["frame"] if proposed else None, "logged": logged[0] if logged else None})
    return rows


def source_table(counts: Counter) -> list[str]:
    """Markdown rows per type_source: logged, matched, matched share, type right share."""
    sources = sorted({source for source, _ in counts})
    rows = ["| Type chosen by | Logged contacts | Matched to a label | Type right (of matched) |",
            "| --- | --- | --- | --- |"]
    for s in sources:
        logged, matched, right = counts[(s, "logged")], counts[(s, "matched")], counts[(s, "type_right")]
        rows.append(f"| {s} | {logged} | {matched} ({matched / logged:.0%}) | {right} ({right / matched:.0%}) |"
                    if matched else f"| {s} | {logged} | 0 | n/a |")
    return rows


def rule_table(rows: list[dict]) -> list[str]:
    """Markdown rows per candidate a rule made or retyped, with what the reviewer said."""
    lines = ["| Rule | Shot | Frame | Type now | Type before | Reviewer's answer | Kept frame | Its answer |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {r['rule']} | {r['shot_id']} | {r['frame']} | {r['type_now']} | {r['type_before'] or r['proposed']} "
              f"| {r['answer']} | {r['kept_frame'] or ''} | {r['kept_answer'] or ''} |" for r in rows]
    return lines


def markdown(counts: Counter, rules: list[dict], serves: list[dict], n_rallies: int) -> str:
    """The section appended to eval_dev.md."""
    labelled = [s for s in serves if s["labelled"] is not None]
    missed = [s for s in labelled if s["proposed"] is None]
    lost = [s for s in labelled if s["logged"] is None]
    by_rule = Counter((r["rule"], r["answer"]) for r in rules)
    return "\n".join([
        SECTION_MARK, "",
        f"From the {n_rallies} finished dev rallies and the reviewer's dev answers. Every number here is in-sample "
        "for the learned contact step (fitted on these rallies).", "",
        "### Contact scores by how the type was chosen", "",
        "Every logged contact in a labelled span, matched to a sure label of any type within 3 frames. "
        "\"physical rule\" contacts are the second frames E1's rules retyped as \"other\".", "",
        *source_table(counts), "",
        "### Reviewed serves the pipeline did not propose", "",
        f"{len(missed)} of {len(labelled)} labelled dev serves had no proposed serve (C4's proposals); "
        f"{len(lost)} have none in today's logs.", "",
        "| Shot | Labelled serve | Proposed (C4) | In today's log |", "| --- | --- | --- | --- |",
        *[f"| {s['shot_id']} | {s['labelled']} | {s['proposed']} | {s['logged']} |" for s in serves], "",
        "### C4's and E1's rules against the answers", "",
        "Each candidate a rule made or retyped inside a reviewed dev rally, with the reviewer's answer to the "
        "proposal at that frame (\"none\": not a contact; the answers are to C4's proposals, before E1's rules). "
        "For E1's retypes, the rule was right when the answer is \"none\" or another type than the one removed, "
        "and its kept frame is the real one.", "",
        "Counts (rule, answer): " + "; ".join(f"{rule}, {answer}: {n}" for (rule, answer), n in sorted(by_rule.items())),
        "", *rule_table(rules), ""])


def replace_section(md_path: Path, section: str) -> None:
    """Put the section at the end of eval_dev.md, replacing an older one."""
    text = md_path.read_text().split(SECTION_MARK)[0].rstrip() + "\n\n"
    md_path.write_text(text + section)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--review-dir", type=Path, default=Path("data/review"))
    parser.add_argument("--rallies", type=Path, default=Path("data/derived/events/rallies"))
    parser.add_argument("--results", type=Path, default=Path("docs/results"))
    args = parser.parse_args()
    rallies = dev_rallies(args.labels_dir)
    proposals = json.loads((args.review_dir / "proposals.json").read_text())
    answers = dev_answers(args.review_dir / "answers.json", rallies)
    logs = [RallyLog.from_json(p.read_text()) for p in sorted(args.rallies.glob("shot_*.json"))]
    counts, rules = Counter(), []
    for rally in rallies:
        counts += type_source_scores(rally, logs)
        rules += checked_candidates(rally, answer_by_frame(proposals, answers[rally["shot_id"]], rally["shot_id"]))
    serves = serve_rows(rallies, proposals, logs)
    out = {"type_source": {f"{s}|{k}": n for (s, k), n in counts.items()}, "rules": rules, "serves": serves}
    (args.results / "dev_checks.json").write_text(json.dumps(out, indent=1) + "\n")
    section = markdown(counts, rules, serves, len(rallies))
    replace_section(args.results / "eval_dev.md", section)
    print(section)


if __name__ == "__main__":
    main()
