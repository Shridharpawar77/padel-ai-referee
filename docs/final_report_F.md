# Final report, session F (Thursday 3 Dec 2026, night: the second look, in/out on serves, the last fixes)

Brief: `~/padel-overnight/overnight-F.md`. Decisions with reasons:
`docs/decisions.md`, section "2026-12-03, session F". New failures:
`LIMITATIONS.md`, entries dated "2026-12-03 (session F)".

**Frozen pipeline: commit `e89f7c5`** (unchanged tonight). Started 21:26
(UTC+4); E.done was already there, the second look's page was closed, the
working tree was clean.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Start checks | done: main, right folder; E.done present; nothing on port 8001; tree clean | |
| 1 | Bring in the second look | done: merged (19 rallies, all finished, 154 added, ok); 116 added bounces inside the labelled rallies (22 dev, 94 eval), 38 outside the spans; review page updated (sha matched), node test passes | `labels/`, `review/review.js`, `docs/results/second_look.md` |
| 2 | In/out where the labels mean it | done: in/out scored on serves (lands in box); rally in/out out of the scored calls; serve bounce vs box, service-line check of the labels, out calls followed by play (no labels), "play continued" truth; halves; first labels and double labels scored in the same run; tested on synthetic data and dev | `src/padel/evaluation/in_out_checks.py`, `scripts/in_out_label_check.py`, `docs/results/in_out_labels.md` |
| 3 | Score eval once more | done: one run, no crash; its first-labels block equals E's first score exactly; dev re-scored; funnel with added columns; error analysis and the finding rewritten | `docs/results/eval.md`, `eval_first_labels.md`, `error_analysis.md` |
| 4 | Swap demo clip 47 | pending | |
| 5 | Speed and height on the side view | pending | |
| 6 | What E left | pending | |
| 7 | Everything that quotes a number | pending | |
| 8 | Report and finish | pending | this file |
