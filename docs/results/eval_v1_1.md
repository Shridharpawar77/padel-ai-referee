# Calls version 1.1 beside version 1.0 (the calls only)

Version 1.1 changes only the calls. It fixes a bug found after the freeze by watching the demo's eval clips, so
its eval figures are not a clean held-out test. Nothing was tuned on eval; the rule follows padel's rules.

- **Version 1.0** is the frozen pipeline (commit `e89f7c5`): `results/rallies/`, scored in `eval.json` and
  `eval_dev.json`. **Version 1.1** is commit `ad624c8` (`padel.events.calls_v1_1`): `results_v1_1/rallies/`, the
  same 46 rally logs with their calls revised and every other field unchanged, scored once on dev and once on eval
  after that commit with the unchanged `scripts/score_eval.py --rallies results_v1_1/rallies` (`dev_v1_1.json`,
  `eval_v1_1.json`). The leanings and the 0.00 defaults, which the scorer does not count, come from
  `scripts/leaning_scores.py --split eval` (and `--split dev`).
- **What changed:** the point is judged after the rally's last racket hit, with padel's double bounce (two bounces
  in a row on one side, no racket hit between, within 2.5 s, chosen on dev) beside version 1.0's other rules; a
  call without evidence is "no call", with no leaning (details in `docs/decisions.md`, session J, and
  `docs/point_calls_v1_0.md`).
- **Only the calls differ.** Against the frozen results, the only values that change are, on eval, the lands-in-box
  reliability bin (the unseen check's stored confidence, 0.13 before, 0.00 as a no-call) and, on dev, the serve
  legality and lands-in-box lines (their p is 0.5 when no check decides them). Contacts, bounces, surfaces, shots
  and players are identical.

## Eval (12 labelled rallies with a winner)

| Call | Version 1.0 | Version 1.1 |
| --- | --- | --- |
| Point: called at 0.90 | 0 of 12 | 0 of 12 |
| Point: called and right | 0 | 0 |
| Point: leaning shown | 12 of 12, of which **11 were the 0.00 default** (the winner of an early verdict that play going on had overruled) | 7 of 12; 5 "no call" with the reason |
| Point: leaning right | 4 of 12 (without the 11 defaults: 1 of 1) | **6 of 12** (6 of the 7 leanings) |
| Serve verdicts on eval logs at 0.00 with a leaning | 2 of 4 | 0 of 4 (2 "no call") |
| Serve legality, labelled (1 serve) | not called; leans fault, wrong (confidence 0.26, not a default) | the same |
| Serve checks, labelled (below waist, bounce behind line, server behind line, lands in box) | 0 called; leaning right 1 of 2, 1 of 2, 2 of 2, 1 of 1 | the same |
| In/out on floor bounces the rally shows were in | 0 called of 31; leans in on 30 of 31 | the same (no in/out call was at 0.00) |

## Dev (5 labelled rallies with a winner)

| Call | Version 1.0 | Version 1.1 |
| --- | --- | --- |
| Point: called at 0.90 | 0 of 5 | 0 of 5 |
| Point: leaning shown | 4 of 5, all four the 0.00 default | 3 of 5; 2 "no call" |
| Point: leaning right | 3 of 5 (without the defaults: none left) | 1 of 5 (1 of the 3 leanings) |
| Serve legality (3 labelled serves) | 0 called; 3 leanings, all 0.00 defaults, 0 right | 0 called; 3 "no call" |

On dev, version 1.1's two wrong leanings come from the log's contacts, not the rule: dev 30's last near hit and
the two near bounces after it were missed, and dev 50 has a racket hit logged where the labels have none.
Version 1.0's dev leanings were right on 3 of 4 by the luck of which early verdict was overruled.

**Read as:** the point call still abstains everywhere at 0.90; its confidence is the product of two bounces'
p, which rarely passes 0.5 each. What changed is that a leaning now reads the rally's end, and says nothing
when the log has nothing to read. Eval 20 and 67 now lean FAR WINS on a near-side double bounce, as the video
shows.
