# Calls version 1.3 beside versions 1.0 and 1.1 (the point call only)

Version 1.3 (`padel.events.calls_v1_3`, session S) changes only the point call: padel's rules (FIP's 2017
Regulations) on the logged contacts the measurements say are real, with P(real) calibrated on dev. Its logs,
`results_v1_3/rallies/`, are the frozen logs with version 1.1's calls and 1.3's point call; every other field equals
version 1.1's (`scripts/calls_versions.py --check`). Scored once on dev and once on eval with the unchanged
`scripts/score_eval.py --rallies results_v1_3/rallies` (`dev_v1_3.json`, `eval_v1_3.json`): **every figure equals
version 1.1's** (the scorer counts calls made at 0.90, and neither version makes one). The leanings, from
`scripts/leaning_scores.py`:

| Point, 12 eval rallies | 1.0 | 1.1 | 1.3 |
| --- | ---: | ---: | ---: |
| Called right / wrong | 0 / 0 | 0 / 0 | 0 / 0 |
| Leans right / wrong | 4 / 8 (11 at the 0.00 default) | 6 / 1 | 6 / 1 |
| No call | 0 | 5 | 5 |

Not a clean held-out test: session P looked at the 12 eval endings by eye before version 1.3 was written. Version
1.1 stays the default (docs/point_calls_v1_3.md says why). Details: `docs/point_calls_v1_3.md`, `docs/decisions.md`
(session S).
