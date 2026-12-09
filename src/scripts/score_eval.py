"""Score predicted rally logs against the hand-labelled rallies of one split.

Reads every RallyLog JSON in --rallies (one file per rally, padel.io.event_log)
and docs/labels/<split>/rallies.json, and reports, with 95% bootstrap intervals
over rallies (padel.evaluation.rally_scores):
- rally segmentation (start and end frame error);
- bounce detection and per-surface precision and recall, bounce surfaces
  only (floor, glass, mesh, net), and per half: missed bounces were added on
  a second look at every rally, missed hits never were. The headline counts
  the contacts the system asserts (P(real) at least 0.5); a second table
  counts every logged candidate. The same bounce scores on the labels
  without the added bounces (the first labels) are kept beside them;
- racket and player precision, as a lower bound (an unlabelled real hit is a
  false positive), and no recall;
- the four serve checks (lands_in_box is the serve's in/out) and legality,
  and the rally outcome, each as accuracy on calls made with the abstain
  rate beside it, plus calibration (ECE, Brier, reliability bins) and a
  coverage curve (accuracy against the share of calls made as the threshold
  moves);
- in/out on rally bounces only where the rally itself gives the truth, and
  the label-only and label-free in/out checks of padel.evaluation.in_out_checks:
  the in/out answers mean "in front of or behind the service line", so they
  are never scored against the pipeline's rally in/out;
- the live-play shot classification, from docs/labels/shots_rotterdam.json and the
  classifier's output (--shots-pred), when both exist;
- the player proxies of docs/outputs/v1_0/players_proxy.json (src/scripts/player_proxies.py;
  there are no player labels);
- the end-to-end throughput line of docs/results/speed.md.
Unfinished labelled rallies (end_frame null) are left out and counted, and so
are contacts labelled "other" (the reviewer could not tell) with the
predictions matched to them. The
counts in the report are those the labels hold. Matching rules are in
padel.evaluation.events.

It prints the headline measures too (session P: a reviewer running the
README's command sees the numbers), the same cells as the table at the top of
docs/results/eval.md (src/scripts/headline.py's rows). The files it writes are
unchanged.

Scoring on eval is allowed; tuning on it is not. Nothing here feeds back
into a threshold or a model.

Usage:
    python src/scripts/score_eval.py --split eval [--rallies data/derived/events/rallies] [--write-md]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from padel.evaluation import events as score
from padel.evaluation.in_out_checks import out_calls_followed_by_play, serve_bounce_agreement
from padel.evaluation.meta import output_meta, sha256_of
from padel.evaluation.rally_scores import BOUNCE_SURFACES, CONTACT_DECISION_P, HALVES, rally_report
from padel.evaluation.shots import live_play_scores
from padel.events.decision import default_threshold
from padel.io.event_log import RallyLog
from padel.io.labels import load_json, load_rallies

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package; reuse headline.py's cells
from headline import rows as headline_rows  # noqa: E402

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
    paired = {rally["rally_id"]: log for rally, log in rally_pairs}
    pairs, label_count, considered = score.contact_pairs(labelled, logs)
    label_types = [c["type"] for r in labelled for c in r["contacts"] if c["type"] != score.UNSURE_TYPE]
    return {
        "rallies": score.segmentation_scores(rally_pairs, labelled),
        "report": rally_report(labelled, paired, logs),
        "first_labels": bounce_scores_with(labelled, paired, logs, score.without_added),
        "without_double_added": bounce_scores_with(labelled, paired, logs, score.without_double_added),
        "contacts": score.detection_scores(pairs, label_count, len(considered)),
        "surfaces": score.surface_scores(pairs, label_types, [e.surface for e in considered]),
        "serve": score.serve_scores(rally_pairs),
        "in_out_checks": {"serve_bounce_vs_lands_in_box": serve_bounce_agreement(labelled)},
        "outcome": score.outcome_scores(rally_pairs),
    }


def bounce_scores_with(labelled: list[dict], paired: dict, logs: list[RallyLog], keep) -> dict:
    """The bounce scores on the same rallies and logs with each rally's contacts filtered by keep(contacts):
    score.without_added gives the first labels (before the second look), score.without_double_added leaves
    out added bounces that double a labelled contact within the matching tolerance."""
    rallies = [{**r, "contacts": keep(r["contacts"])} for r in labelled]
    report = rally_report(rallies, paired, logs)
    left_out = sum(len(r["contacts"]) - len(k["contacts"]) for r, k in zip(labelled, rallies))
    return {"contacts_left_out": left_out, **{key: report[key] for key in
                                              ("label_counts", "bounces", "bounces_all_candidates")}}


def split_logs(logs: list[RallyLog], split: str) -> list[RallyLog]:
    """The rally logs of one split (the split each log's meta names)."""
    return [log for log in logs if log.meta.get("split") == split]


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
    return (f"{added} missed bounces were added by hand on a second look at every rally (3 Dec, after the first "
            "eval score; the pipeline unchanged); missed racket and body hits never were.")


def header_lines(result: dict, split: str, meta: dict) -> list[str]:
    """Title, provenance, what the labels hold, and how they limit what is scored."""
    counts, boot = result["report"]["label_counts"], result["report"]["bootstrap"]
    bounces = ", ".join(f"{n} {surface}" for surface, n in counts["bounces"].items())
    pipeline = (meta.get("prediction_meta") or {}).get("code_commit", "unknown")
    return [
        f"# Event scores on the {split} split", "",
        f"`src/scripts/score_eval.py` at {meta['created_utc']}, scorer commit `{meta['code_commit']}`; "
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
    """Any-surface detection, and the table per surface and per half, of one bounce report."""
    detection = bounces["detection"]
    rows = [*bounces["per_surface"].items(), *[(f"{half} half", s) for half, s in bounces.get("per_half", {}).items()]]
    return [f"Any bounce surface: precision {with_ci(detection['precision'])}, recall {with_ci(detection['recall'])}.",
            "", "| Surface or half | Labelled | Predicted | Precision [95%] (TP/predicted) | Recall [95%] (TP/labelled) |",
            "| --- | --- | --- | --- | --- |",
            *[f"| {name} | {s['labelled']} | {s['predicted']} | {with_ci(s['precision'])} | {with_ci(s['recall'])} |"
              for name, s in rows], ""]


def first_label_lines(result: dict) -> list[str]:
    """Bounce precision and recall on the first labels (no added bounces) beside the same on today's labels."""
    first, now = result.get("first_labels"), result["report"]
    if not first:
        return []
    lines = ["## Bounces: the first labels beside today's", "",
             "The first labels are today's without the bounces added on the second look; same rallies, logs and "
             "matching. Each cell: precision / recall.", "",
             "| Contacts | Surface or half | First labels | Today's labels |", "| --- | --- | --- | --- |"]
    for key, name in (("bounces", "asserted"), ("bounces_all_candidates", "every candidate")):
        groups = [("any", first[key]["detection"], now[key]["detection"]),
                  *[(s, first[key]["per_surface"][s], now[key]["per_surface"][s]) for s in BOUNCE_SURFACES],
                  *[(f"{h} half", first[key]["per_half"][h], now[key]["per_half"][h]) for h in HALVES]]
        lines += [f"| {name} | {g} | {with_ci(a['precision'])} / {with_ci(a['recall'])} | "
                  f"{with_ci(b['precision'])} / {with_ci(b['recall'])} |" for g, a, b in groups]
    double = result.get("without_double_added")
    if double:
        lines += ["", f"**Double labels:** {double['contacts_left_out']} added bounces lie within "
                      f"±{score.CONTACT_TOLERANCE_FRAMES} frames of a labelled contact of the same type, most likely "
                      "one event labelled twice (one prediction can match only one of them). Leaving them out, the "
                      f"bounce recall is {with_ci(double['bounces']['detection']['recall'])} asserted and "
                      f"{with_ci(double['bounces_all_candidates']['detection']['recall'])} every candidate, and the "
                      f"precision {with_ci(double['bounces']['detection']['precision'])} asserted. A sensitivity "
                      "check with a rule fixed before this run; the labels are not changed."]
    return lines + [""]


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


def call_name(kind: str) -> str:
    """The table name of a scored call."""
    return "serve: lands_in_box (the serve's in/out)" if kind == "lands_in_box" else f"serve: {kind}"


def call_lines(result: dict) -> list[str]:
    """Every call type with its abstain rate beside its accuracy, and the rally outcome."""
    calls, old = result["report"]["calls"], result["serve"]
    outcome = result["outcome"]
    return [
        "## Calls: accuracy on calls made, with the abstain rate beside it", "",
        "In/out is scored on serves only, as the serve's lands-in-box check: the in/out answers on floor bounces "
        "mean in front of or behind the service line, which is the padel rule for a serve's bounce only (next "
        "section).", "",
        "| Call | n | Rallies | Accuracy on calls made [95%] | Abstain rate [95%] | Accuracy if forced [95%] | ECE | "
        "Brier |", "| --- | --- | --- | --- | --- | --- | --- | --- |",
        *[call_row(call_name(kind), s, old[kind]) for kind, s in calls.items()], "",
        f"Rally outcome (who won the point): {outcome['n']} rallies with a labelled winner, {outcome['calls_made']} "
        f"calls made, accuracy on calls made {share(outcome['accuracy_on_calls_made'])}, abstain rate "
        f"{share(outcome['abstain_rate'])}.", "",
    ]


def in_out_lines(result: dict) -> list[str]:
    """In/out: what the labels can check, and the label-free check on the pipeline's own out calls."""
    serve = result["in_out_checks"]["serve_bounce_vs_lands_in_box"]
    known_in = result["report"]["in_out_play_continued"]
    lines = ["## In/out: what these labels can check", "",
             "The reviewer's in/out answer on a floor bounce means in front of the service line (in) or behind it "
             "(out). That is the padel rule for a serve's bounce; inside the court's lines a rally bounce is always "
             "in. So the pipeline's in/out (inside the 10 × 20 m lines) is never scored against those answers.", "",
             f"- **Serves:** in/out is the serve's lands-in-box check in the table above. Where the serve's bounce "
             f"(the first labelled contact after the hit, net aside) is a floor bounce with an in/out answer, that "
             f"answer agrees with the lands-in-box answer on {serve['agree']} of {serve['compared']} serves "
             f"({serve['serves_labelled']} labelled). The in/out answer cannot show a serve that lands in the wrong "
             "box across the centre line (rare).",
             "- **Rally bounces the rally shows were in:** a labelled floor bounce followed by another labelled "
             "contact was in (a bounce outside the lines ends the point). On those, the pipeline's in/out call "
             f"leans in on {with_ci(known_in['accuracy_if_forced'])}; abstain rate "
             f"{with_ci(known_in['abstain_rate'])}; accuracy on calls made {with_ci(known_in['accuracy_on_calls_made'])}. "
             "The truth is always \"in\" here, so this measures false \"out\" calls only.",
             "- **Whether each labelled position lies on the side of the service line its answer says** (a check of "
             "the court fit and of the clicks): `docs/results/in_out_labels.md` (it needs the homographies)."]
    checks = result["in_out_checks"].get("out_calls_followed_by_play")
    if checks:
        every, asserted = checks["every_floor_candidate"], checks["asserted_floor_contacts"]
        lines += [f"- **No labels needed:** of the {every['in_out_calls']} in/out calls on logged floor candidates "
                  f"in this split's rally logs, {every['leaning_out']} lean out, and {every['leaning_out_followed_by_play']} "
                  f"of those are followed by a contact the system asserts in the same log, which a ball out would "
                  f"have ended; {every['called_out']} were called out at the threshold. On the asserted floor "
                  f"contacts alone: {asserted['in_out_calls']} calls, {asserted['leaning_out']} lean out, "
                  f"{asserted['leaning_out_followed_by_play']} followed by play."]
    return lines + [""]


def coverage_lines(report: dict, threshold: float) -> list[str]:
    """The coverage curve of the serve calls pooled, with the stored confidence and with the confidence if the
    event is real, and the frozen threshold's point."""
    pooled = report["coverage"].get("all calls", [])
    real = report.get("coverage_if_event_real", {}).get("all calls", [])
    at = next((row for row in pooled if abs(row["threshold"] - threshold) < 1e-9), None)
    at_real = next((row for row in real if abs(row["threshold"] - threshold) < 1e-9), None)
    forced = pooled[0] if pooled else None
    lines = ["## Coverage: accuracy against the share of calls made", "",
             "Each row moves the confidence threshold; the frozen threshold stays at "
             f"{threshold:.2f}. Calls pooled: the four serve checks and legality (in/out on rally bounces is not "
             "scored against the labels, above). A call's stored confidence is its own confidence times P(real) "
             "of the serve it is about; every scored call is about a labelled (real) serve, so the last two "
             "columns also show the confidence given that the event is real (as if a person had confirmed it).", "",
             "| Threshold | All calls: share made | All calls: accuracy | "
             "If event real: share made | If event real: accuracy |",
             "| --- | --- | --- | --- | --- |"]
    lines += [f"| {a['threshold']:.2f} | {share(a['coverage'])} | {share(a['accuracy'])} | "
              f"{share(c['coverage'])} | {share(c['accuracy'])} |" for a, c in zip(pooled, real)]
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
    """The player proxies of one split (docs/outputs/v1_0/players_proxy.json), or a note that they are missing."""
    lines = ["## Players", "", "There are no player labels: these are proxies only."]
    row = (proxy or {}).get("per_split", {}).get(split)
    if row is None:
        return lines + ["docs/outputs/v1_0/players_proxy.json is missing: run src/scripts/player_proxies.py.", ""]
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
                      *contact_lines(result["report"]), *first_label_lines(result), *call_lines(result),
                      *in_out_lines(result), *coverage_lines(result["report"], meta["threshold"]),
                      *reliability_lines(result["report"]),
                      *confusion_lines(result["surfaces"]), *shot_lines(result.get("shots"), meta.get("speed")),
                      *player_lines(result.get("players"), split)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    # Rally logs only: other event outputs (scouting.json...) sit one folder up. --pred is the old name.
    parser.add_argument("--rallies", "--pred", dest="rallies", type=Path, default=Path("data/derived/events/rallies"))
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--shots-pred", type=Path, default=Path("docs/outputs/v1_0/shots_classified_dev.json"),
                        help="the live-play classifier's output (src/scripts/after_review.py; a frozen copy "
                             "in docs/outputs/v1_0/)")
    parser.add_argument("--players-proxy", type=Path, default=Path("docs/outputs/v1_0/players_proxy.json"),
                        help="src/scripts/player_proxies.py's output")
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
    result["in_out_checks"]["out_calls_followed_by_play"] = out_calls_followed_by_play(
        split_logs(logs, args.split), CONTACT_DECISION_P)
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
    print(f"{args.split}, logs in {args.rallies}:")
    for measure, value in headline_rows({"meta": meta, **result}).items():
        print(f"  {measure}: {value}")
    print(f"wrote {out}")
    if args.write_md:
        md_path = out.with_suffix(".md")
        md_path.write_text(markdown(result, args.split, meta))
        print(f"wrote {md_path}")


if __name__ == "__main__":
    main()
