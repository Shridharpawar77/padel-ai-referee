# Final report, session E (Thursday 3 Dec 2026: measure, freeze and finish)

Brief: `~/padel-overnight/overnight-E.md`. Decisions with reasons: `docs/decisions.md`,
section "2026-12-03, session E". New failures: `LIMITATIONS.md`, entries dated
"2026-12-03 (session E)".

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Start checks | done: main, right folder; no review server running; C4, D2, E1 done; labels exist; no `build_review.py --force` in C4's log or decisions.md | |
| 1 | Labels, merge | done: labels rebuilt from answers.json (no problems) and committed; review page committed; demo-d already merged by E1; 409 tests pass after fixing the JS test's fake `play()` | |
| 1b | Physical rules, serve calls | done by E1 (checked: tests pass) | E1 report |
| — | "Other" labels, side from the guess | done: "other" labels and their matched predictions are left out of every score and the dev fits; the funnel's half comes from the labelled pixel | `padel.evaluation.events.without_unsure`, `review_fit.sure_candidates`, `bounce_funnel.labelled_half` |
| 2 | Calibrate on dev | done: contact model fitted (102 dev candidates, 37 real); type step not used (rules 0.730 vs learned 0.676 macro-F1); sigma not fitted (4 in, 2 out); scorer extended (asserted contacts, coverage if the event is real, reliability, player proxies, coverage from 0) | `configs/calibration.yaml`, `docs/results/eval_dev.md`, `scripts/dev_checks.py`, `scripts/call_figures.py`, `scripts/player_proxies.py` |
| 3 | Freeze, score eval once | done: freeze `e89f7c5`; events stages re-run at the freeze, equal to after_review's apart from meta; eval scored once (no scorer crash) | `results/rallies/`, `docs/results/eval.md` (headline at the top) |
| 3b | Processing time | done: front stages timed on the whole video; 115.6 min end to end, 7.5 min per min of video | `docs/results/speed.md` |
| 3c | Label agreement | done: 6 rallies in both passes; contacts 38% raw (kappa 0.30), 53% (0.41) without the O-to-X rule change; in/out 92% | `docs/results/label_agreement.md` |
| 4 | Error analysis | done | `docs/results/error_analysis.md`, `docs/figures/errors_*.jpg`, funnels |
| 5 | Ball models | done: TrackNetV3 rank 1 within 15 px on 81% of ball frames, WASB 65%, final track 60% | `docs/results/ball_models.md` |
| 6 | Final demo | | |
| 7 | README, LIMITATIONS, SOURCES, CLAUDE.md | | |
| 8 | Figures, site | | |
| 9 | Another match | | |
| 10 | Report | | |
