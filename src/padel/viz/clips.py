"""Choose the demo clips by a fixed rule on the shot list.

The rule never looks at the ball track, the contacts or the calls, so the
demo cannot be picked to flatter the pipeline:
1. dev shots only (configs/splits.yaml), not straddling a block edge;
2. candidate live shots (session A's rule: pre-label live, or p_live at
   least padel.io.derived.LIVE_MIN_P);
3. a good court fit: the visual verdict in data/derived/court/summary.csv
   starts with "ok";
4. at least MIN_CLIP_SECONDS long;
then the MAIN_CLIPS longest are the demo clips and the next SPARE_CLIPS are spares.
"""

from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path

from padel.splits import split_for_span

# Shorter than 6 s is rarely a whole exchange: a viewer sees a hit or two, not a rally.
MIN_CLIP_SECONDS = 6.0
MAIN_CLIPS = 3
SPARE_CLIPS = 3
# summary.csv verdicts are "ok", "ok (montage)" or "not ok": the good ones start with "ok".
GOOD_COURT_VERDICT_PREFIX = "ok"

RULE_TEXT = (
    "dev live shots (pre-label live, or p_live >= 0.3), with a court fit whose visual verdict "
    "in data/derived/court/summary.csv starts with 'ok', at least 6 s long, not straddling a "
    "dev/eval block edge; the 3 longest are the clips, the next 3 are spares. "
    "Chosen without looking at the ball track, contacts or calls."
)


def read_court_verdicts(summary_csv: Path) -> dict[int, str]:
    """{shot_id: visual verdict} from session A's court summary.csv."""
    with Path(summary_csv).open() as f:
        return {int(row["shot_id"]): row["visual_verdict"] for row in csv.DictReader(f)}


def is_good_court_fit(verdict: str | None) -> bool:
    """True for "ok" and "ok (montage)"; False for "not ok" or no verdict."""
    return verdict is not None and verdict.startswith(GOOD_COURT_VERDICT_PREFIX)


def eligible_shots(shots: list[dict], live_ids: set[int], verdicts: dict[int, str], fps: Fraction) -> list[dict]:
    """Shots that pass the rule, longest first.

    shots: shots.json entries (start_frame, end_frame exclusive); live_ids:
    candidate live shot ids; fps: the source's exact frame rate. Returns
    {shot_id, start_frame, end_frame, seconds, split, court_verdict} dicts.
    """
    chosen = []
    for shot in shots:
        start, end = shot["start_frame"], shot["end_frame"]
        seconds = float((end - start) / fps)
        verdict = verdicts.get(shot["shot_id"])
        if (shot["shot_id"] in live_ids and split_for_span(start, end) == "dev"
                and is_good_court_fit(verdict) and seconds >= MIN_CLIP_SECONDS):
            chosen.append({"shot_id": shot["shot_id"], "start_frame": start, "end_frame": end,
                           "seconds": round(seconds, 2), "split": "dev", "court_verdict": verdict})
    # Ties (same length) go to the earlier shot, so the choice is deterministic.
    return sorted(chosen, key=lambda s: (-(s["end_frame"] - s["start_frame"]), s["shot_id"]))


def choose_clips(eligible: list[dict]) -> tuple[list[dict], list[dict]]:
    """(the MAIN_CLIPS demo clips, the next SPARE_CLIPS spares) from eligible_shots' list."""
    return eligible[:MAIN_CLIPS], eligible[MAIN_CLIPS:MAIN_CLIPS + SPARE_CLIPS]
