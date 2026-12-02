# Session E1 report (Wednesday evening, during the review)

Wednesday 2 Dec 2026, from 19:24 (UTC+4). Brief: `~/padel-overnight/overnight-E1.md`;
it does the label-free parts of `~/padel-overnight/overnight-E.md`.
Decisions with reasons: `docs/decisions.md`, section "2026-12-02, session E1".

## Status

| # | Item (E's item) | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Merge the demo (1) | done: `git merge demo-d`, no conflict; 380 tests pass, 1 skipped | merge commit |
| 2 | Physical rules and serve calls (1b) | done; contacts and rallies re-run for all 46 live shots (one process each, about 3 s per stage); 392 tests pass | `src/padel/events/physical_rules.py`, `serve.py`, `serve_calls.py`; counts below |
| 3 | Learned type step, code only (2) | done; tested end to end in after_review's synthetic test (two types, the step is used there) and by unit tests; not run on real labels | `src/padel/events/type_model.py`, `review_fit.fit_type_model`, `scripts/after_review.py` |
| 4 | Scorer readiness (3) | done on synthetic data; not run on dev (no labels yet) and not frozen | `src/padel/evaluation/rally_scores.py`, `scripts/score_eval.py` (`--rallies`, `--shots-pred`) |
| 5 | Bounce funnel, code only (4) | done on synthetic data | `src/padel/evaluation/bounce_funnel.py`, `scripts/bounce_funnel.py` |
| 6 | Rally-stats line (6) | not started | |
| 7 | Speed history (3b) | not started | |
| 8 | README, download, SOURCES (7) | not started | |
| 9 | Kuwait preparation (9) | not started | |

## Item 2: before and after on dev (counts, no accuracy)

Over the 25 dev rally logs (split by the rally's own span, as C4 counted).
"Before" is C4's output, copied to `data/derived/events/e1_before/` first.

| | Before (C4) | After (E1) |
| --- | --- | --- |
| Contacts in the rallies | 622 | 625 |
| Floor contacts, near / far | 76 / 45 | 52 / 35 |
| Racket and body contacts, near / far | 43 / 137 | 38 / 87 |
| Net contacts | 15 | 14 |
| In/out calls | 121 | 87 |
| Serves proposed | 8 | 7 |
| Serves leaning fault / legal | 8 / 0 | 5 / 2 |
| Retyped by "one bounce" / "one swing" / "one net touch" (all dev contacts files) | 0 | 34 / 54 / 1 |

Retyped contacts stay in the logs as "other" (with `type_source: "physical
rule"` and a `physical_rule` record), so the contact count barely moves.

D2's runs after the rules:
- shot 80, 24613-24626: 24617 and 24622 retyped; **24613 (far) and 24626
  (near) both stay**, 13 frames apart (the rule's window is 12; see decisions).
- shot 30, 8882-8895: 8882 retyped; 8886 and 8895 stay, because C3's flight
  found a racket hit at 8894 between them.
- shot 30, 9016-9032: 9016 and 9032 retyped; 9024 (a flight floor) stays.
- shot 80, 24988/24991: 24991 retyped; 24988 (flight) stays.

16 pairs of kept floor contacts 12 to 23 frames apart with no hit between
remain on dev (for example shot 12, 2477/2491; shot 25, 7800/7819).

Serves over all 46 shots: 13 before, 12 after. Dev: shot 59 moved from
17507 to 17517 (the swing merge kept the frame with the wrist swing), shot
77 lost its serve (23620; see "Surprises"). Eval and straddle shots
changed too (20 moved, 47 and 84 gained, 63 lost); I did not look at them.

The serve calls on the two serves D2 showed, after:

| Serve | server_behind_line, before → after | serve p, before → after | serve reason after |
| --- | --- | --- | --- |
| dev shot 30, 8570 | leans NO 0.96 (front 3.23 m) → leans NO 0.72 (front 3.12 m) | 0.010 → 0.148 | not seen: lands in box |
| dev shot 80, 24430 | leans NO 0.86 (front 3.16 m) → leans NO 0.87 (front 3.19 m) | 0.021 → 0.038 | not seen: lands in box |

The rest of each serve's lean towards fault now comes from seen checks
(the waist and the server's foot), not from the unseen landing.
