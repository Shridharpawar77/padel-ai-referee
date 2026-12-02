# Day 2 report, session C4 (far-side bounces, fixes from the demo)

Wednesday 2 Dec 2026, from 16:25 (UTC+4). Plan: `~/padel-overnight/overnight-C4.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C4").
Failures and assumptions: `LIMITATIONS.md` (entries dated "2026-12-02 (session C4)").

No labels exist yet, so **nothing below is an accuracy number**. Every
"what I saw" is my own look at dev shots, for development only. Eval shots
were only run through the pipeline, never looked at.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Measure the gap | done | table below, `data/qa/events/c4/counts_per_half.csv` |
| 2 | Find the far-side bounces | first version done (4 on dev) | `src/padel/events/rally_structure.py`, `far_bounces.py`, `scripts/qa_far_bounces.py` |
| 3 | Fixes from the demo report | not started | |
| 4 | Re-run and wire it in | not started | |
| 5 | Report and finish | not started | |
