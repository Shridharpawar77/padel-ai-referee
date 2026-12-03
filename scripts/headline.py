"""Put the freeze commit and an eval-beside-dev headline table at the top of docs/results/eval.md.

Reads score_eval.py's two JSONs (docs/results/eval.json from the one eval run
on the frozen logs, docs/results/eval_dev.json) and writes nothing new about
either split: every number is copied, with its interval and counts. Running it
again replaces the block between HEAD_MARK and END_MARK.

Usage:
    python scripts/headline.py --freeze e89f7c5 [--eval docs/results/eval.json] [--dev docs/results/eval_dev.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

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
    if row is None:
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
    for kind, name in (("in_out", "In/out"), ("legality", "Serve legality")):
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


def block(freeze: str, eval_result: dict, dev_result: dict, eval_added: int) -> str:
    """The headline block: freeze commit, what is scored, a correction if needed, and the eval-beside-dev table."""
    ev, dv = rows(eval_result), rows(dev_result)
    correction = [] if eval_added else [
        "**Correction to the scorer's header below** (written by the one eval run, before this was found): it "
        "says missed bounces were added by hand. The eval labels hold no added contact (0 in 14 rallies; dev "
        "the same), so every recall below is recall among the pipeline's own proposals, and true detection "
        "recall is not measured here (`docs/results/error_analysis.md`, `docs/results/ball_models.md`). The "
        "scorer's wording now comes from the labels.", ""]
    lines = [HEAD_MARK, "",
             f"**Frozen pipeline: commit `{freeze}`.** The eval rallies were scored once, on the rally logs in "
             "`results/rallies/` written at that commit. Nothing was tuned on eval. Dev is shown beside eval; the "
             "contact model and the shot classifier were fitted on the dev labels, so dev numbers are in-sample.",
             "", *correction, "## Headline: eval beside dev", "",
             "Intervals are 95% bootstraps over rallies (Wilson for shots); counts in brackets.", "",
             "| Measure | Eval | Dev |", "| --- | --- | --- |"]
    lines += [f"| {name} | {ev[name]} | {dv.get(name, 'n/a')} |" for name in ev]
    return "\n".join(lines + ["", *product_lines(eval_result), END_MARK, ""])


def product_lines(result: dict) -> list[str]:
    """Which product the frozen system is, in the brief's terms (share of calls made, accuracy on them)."""
    report, threshold = result["report"], result["meta"]["threshold"]
    curve = {round(r["threshold"], 2): r for r in report["coverage"]["all calls"]}
    frozen, forced = curve[round(threshold, 2)], curve[0.0]
    real = {round(r["threshold"], 2): r for r in report["coverage_if_event_real"]["all calls"]}[round(threshold, 2)]
    return ["## Which product this is", "",
            f"The brief contrasts a system right 95% of the time on the 40% of calls it makes with one that answers "
            f"everything at 80%. At the frozen threshold ({threshold:.2f}) this one makes "
            f"{100 * frozen['coverage']:.0f}% of its {forced['calls_made']} eval calls: it defers every in/out and "
            f"serve call to a person. Answering everything by its leaning it would be right on "
            f"{100 * forced['accuracy']:.0f}%. The reason is the logged confidence, the call's own confidence times "
            f"P(real) of its bounce: the contact step rarely gives a bounce P(real) near 1. Given that the bounce "
            f"is real, the in/out geometry is overconfident instead: {real['calls_made']} calls clear "
            f"{threshold:.2f}, right on {100 * real['accuracy']:.0f}%. So we built a candidate generator with an "
            "honest abstain, not a referee.", "",
            f"Throughput: {result['meta'].get('speed') or 'see docs/results/speed.md'}", ""]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--freeze", required=True, help="the freeze commit")
    parser.add_argument("--eval", type=Path, default=Path("docs/results/eval.json"))
    parser.add_argument("--dev", type=Path, default=Path("docs/results/eval_dev.json"))
    parser.add_argument("--md", type=Path, default=Path("docs/results/eval.md"))
    args = parser.parse_args()
    text = args.md.read_text()
    if HEAD_MARK in text:
        text = text.split(HEAD_MARK)[0] + text.split(END_MARK)[1].lstrip("\n")
    title, rest = text.split("\n", 1)
    new = block(args.freeze, json.loads(args.eval.read_text()), json.loads(args.dev.read_text()),
                added_contacts(Path("labels/eval/rallies.json")))
    args.md.write_text(f"{title}\n\n{new}\n{rest.lstrip()}")
    print(new)


if __name__ == "__main__":
    main()
