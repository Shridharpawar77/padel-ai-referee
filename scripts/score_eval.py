"""Score predicted rally logs against the hand-labelled rallies of one split.

Reads every RallyLog JSON in --rallies (one file per rally, padel.io.event_log)
and labels/<split>/rallies.json, and reports, with 95% bootstrap intervals
over rallies (padel.evaluation.rally_scores):
- rally segmentation (start and end frame error);
- bounce detection and per-surface precision and recall, bounce surfaces
  only (floor, glass, mesh, net): the review added missed bounces but mostly
  not missed hits. The headline counts the contacts the system asserts
  (P(real) at least 0.5); a second table counts every logged candidate;
- racket and player precision, as a lower bound (an unlabelled real hit is a
  false positive), and no recall;
- in/out, the four serve checks and legality, and the rally outcome, each as
  accuracy on calls made with the abstain rate beside it, plus calibration
  (ECE, Brier, reliability bins) and a coverage curve (accuracy against the
  share of calls made as the threshold moves);
- the live-play shot classification, from labels/shots_rotterdam.json and the
  classifier's output (--shots-pred), when both exist;
- the player proxies of results/players_proxy.json (scripts/player_proxies.py;
  there are no player labels);
- the end-to-end throughput line of docs/results/speed.md.
Unfinished labelled rallies (end_frame null) are left out and counted, and so
are contacts labelled "other" (the reviewer could not tell) with the
predictions matched to them. The
counts in the report are those the labels hold. Matching rules are in
padel.evaluation.events.

Scoring on eval is allowed; tuning on it is not. Nothing here feeds back
into a threshold or a model.

Usage:
    python scripts/score_eval.py --split eval [--rallies data/derived/events/rallies] [--write-md]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.evaluation import events as score
from padel.evaluation.meta import output_meta, sha256_of
from padel.evaluation.rally_scores import BOUNCE_SURFACES, rally_report
from padel.evaluation.shots import live_play_scores
from padel.events.decision import default_threshold
from padel.io.event_log import RallyLog
from padel.io.labels import load_json, load_rallies

SPEED_MD = Path("docs/results/speed.md")
END_TO_END_MARK = "End to end"          # the line of speed.md that gives the end-to-end FPS


def load_logs(pred_dir: Path) -> tuple[list[RallyLog], list[str]]:
    """Every valid RallyLog in a folder, and a note for each file that failed validation."""
    logs, rejected = [], []
    for path in sorted(Path(pred_dir).glob("*.json")):
        log = RallyLog.from_json(path.read_text())
        problems = log.validate()
        if problems:
            rejected.append(f"{path.name}: {problems[0]}" + (f" (+{len(problems) - 1} more)" if len(problems) > 1 else ""))
        else:
            logs.append(log)
    return logs, rejected


def evaluate(labelled: list[dict], logs: list[RallyLog]) -> dict:
    """All the scores, from finished labelled rallies and predicted logs.

    "report" holds the scores the write-up uses (bounce surfaces only, hits
    as a precision lower bound, intervals). "contacts" and "surfaces" match
    every labelled type and are kept for the confusion matrix: their hit
    recall means nothing, because missed hits were mostly not labelled.
    """
    rally_pairs = score.match_rallies(labelled, logs)
    pairs, label_count, considered = score.contact_pairs(labelled, logs)
    label_types = [c["type"] for r in labelled for c in r["contacts"] if c["type"] != score.UNSURE_TYPE]
    return {
        "rallies": score.segmentation_scores(rally_pairs, labelled),
        "report": rally_report(labelled, {rally["rally_id"]: log for rally, log in rally_pairs}, logs),
        "contacts": score.detection_scores(pairs, label_count, len(considered)),
        "surfaces": score.surface_scores(pairs, label_types, [e.surface for e in considered]),
        "in_out": score.in_out_scores(pairs),
        "serve": score.serve_scores(rally_pairs),
        "outcome": score.outcome_scores(rally_pairs),
    }


def shot_scores(labels_dir: Path, classified_path: Path, split: str) -> dict | None:
    """Live-play classification on the split's labelled shots, or None if either file is missing."""
    labels_path = labels_dir / "shots_rotterdam.json"
    if not labels_path.exists() or not classified_path.exists():
        return None
    labelled = [e for e in load_json(labels_path)["shots"] if e["split"] == split]
    classified = load_json(classified_path)
    result = live_play_scores(labelled, classified["shots"])
    result["classifier"] = str(classified_path)
    result["note"] = ("in-sample: the classifier was trained on these dev shots; its dev out-of-fold score is in "
                      "the classifier's meta" if split == "dev" else "held out: never trained on")
    result["dev_out_of_fold"] = classified.get("meta", {}).get("dev_out_of_fold")
    return result


def speed_line(path: Path = SPEED_MD) -> str | None:
    """The end-to-end throughput sentence of docs/results/speed.md, or None."""
    if not path.exists():
        return None
    return next((line.strip() for line in path.read_text().splitlines() if END_TO_END_MARK in line), None)


def share(value: float | None) -> str:
    """0.873 -> "87.3%"; None -> "n/a"."""
    return "n/a" if value is None else f"{100 * value:.1f}%"


def with_ci(s: dict) -> str:
    """A ratio with its interval and counts: "87.5% [70.0, 96.0] (7/8)"."""
    ci = "" if not s["ci95"] else f" [{100 * s['ci95'][0]:.1f}, {100 * s['ci95'][1]:.1f}]"
    return f"{share(s['value'])}{ci} ({s['numerator']}/{s['denominator']})"


def calibration_cells(s: dict) -> str:
    """ECE and Brier cells of a call row."""
    cal = s.get("calibration", {})
    ece = "n/a" if cal.get("ece") is None else f"{cal['ece']:.3f}"
    brier = "n/a" if cal.get("brier") is None else f"{cal['brier']:.3f}"
    return f"{ece} | {brier}"


def call_row(name: str, s: dict, old: dict) -> str:
    """Markdown row: n, rallies, accuracy on calls made and abstain rate (with intervals), forced, ECE, Brier."""
    return (f"| {name} | {s['n']} | {s['rallies_with_calls']} | {with_ci(s['accuracy_on_calls_made'])} | "
            f"{with_ci(s['abstain_rate'])} | {with_ci(s['accuracy_if_forced'])} | {calibration_cells(old)} |")


def added_sentence(added: int) -> str:
    """What the labels say about missed contacts, from how many were added by hand (source "added")."""
    if added == 0:
        return ("No missed contact was added by hand, so every labelled contact is a proposal and every recall is "
                "recall among the pipeline's own proposals.")
    return f"{added} missed contacts were added by hand (bounces mostly; missed racket and body hits mostly not)."


def header_lines(result: dict, split: str, meta: dict) -> list[str]:
    """Title, provenance, what the labels hold, and how they limit what is scored."""
    counts, boot = result["report"]["label_counts"], result["report"]["bootstrap"]
    bounces = ", ".join(f"{n} {surface}" for surface, n in counts["bounces"].items())
    pipeline = (meta.get("prediction_meta") or {}).get("code_commit", "unknown")
    return [
        f"# Event scores on the {split} split", "",
        f"`scripts/score_eval.py` at {meta['created_utc']}, scorer commit `{meta['code_commit']}`; "
        f"{meta['predicted_logs']} rally logs from `{meta['rallies_dir']}` (pipeline commit `{pipeline}`).", "",
        f"**Labels:** {counts['rallies']} finished labelled rallies ({meta['unfinished_labelled_rallies']} unfinished "
        f"left out), with {bounces} contacts and {counts['serves']} serves. {counts['unsure_other']} contacts "
        f"labelled \"other\" (the reviewer could not tell) are left out of every score, with the "
        f"{counts['predictions_left_out_with_unsure']} predictions matched to them. Intervals are 95% bootstrap intervals "
        f"over the {counts['rallies']} rallies ({boot['draws']} resamples, seed {boot['seed']}); counts are in "
        "brackets.", "",
        "**How the labels limit the scores:** the labels are model-assisted (the pipeline proposed, a person "
        f"confirmed or corrected each item). {added_sentence(meta.get('added_contacts', 0))} So detection covers "
        "the bounce surfaces only, and racket and player contacts get a precision that is a lower bound (a real "
        "hit nobody added counts as false), and no recall.", "",
    ]


def segmentation_lines(seg: dict) -> list[str]:
    """Rally start and end errors."""
    return [
        "## Rally segmentation", "",
        f"Matched {seg['matched']} of {seg['labelled_rallies']} labelled rallies. Start error (frames): median "
        f"{seg['start_error_frames']['median']}, mean {seg['start_error_frames']['mean']} "
        f"(n={seg['start_error_frames']['n']}). End error: median {seg['end_error_frames']['median']}, mean "
        f"{seg['end_error_frames']['mean']} (n={seg['end_error_frames']['n']}).", "",
    ]


def bounce_table(bounces: dict) -> list[str]:
    """Any-surface detection and the per-surface table of one bounce report."""
    detection = bounces["detection"]
    return [f"Any bounce surface: precision {with_ci(detection['precision'])}, recall {with_ci(detection['recall'])}.",
            "", "| Surface | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |",
            "| --- | --- | --- | --- | --- |",
            *[f"| {name} | {s['labelled']} | {s['predicted']} | {with_ci(s['precision'])} | {with_ci(s['recall'])} |"
              for name, s in bounces["per_surface"].items()], ""]


def hit_table(hits: dict) -> list[str]:
    """Racket and player precision (a lower bound)."""
    return ["| Type | Predicted | Precision, lower bound [95%] |", "| --- | --- | --- |",
            *[f"| {name} | {s['predicted']} | {with_ci(s['precision_lower_bound'])} |" for name, s in hits.items()], ""]


def contact_lines(report: dict) -> list[str]:
    """Bounce detection per surface, and racket and player precision (a lower bound): the asserted contacts,
    then every logged candidate."""
    p = report["contact_decision_p"]
    return [
        f"## Bounce detection: {', '.join(BOUNCE_SURFACES)} (matched within ±{score.CONTACT_TOLERANCE_FRAMES} "
        "frames)", "",
        f"Contacts the system asserts: P(real) at least {p} from the dev-fitted contact model.", "",
        *bounce_table(report["bounces"]),
        "Every logged candidate, whatever its P(real) (the candidate stage's recall ceiling):", "",
        *bounce_table(report["bounces_all_candidates"]),
        "## Racket and player contacts: precision only, a lower bound", "",
        f"Asserted (P(real) at least {p}):", "", *hit_table(report["hits"]),
        "Every logged candidate:", "", *hit_table(report["hits_all_candidates"]),
    ]


def call_lines(result: dict) -> list[str]:
    """Every call type with its abstain rate beside its accuracy, and the rally outcome."""
    calls, old = result["report"]["calls"], {"in_out": result["in_out"], **result["serve"]}
    outcome = result["outcome"]
    return [
        "## Calls: accuracy on calls made, with the abstain rate beside it", "",
        "| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | "
        "Brier |", "| --- | --- | --- | --- | --- | --- | --- | --- |",
        *[call_row("in/out" if kind == "in_out" else f"serve: {kind}", s, old[kind]) for kind, s in calls.items()], "",
        f"Rally outcome (who won the point): {outcome['n']} rallies with a labelled winner, {outcome['calls_made']} "
        f"calls made, accuracy on calls made {share(outcome['accuracy_on_calls_made'])}, abstain rate "
        f"{share(outcome['abstain_rate'])}.", "",
    ]


def coverage_lines(report: dict, threshold: float) -> list[str]:
    """The coverage curves of all calls pooled and of in/out, with the stored confidence and with the confidence
    if the event is real, and the frozen threshold's point."""
    pooled, in_out = report["coverage"].get("all calls", []), report["coverage"].get("in_out", [])
    real = report.get("coverage_if_event_real", {}).get("all calls", [])
    at = next((row for row in pooled if abs(row["threshold"] - threshold) < 1e-9), None)
    at_real = next((row for row in real if abs(row["threshold"] - threshold) < 1e-9), None)
    forced = pooled[0] if pooled else None
    lines = ["## Coverage: accuracy against the share of calls made", "",
             "Each row moves the confidence threshold; the frozen threshold stays at "
             f"{threshold:.2f}. Calls pooled: in/out, the four serve checks and legality. A call's stored "
             "confidence is its own confidence times P(real) of the bounce or serve it is about; every scored "
             "call is about a labelled (real) event, so the last two columns also show the confidence given "
             "that the event is real (as if a person had confirmed it).", "",
             "| Threshold | All calls: share made | All calls: accuracy | In/out: share made | In/out: accuracy | "
             "If event real, all calls: share made | If event real: accuracy |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {a['threshold']:.2f} | {share(a['coverage'])} | {share(a['accuracy'])} | {share(b['coverage'])} | "
              f"{share(b['accuracy'])} | {share(c['coverage'])} | {share(c['accuracy'])} |"
              for a, b, c in zip(pooled, in_out, real)]
    if at and forced:
        lines += ["", f"At the frozen threshold the system makes {share(at['coverage'])} of its calls and is right on "
                      f"{share(at['accuracy'])} of them; answering every call it would be right on "
                      f"{share(forced['accuracy'])}."]
    if at_real:
        lines += [f"Given that the event is real, it would make {share(at_real['coverage'])} of its calls at the "
                  f"same threshold, right on {share(at_real['accuracy'])}."]
    return lines + [""]


def reliability_lines(report: dict) -> list[str]:
    """Reliability rows per call type: confidence bin, calls, mean confidence, share right; both confidences."""
    lines = ["## Reliability per call type", "",
             "Per bin of the confidence in the leading answer: calls, mean confidence, share whose leading answer "
             "was right. Stored: the logged confidence; if real: given that the event is real.", "",
             "| Call | Confidence | Bin | Calls | Mean confidence | Share right |", "| --- | --- | --- | --- | --- | --- |"]
    for kind, both in report.get("reliability", {}).items():
        for which, rows in both.items():
            lines += [f"| {kind} | {which} | {r['low']:.1f}-{r['high']:.1f} | {r['n']} | {r['mean_confidence']:.2f} | "
                      f"{share(r['share_right'])} |" for r in rows]
    return lines + [""]


def confusion_lines(surfaces: dict) -> list[str]:
    """Matched contacts of every labelled type against the predicted type (rows labelled)."""
    confusion = surfaces["confusion"]
    header = "| Labelled / predicted | " + " | ".join(confusion["columns_predicted"]) + " |"
    return ["## Type confusion of matched contacts (every labelled type)", "", header,
            "| --- " * (len(confusion["columns_predicted"]) + 1) + "|",
            *[f"| {name} | " + " | ".join(str(n) for n in row) + " |"
              for name, row in zip(confusion["rows_labelled"], confusion["counts"])], ""]


def interval_text(shots: dict, name: str) -> str:
    """" [a, b]" in percent from a Wilson interval in the shot scores, or "" when there is none."""
    interval = shots[f"{name}_ci95"]
    return "" if not interval else f" [{100 * interval[0]:.1f}, {100 * interval[1]:.1f}]"


def player_lines(proxy: dict | None, split: str) -> list[str]:
    """The player proxies of one split (results/players_proxy.json), or a note that they are missing."""
    lines = ["## Players", "", "There are no player labels: these are proxies only."]
    row = (proxy or {}).get("per_split", {}).get(split)
    if row is None:
        return lines + ["results/players_proxy.json is missing: run scripts/player_proxies.py.", ""]
    return lines + ["", f"Over the {row['frames']} frames of the {row['shots']} {split} rally logs' spans, "
                        f"{share(row['share_two_per_half'])} have exactly two players on each half "
                        f"({share(row['share_fewer_than_four'])} have fewer than four). A frame with two players "
                        "per half is needed for a right answer, not proof of one.", "",
                    f"ID switches seen in QA: {proxy['qa_id_switches']}.", ""]


def shot_lines(shots: dict | None, speed: str | None) -> list[str]:
    """Live-play shot classification and the throughput."""
    lines = ["## Live-play shot classification", ""]
    if shots is None:
        lines.append("Not scored: the shot labels or the classifier's output is missing.")
    else:
        lines.append(f"{shots['shots']} labelled shots ({shots['labelled_live']} live; {shots['note']}): accuracy "
                     f"{share(shots['accuracy'])}{interval_text(shots, 'accuracy')}, live precision "
                     f"{share(shots['precision_live'])}{interval_text(shots, 'precision_live')}, live recall "
                     f"{share(shots['recall_live'])}{interval_text(shots, 'recall_live')} (95% Wilson intervals).")
    lines += ["", "## Throughput", "", speed or "docs/results/speed.md has no end-to-end line.", ""]
    return lines


def markdown(result: dict, split: str, meta: dict) -> str:
    """docs/results/eval_<split>.md."""
    return "\n".join([*header_lines(result, split, meta), *segmentation_lines(result["rallies"]),
                      *contact_lines(result["report"]), *call_lines(result),
                      *coverage_lines(result["report"], meta["threshold"]), *reliability_lines(result["report"]),
                      *confusion_lines(result["surfaces"]), *shot_lines(result.get("shots"), meta.get("speed")),
                      *player_lines(result.get("players"), split)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    # Rally logs only: other event outputs (scouting.json...) sit one folder up. --pred is the old name.
    parser.add_argument("--rallies", "--pred", dest="rallies", type=Path, default=Path("data/derived/events/rallies"))
    parser.add_argument("--labels-dir", type=Path, default=Path("labels"))
    parser.add_argument("--shots-pred", type=Path, default=Path("results/shots_classified_dev.json"),
                        help="the live-play classifier's output (scripts/after_review.py; a frozen copy in results/)")
    parser.add_argument("--players-proxy", type=Path, default=Path("results/players_proxy.json"),
                        help="scripts/player_proxies.py's output")
    parser.add_argument("--out", type=Path, help="JSON to write (default docs/results/eval_<split>.json)")
    parser.add_argument("--write-md", action="store_true", help="also write docs/results/eval_<split>.md")
    args = parser.parse_args()

    labels_path = args.labels_dir / args.split / "rallies.json"
    rallies = load_rallies(labels_path)["rallies"]
    finished = [r for r in rallies if r["end_frame"] is not None]
    logs, rejected = load_logs(args.rallies)
    for note in rejected:
        print(f"WARNING: skipped invalid log {note}")
    result = evaluate(finished, logs)
    result["shots"] = shot_scores(args.labels_dir, args.shots_pred, args.split)
    result["players"] = load_json(args.players_proxy) if args.players_proxy.exists() else None
    meta = output_meta(labels={"path": str(labels_path), "sha256": sha256_of(labels_path)},
                       rallies_dir=str(args.rallies), predicted_logs=len(logs), rejected_logs=rejected,
                       unfinished_labelled_rallies=len(rallies) - len(finished), threshold=default_threshold(),
                       added_contacts=sum(c.get("source") == "added" for r in finished for c in r["contacts"]),
                       speed=speed_line(), prediction_meta=logs[0].meta if logs else None)
    out = args.out or Path("docs/results") / f"eval_{args.split}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"meta": meta, **result}, indent=1) + "\n")
    print(f"wrote {out}")
    if args.write_md:
        md_path = out.with_suffix(".md")
        md_path.write_text(markdown(result, args.split, meta))
        print(f"wrote {md_path}")


if __name__ == "__main__":
    main()
