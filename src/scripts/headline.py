"""Put the freeze commit and an eval-beside-dev headline table at the top of docs/results/eval.md.

Reads score_eval.py's two JSONs (docs/results/eval.json from the one eval run
on the frozen logs, docs/results/eval_dev.json) and writes nothing new about
either split: every number is copied, with its interval and counts. Running it
again replaces the block between HEAD_MARK and END_MARK.

After the second look (3 Dec) it also says the labels were corrected, links
the first score (--first), and puts the bounce scores on the first labels
beside today's (both from the same scorer run: see score_eval.py).

Usage:
    python src/scripts/headline.py --freeze e89f7c5 [--eval docs/results/eval.json] [--dev docs/results/eval_dev.json]
                               [--first docs/results/eval_first_labels.md]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

# The marker is matched in the committed eval.md files, so it keeps the path it was written with (before session
# W's move).
HEAD_MARK = "<!-- headline: scripts/headline.py -->"
END_MARK = "<!-- end of headline -->"


def cell(s: dict | None) -> str:
    """"72.2% [52.4, 91.7] (13/18)" from a ratio with its interval, or "n/a"."""
    if not s or s.get("value") is None:
        return f"n/a ({s['numerator']}/{s['denominator']})" if s else "n/a"
    ci = f" [{100 * s['ci95'][0]:.1f}, {100 * s['ci95'][1]:.1f}]" if s.get("ci95") else ""
    return f"{100 * s['value']:.1f}%{ci} ({s['numerator']}/{s['denominator']})"


def at_threshold(curve: list[dict], t: float) -> str:
    """"share made, accuracy (calls)" at threshold t of a coverage curve."""
    row = next((r for r in curve if abs(r["threshold"] - t) < 1e-9), None)
    if row is None or row["coverage"] is None:          # no call to cover (a split with no calls at all)
        return "n/a"
    accuracy = "n/a" if row["accuracy"] is None else f"{100 * row['accuracy']:.1f}%"
    return f"{100 * row['coverage']:.1f}% made, right on {accuracy} ({row['calls_made']} calls)"


def rows(result: dict) -> dict[str, str]:
    """The headline measures of one split, as table cells."""
    report, threshold = result["report"], result["meta"]["threshold"]
    labels, calls = report["label_counts"], report["calls"]
    seg = result["rallies"]
    shots = result.get("shots") or {}
    out = {
        "Finished labelled rallies (unfinished left out)":
            f"{labels['rallies']} ({result['meta']['unfinished_labelled_rallies']})",
        "Labelled bounces: floor, glass, mesh, net": ", ".join(str(n) for n in labels["bounces"].values()),
        "Labelled serves; \"other\" (can't tell) contacts left out": f"{labels['serves']}; {labels['unsure_other']}",
        "Bounce precision, asserted (P(real) >= 0.5)": cell(report["bounces"]["detection"]["precision"]),
        "Bounce recall, asserted": cell(report["bounces"]["detection"]["recall"]),
        "Bounce precision, every candidate": cell(report["bounces_all_candidates"]["detection"]["precision"]),
        "Bounce recall, every candidate": cell(report["bounces_all_candidates"]["detection"]["recall"]),
    }
    for surface in ("floor", "glass", "mesh", "net"):
        s = report["bounces"]["per_surface"][surface]
        a = report["bounces_all_candidates"]["per_surface"][surface]
        out[f"{surface}: precision / recall, asserted"] = f"{cell(s['precision'])} / {cell(s['recall'])}"
        out[f"{surface}: precision / recall, every candidate"] = f"{cell(a['precision'])} / {cell(a['recall'])}"
    out["Racket precision, a lower bound (asserted)"] = cell(report["hits"]["racket"]["precision_lower_bound"])
    for kind, name in (("lands_in_box", "In/out, serves only (the serve's lands-in-box check)"),
                       ("legality", "Serve legality")):
        c = calls[kind]
        out[f"{name}: accuracy on calls made"] = cell(c["accuracy_on_calls_made"])
        out[f"{name}: abstain rate"] = cell(c["abstain_rate"])
        out[f"{name}: accuracy if every call answered"] = cell(c["accuracy_if_forced"])
    out[f"All calls at the frozen threshold {threshold:.2f}"] = at_threshold(report["coverage"]["all calls"], threshold)
    out["All calls answered by their leaning"] = at_threshold(report["coverage"]["all calls"], 0.0)
    out[f"All calls at {threshold:.2f} if the event is real"] = at_threshold(
        report["coverage_if_event_real"]["all calls"], threshold)
    out["Rally start error, median frames (n)"] = f"{seg['start_error_frames']['median']} (n={seg['start_error_frames']['n']})"
    out["Rally end error, median frames (n)"] = f"{seg['end_error_frames']['median']} (n={seg['end_error_frames']['n']})"
    if shots:
        out["Live-play shot classification accuracy"] = (
            f"{100 * shots['accuracy']:.1f}% [{100 * shots['accuracy_ci95'][0]:.1f}, "
            f"{100 * shots['accuracy_ci95'][1]:.1f}] ({shots['shots']} shots){' in-sample' if 'in-sample' in shots['note'] else ''}")
    return out


def added_contacts(labels_path: Path) -> int:
    """Contacts the review added by hand (source "added") in a split's finished labelled rallies."""
    rallies = json.loads(labels_path.read_text())["rallies"]
    return sum(c.get("source") == "added" for r in rallies if r["end_frame"] is not None for c in r["contacts"])


def labels_lines(eval_added: int, first_md: str | None) -> list[str]:
    """What the labels are: corrected after the first score (with its link), or the old correction."""
    if eval_added and first_md:
        return [f"**Labels corrected after the freeze: {eval_added} missed bounces added on a second look (3 Dec), "
                "pipeline unchanged.** The reviewer reopened every finished rally and added the floor, glass, mesh "
                "and net contacts the pipeline had not proposed (never racket or player hits); eval was scored once "
                "more, with the same frozen logs and the same scorer. The first score, from labels with no missed "
                f"bounce: [`{Path(first_md).name}`]({Path(first_md).name}). In/out is now scored on serves only: "
                "the reviewer's in/out answers mean in front of or behind the service line.", ""]
    if eval_added:
        return []
    return ["**Correction to the scorer's header below** (written by the one eval run, before this was found): it "
            "says missed bounces were added by hand. The eval labels hold no added contact (0 in 14 rallies; dev "
            "the same), so every recall below is recall among the pipeline's own proposals, and true detection "
            "recall is not measured here (`docs/results/error_analysis.md`, `docs/results/ball_models.md`). The "
            "scorer's wording now comes from the labels.", ""]


def pct(value: float | None) -> str:
    """0.873 -> "87%"; None -> "n/a"."""
    return "n/a" if value is None else f"{100 * value:.0f}%"


def p_r(s: dict) -> str:
    """"precision / recall" cells of one group, each with its interval and counts."""
    return f"{cell(s['precision'])} / {cell(s['recall'])}"


def comparison_lines(eval_result: dict, dev_result: dict) -> list[str]:
    """Bounce precision / recall on the first labels (without the added bounces) beside today's, eval and dev,
    per surface and per half, for the asserted contacts and for every candidate."""
    if "first_labels" not in eval_result:
        return []
    lines = ["## The first labels beside today's", "",
             "Same frozen logs, same scorer, same matching; the first labels are today's without the bounces "
             "added on the second look. Each cell: precision / recall, 95% interval, counts.", "",
             "| Contacts | Group | Eval, first labels | Eval, today | Dev, first labels | Dev, today |",
             "| --- | --- | --- | --- | --- | --- |"]
    for key, name in (("bounces", "asserted"), ("bounces_all_candidates", "every candidate")):
        for group in ("any", "floor", "glass", "mesh", "net", "near half", "far half"):
            cells = []
            for result in (eval_result, dev_result):
                for report in (result["first_labels"], result["report"]):
                    b = report[key]
                    s = (b["detection"] if group == "any" else b["per_half"][group.split()[0]] if "half" in group
                         else b["per_surface"][group])
                    cells.append(p_r(s))
            lines.append(f"| {name} | {group} | " + " | ".join(cells) + " |")
    return lines + [""]


def block(freeze: str, eval_result: dict, dev_result: dict, eval_added: int, first_md: str | None = None) -> str:
    """The headline block: freeze commit, what the labels are, the eval-beside-dev table, and the first labels
    beside today's."""
    ev, dv = rows(eval_result), rows(dev_result)
    lines = [HEAD_MARK, "",
             f"**Frozen pipeline: commit `{freeze}`.** The eval rallies were scored on the rally logs in "
             "`docs/outputs/v1_0/rallies/` written at that commit. Nothing was tuned on eval. Dev is shown "
             "beside eval; the "
             "contact model and the shot classifier were fitted on the dev labels, so dev numbers are in-sample.",
             "", *labels_lines(eval_added, first_md), "## Headline: eval beside dev", "",
             "Intervals are 95% bootstraps over rallies (Wilson for shots); counts in brackets.", "",
             "| Measure | Eval | Dev |", "| --- | --- | --- |"]
    lines += [f"| {name} | {ev[name]} | {dv.get(name, 'n/a')} |" for name in ev]
    return "\n".join(lines + ["", *comparison_lines(eval_result, dev_result), *product_lines(eval_result),
                              END_MARK, ""])


def product_lines(result: dict) -> list[str]:
    """Which product the frozen system is, in the brief's terms (share of calls made, accuracy on them)."""
    report, threshold = result["report"], result["meta"]["threshold"]
    curve = {round(r["threshold"], 2): r for r in report["coverage"]["all calls"]}
    frozen, forced = curve[round(threshold, 2)], curve[0.0]
    real = {round(r["threshold"], 2): r for r in report["coverage_if_event_real"]["all calls"]}[round(threshold, 2)]
    asserted = report["bounces"]["detection"]
    every = report["bounces_all_candidates"]["detection"]
    return ["## Which product this is", "",
            f"The brief contrasts a system right 95% of the time on the 40% of calls it makes with one that answers "
            f"everything at 80%. The calls the labels can score are the serve's four checks and its legality "
            f"({forced['calls_made']} eval calls; in/out on rally bounces is not scored against the labels). At the "
            f"frozen threshold ({threshold:.2f}) the system makes {pct(frozen['coverage'])} of them; answering "
            f"everything by its leaning it would be right on {pct(forced['accuracy'])}. Given that the serve is "
            f"real, {real['calls_made']} calls clear {threshold:.2f}, right on {pct(real['accuracy'])}. The bounces "
            f"it asserts are right {pct(asserted['precision']['value'])} of the time but are "
            f"{pct(asserted['recall']['value'])} of the labelled bounces, and every candidate together finds "
            f"{pct(every['recall']['value'])}. So we built a contact proposer with an honest abstain, not a "
            "referee.", "",
            f"Throughput: {result['meta'].get('speed') or 'see docs/results/speed.md'}", ""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--freeze", required=True, help="the freeze commit")
    parser.add_argument("--eval", type=Path, default=Path("docs/results/eval.json"))
    parser.add_argument("--dev", type=Path, default=Path("docs/results/eval_dev.json"))
    parser.add_argument("--md", type=Path, default=Path("docs/results/eval.md"))
    parser.add_argument("--first", help="the first score's markdown, linked when the labels were corrected since")
    args = parser.parse_args()
    text = args.md.read_text()
    if HEAD_MARK in text:
        text = text.split(HEAD_MARK)[0] + text.split(END_MARK)[1].lstrip("\n")
    title, rest = text.split("\n", 1)
    new = block(args.freeze, json.loads(args.eval.read_text()), json.loads(args.dev.read_text()),
                added_contacts(Path("docs/labels/eval/rallies.json")), args.first)
    args.md.write_text(f"{title}\n\n{new}\n{rest.lstrip()}")
    print(new)


if __name__ == "__main__":
    main()
