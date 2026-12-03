"""Per-rally counts for the eval report, 95% bootstrap intervals over rallies, and coverage curves.

How the rallies were labelled decides what is scored:
- missed bounces (floor, glass, mesh, net) were added on a second look at
  every rally (3 Dec); missed racket or body hits never were. So contact
  detection, and per-surface precision and recall, cover the bounce
  surfaces only: labelled bounces are matched to predicted contacts typed
  with a bounce surface;
- racket and player contacts get precision only, as a lower bound: a real
  hit nobody added counts as a false positive. No recall.
- the in/out answers mean "in front of or behind the service line", which is
  the padel rule for a serve's bounce only. So in/out is scored on serves,
  as the serve's "lands in box" check; rally bounces get only the check
  whose truth comes from the rally itself (padel.evaluation.in_out_checks);
- near and far halves: a label's side (the page set it from the clicked
  pixel through the homography for an added bounce; for a confirmed proposal
  it is the pipeline's guess, which the page could not change) and a
  prediction's logged side;
- unfinished rallies (end_frame null) are left out by the caller;
- a contact typed "other" means the reviewer could not tell what it was: it,
  and the prediction matched to it, are left out of every score, and counted.

Every number is a ratio of sums over rallies, so a bootstrap that resamples
rallies with replacement gives its 95% interval: the set is small and its
contacts are not independent within a rally.

Units: frames.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from padel.evaluation.events import contacts_in_span, match_contacts, serve_label_legality, without_unsure
from padel.evaluation.in_out_checks import play_continued
from padel.io.event_log import ABSTAIN, RallyLog
from padel.io.labels import SERVE_CHECKS

BOUNCE_SURFACES = ("floor", "glass", "mesh", "net")
HIT_SURFACES = ("racket", "player")
HALVES = ("near", "far")
# The scored calls: the four serve checks (lands_in_box is the serve's in/out) and the legality.
CALL_KINDS = (*SERVE_CHECKS, "legality")
BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_SEED = 0
# 0.00 first: answer every call by its leaning. A logged confidence is the
# call's own confidence times its event's p, so it can be under 0.5 and the
# 0.50 row is not "every call".
COVERAGE_THRESHOLDS = (0.0, *(round(t, 2) for t in np.arange(0.50, 1.0001, 0.05)))
# A contact is asserted when the learned contact step gives it P(real) of at
# least 0.5: more likely real than not. Every candidate stays in the rally log
# with its p, so detection is reported twice: the asserted contacts (the
# headline) and every logged candidate (the candidate stage's recall ceiling).
CONTACT_DECISION_P = 0.5
RELIABILITY_EDGES = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0)       # bins of a call's confidence in its leading answer


def matched_pairs(labels: list[dict], events: list, surfaces: tuple[str, ...]) -> tuple[list, list, list]:
    """Labels and predicted events of the given surfaces, and their (label, event) matches within tolerance."""
    labels = [c for c in labels if c["type"] in surfaces]
    events = [e for e in events if e.surface in surfaces]
    pairs = match_contacts([c["frame"] for c in labels], [e.frame for e in events])
    return labels, events, [(labels[i], events[j]) for i, j in pairs]


def contact_counts(rally: dict, logs: list[RallyLog], min_p: float = 0.0) -> tuple[Counter, list]:
    """One labelled rally's bounce and hit counts, and its matched bounce pairs (for the in/out calls).

    Unsure labels ("other") and the predictions matched to them are left out,
    and counted. Then only predicted contacts with p (P(real)) of at least
    min_p count as predictions.
    """
    events = contacts_in_span(logs, rally["start_frame"], rally["end_frame"])
    sure, events, dropped = without_unsure(rally["contacts"], events)
    events = [e for e in events if e.p >= min_p]
    counts = Counter(unsure_labelled=len(rally["contacts"]) - len(sure), unsure_predictions_dropped=dropped)
    labels, predicted, pairs = matched_pairs(sure, events, BOUNCE_SURFACES)
    counts.update(bounce_labelled=len(labels), bounce_predicted=len(predicted), bounce_matched=len(pairs))
    for surface in BOUNCE_SURFACES:
        counts[f"{surface}_labelled"] = sum(c["type"] == surface for c in labels)
        counts[f"{surface}_predicted"] = sum(e.surface == surface for e in predicted)
        counts[f"{surface}_tp"] = sum(label["type"] == event.surface == surface for label, event in pairs)
    # Per half, after the one matching above: recall by the label's side, precision by the prediction's side.
    for half in HALVES:
        counts[f"{half}_labelled"] = sum(c.get("side") == half for c in labels)
        counts[f"{half}_predicted"] = sum(e.side == half for e in predicted)
        counts[f"{half}_tp_labelled"] = sum(label.get("side") == half for label, _ in pairs)
        counts[f"{half}_tp_predicted"] = sum(event.side == half for _, event in pairs)
    _, hits, hit_pairs = matched_pairs(sure, events, HIT_SURFACES)
    for surface in HIT_SURFACES:
        counts[f"{surface}_predicted"] = sum(e.surface == surface for e in hits)
        counts[f"{surface}_tp"] = sum(label["type"] == event.surface == surface for label, event in hit_pairs)
    return counts, pairs


def serve_calls(rally: dict, log: RallyLog | None) -> dict[str, list]:
    """(call, truth) pairs of the four serve checks and the legality, where both sides have a serve.

    A predicted "let" counts as legal: the label has no let, and a let met all four checks.
    """
    out = {name: [] for name in (*SERVE_CHECKS, "legality")}
    event = log.serve() if log else None
    if rally.get("serve") is None or event is None:
        return out
    for name in SERVE_CHECKS:
        call, truth = event.call(name), rally["serve"]["checks"][name]
        if call is not None and truth != "unclear":
            out[name].append((call, truth == "yes"))
    verdict, truth = event.call("serve"), serve_label_legality(rally["serve"]["checks"])
    if verdict is not None and truth is not None:
        out["legality"].append((verdict, truth == "legal"))
    return out


def rally_record(rally: dict, log: RallyLog | None, logs: list[RallyLog]) -> dict:
    """Everything scored on one labelled rally: contact counts (asserted contacts, and every candidate), the
    serve calls as (call, truth is the first answer) pairs, and the in/out calls on labelled floor bounces the
    rally shows were in (another labelled contact follows), each paired with truth "in".

    The in/out answers are not used: they mean "in front of or behind the
    service line" (padel.evaluation.in_out_checks). In/out is taken on every
    matched candidate: its confidence already carries the contact's p.
    """
    counts, _ = contact_counts(rally, logs, CONTACT_DECISION_P)
    counts_all, pairs = contact_counts(rally, logs)
    known_in = [(event.call("in_out"), True) for label, event in pairs
                if label["type"] == "floor" and event.call("in_out") and play_continued(rally, label)]
    counts["serves_labelled"] = int(rally.get("serve") is not None)
    return {"counts": counts, "counts_all": counts_all, "calls": serve_calls(rally, log),
            "in_out_play_continued": known_in}


def call_counts(pairs: list) -> Counter:
    """n, calls made, correct calls made, abstentions, and correct leanings (every call answering by its p)."""
    made = [(c, t) for c, t in pairs if c.decision != ABSTAIN]
    return Counter(n=len(pairs), made=len(made), abstained=len(pairs) - len(made),
                   correct=sum(leading_is_right(c, t) for c, t in made),
                   forced_correct=sum(leading_is_right(c, t) for c, t in pairs))


def leading_is_right(call, truth_is_first: bool) -> bool:
    """Is the call's leading answer (p of the first answer at least 0.5) the labelled one?"""
    return (call.p >= 0.5) == truth_is_first


def ratio(numerator: float, denominator: float) -> float | None:
    """numerator / denominator, or None when nothing was counted."""
    return numerator / denominator if denominator else None


def bootstrap_interval(numerators: np.ndarray, denominators: np.ndarray, draws: np.ndarray) -> list | None:
    """95% interval of sum(numerators) / sum(denominators) over rallies resampled with replacement.

    numerators, denominators: one value per rally. draws: rally indices, one row per resample.
    Resamples with nothing to divide by are skipped.
    """
    num, den = numerators[draws].sum(axis=1), denominators[draws].sum(axis=1)
    values = num[den > 0] / den[den > 0]
    if len(values) == 0:
        return None
    return [round(float(np.percentile(values, 2.5)), 4), round(float(np.percentile(values, 97.5)), 4)]


def bootstrap_draws(n_rallies: int) -> np.ndarray:
    """BOOTSTRAP_DRAWS rows of n_rallies rally indices drawn with replacement (fixed seed)."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    return rng.integers(0, max(n_rallies, 1), size=(BOOTSTRAP_DRAWS, n_rallies))


def with_interval(per_rally: list[Counter], numerator: str, denominator: str, draws: np.ndarray) -> dict:
    """The ratio of two counts summed over rallies, its 95% bootstrap interval, and the counts."""
    num = np.array([c[numerator] for c in per_rally], dtype=float)
    den = np.array([c[denominator] for c in per_rally], dtype=float)
    return {"value": ratio(num.sum(), den.sum()), "ci95": bootstrap_interval(num, den, draws) if len(num) else None,
            "numerator": int(num.sum()), "denominator": int(den.sum())}


def bounce_scores(records: list[dict], draws: np.ndarray, key: str = "counts") -> dict:
    """Bounce detection (any bounce surface) and per-surface precision and recall, with intervals.
    key: "counts" (asserted contacts) or "counts_all" (every logged candidate)."""
    counts = [r[key] for r in records]
    out = {"detection": {"precision": with_interval(counts, "bounce_matched", "bounce_predicted", draws),
                         "recall": with_interval(counts, "bounce_matched", "bounce_labelled", draws)},
           "per_surface": {}}
    for surface in BOUNCE_SURFACES:
        out["per_surface"][surface] = {
            "labelled": sum(c[f"{surface}_labelled"] for c in counts),
            "predicted": sum(c[f"{surface}_predicted"] for c in counts),
            "precision": with_interval(counts, f"{surface}_tp", f"{surface}_predicted", draws),
            "recall": with_interval(counts, f"{surface}_tp", f"{surface}_labelled", draws)}
    out["per_half"] = {half: {"labelled": sum(c[f"{half}_labelled"] for c in counts),
                              "predicted": sum(c[f"{half}_predicted"] for c in counts),
                              "precision": with_interval(counts, f"{half}_tp_predicted", f"{half}_predicted", draws),
                              "recall": with_interval(counts, f"{half}_tp_labelled", f"{half}_labelled", draws)}
                       for half in HALVES}
    return out


def hit_scores(records: list[dict], draws: np.ndarray, key: str = "counts") -> dict:
    """Racket and player precision, a lower bound (missed hits were mostly not labelled), with intervals."""
    counts = [r[key] for r in records]
    return {surface: {"predicted": sum(c[f"{surface}_predicted"] for c in counts),
                      "precision_lower_bound": with_interval(counts, f"{surface}_tp", f"{surface}_predicted", draws)}
            for surface in HIT_SURFACES}


def call_kind_scores(records: list[dict], kind: str, draws: np.ndarray) -> dict:
    """One call type: accuracy on calls made and abstain rate (each with its interval), forced accuracy."""
    return call_pair_scores([r["calls"][kind] for r in records], draws)


def call_pair_scores(pairs_per_rally: list[list], draws: np.ndarray) -> dict:
    """Accuracy on calls made and abstain rate (each with its interval), forced accuracy, from each rally's
    (call, truth is the first answer) pairs."""
    per_rally = [call_counts(pairs) for pairs in pairs_per_rally]
    return {"n": sum(c["n"] for c in per_rally), "rallies_with_calls": sum(c["n"] > 0 for c in per_rally),
            "accuracy_on_calls_made": with_interval(per_rally, "correct", "made", draws),
            "abstain_rate": with_interval(per_rally, "abstained", "n", draws),
            "accuracy_if_forced": with_interval(per_rally, "forced_correct", "n", draws)}


def call_confidence(call, if_event_real: bool = False) -> float:
    """The call's stored confidence (its own confidence times its event's p), or, if_event_real, its
    confidence given that its event is real (stored in the evidence by padel.events.rally_builder)."""
    if if_event_real:
        return call.evidence.get("confidence_if_event_real", call.confidence)
    return call.confidence


def coverage_curve(pairs: list, thresholds=COVERAGE_THRESHOLDS, if_event_real: bool = False) -> list[dict]:
    """Accuracy against the share of calls made, as the confidence threshold moves.

    At threshold t a call is made when its confidence is at least t, and it
    answers with its leading answer. This shows the trade-off only: the
    frozen threshold stays where it is. if_event_real: use the confidence
    given that the event is real (as if a person had confirmed the bounce or
    the serve), which every scored call's event is.
    """
    rows = []
    for t in thresholds:
        made = [(c, truth) for c, truth in pairs if call_confidence(c, if_event_real) >= t]
        rows.append({"threshold": t, "coverage": ratio(len(made), len(pairs)),
                     "accuracy": ratio(sum(leading_is_right(c, truth) for c, truth in made), len(made)),
                     "calls_made": len(made)})
    return rows


def coverage_scores(records: list[dict], if_event_real: bool = False) -> dict:
    """Coverage curves per call type and for every two-answer call pooled."""
    kinds = list(records[0]["calls"]) if records else []
    curves = {kind: coverage_curve([p for r in records for p in r["calls"][kind]], if_event_real=if_event_real)
              for kind in kinds}
    curves["all calls"] = coverage_curve([p for r in records for kind in kinds for p in r["calls"][kind]],
                                         if_event_real=if_event_real)
    return curves


def reliability_bins(pairs: list, if_event_real: bool) -> list[dict]:
    """Reliability diagram rows: per confidence bin (RELIABILITY_EDGES, plus one bin below 0.5 if any call
    falls there), the calls in it, their mean confidence and the share whose leading answer was right."""
    confidence = np.array([call_confidence(c, if_event_real) for c, _ in pairs], dtype=float)
    right = np.array([leading_is_right(c, truth) for c, truth in pairs], dtype=float)
    edges = (0.0, *RELIABILITY_EDGES)
    rows = []
    for low, high in zip(edges[:-1], edges[1:]):
        inside = (confidence >= low) & ((confidence < high) | (high == 1.0))
        if inside.any():
            rows.append({"low": low, "high": high, "n": int(inside.sum()),
                         "mean_confidence": round(float(confidence[inside].mean()), 4),
                         "share_right": round(float(right[inside].mean()), 4)})
    return rows


def reliability_scores(records: list[dict]) -> dict:
    """Per call type: reliability bins of the stored confidence and of the confidence if the event is real."""
    kinds = list(records[0]["calls"]) if records else []
    return {kind: {"stored": reliability_bins([p for r in records for p in r["calls"][kind]], False),
                   "if_event_real": reliability_bins([p for r in records for p in r["calls"][kind]], True)}
            for kind in kinds}


def label_counts(records: list[dict]) -> dict:
    """What the labels hold: rallies, bounces per surface, serves (taken from the labels, never assumed)."""
    counts = [r["counts"] for r in records]
    return {"rallies": len(records), "serves": sum(c["serves_labelled"] for c in counts),
            "bounces": {s: sum(c[f"{s}_labelled"] for c in counts) for s in BOUNCE_SURFACES},
            "unsure_other": sum(c["unsure_labelled"] for c in counts),
            "predictions_left_out_with_unsure": sum(c["unsure_predictions_dropped"] for c in counts)}


def rally_report(labelled: list[dict], paired: dict, logs: list[RallyLog]) -> dict:
    """Every per-rally score with its 95% bootstrap interval, the coverage curves and the label counts.

    labelled: finished labelled rallies; paired: rally_id -> its matched predicted log (absent if none).
    """
    records = [rally_record(r, paired.get(r["rally_id"]), logs) for r in labelled]
    draws = bootstrap_draws(len(records))
    return {"label_counts": label_counts(records), "contact_decision_p": CONTACT_DECISION_P,
            "bounces": bounce_scores(records, draws), "hits": hit_scores(records, draws),
            "bounces_all_candidates": bounce_scores(records, draws, "counts_all"),
            "hits_all_candidates": hit_scores(records, draws, "counts_all"),
            "calls": {k: call_kind_scores(records, k, draws) for k in CALL_KINDS},
            "in_out_play_continued": call_pair_scores([r["in_out_play_continued"] for r in records], draws),
            "coverage": coverage_scores(records), "coverage_if_event_real": coverage_scores(records, True),
            "reliability": reliability_scores(records),
            "bootstrap": {"draws": BOOTSTRAP_DRAWS, "seed": BOOTSTRAP_SEED, "unit": "labelled rally"}}
