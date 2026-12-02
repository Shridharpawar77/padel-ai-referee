# Session E1 report (Wednesday evening, during the review)

Wednesday 2 Dec 2026, 19:24 to about 20:15 (UTC+4). Brief: `~/padel-overnight/overnight-E1.md`;
it does the label-free parts of `~/padel-overnight/overnight-E.md`.
Decisions with reasons: `docs/decisions.md`, section "2026-12-02, session E1".
New failures and assumptions: `LIMITATIONS.md`, entries dated "2026-12-02 (session E1)".

Nothing under `labels/`, `review/` or `data/review/` was opened, listed or
committed; the review server was left running; `after_review.py`,
`build_review.py` and `score_eval.py` were not run. Every new piece is tested
on synthetic data only. Tests: **409 passed, 1 skipped** (the demo-video
check, which needs `scripts/build_demo.py` to have cut the clips).

## Status

| # | Item (E's item) | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Merge the demo (1) | done: `git merge demo-d`, no conflict; 380 tests pass, 1 skipped | merge commit |
| 2 | Physical rules and serve calls (1b) | done; contacts and rallies re-run for all 46 live shots (one process each, about 3 s per stage); 392 tests pass | `src/padel/events/physical_rules.py`, `serve.py`, `serve_calls.py`; counts below |
| 3 | Learned type step, code only (2) | done; tested end to end in after_review's synthetic test (two types, the step is used there) and by unit tests; not run on real labels | `src/padel/events/type_model.py`, `review_fit.fit_type_model`, `scripts/after_review.py` |
| 4 | Scorer readiness (3) | done on synthetic data; not run on dev (no labels yet) and not frozen | `src/padel/evaluation/rally_scores.py`, `scripts/score_eval.py` (`--rallies`, `--shots-pred`) |
| 5 | Bounce funnel, code only (4) | done on synthetic data | `src/padel/evaluation/bounce_funnel.py`, `scripts/bounce_funnel.py` |
| 6 | Rally-stats line (6) | done on the video and the page; 2 stills of dev shot 80 in `demo/qa/e1/` (gitignored); the committed demo data was not rebuilt and the reel not re-rendered | `padel.viz.events_data.rally_stats`, `stats_line`; `render.draw_event_panel`; `demo/app.js` `statsLine` |
| 7 | Speed history (3b) | done (history only, no timing runs) | `docs/results/speed_history.md`, linked from `speed.md` |
| 8 | README, download, SOURCES (7) | done for setup, download, reproduce, tests, pipeline, labelled set, layout; results left as placeholders | `README.md`, `scripts/download.py` (`--check` passed on every weights file and the video), `SOURCES.md` |
| 9 | Kuwait preparation (9) | done: window downloaded and rewritten losslessly (5,395 frames), `run_video.py` written, plumbing shown to change no output on dev shots 30 and 80; the pipeline was not run on the new video | `scripts/run_video.py`, `--data` on every stage, `scripts/download.py --kuwait`, `data/external/kuwait_2026/` |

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

## What session E must check first

1. **Run the whole test suite** (409 passed, 1 skipped here).
2. **The contact stage changed after the review's proposals were built.** C4
   built them at 17:16; E1's one-bounce and one-swing rules then retyped 89
   dev candidates as "other" (the frames are unchanged, so the review's
   answers still match by frame). `after_review.py` re-runs the contact stage
   itself, so nothing needs doing; but when E counts "item 1b's removed
   duplicates: how many were real", the retyped candidates carry a
   `physical_rule` record (`rule`, `was`, `was_source`, `kept_frame`) in
   `data/derived/events/contacts/`.
3. **`after_review.py` now also fits the learned type step** and prints its
   decision: `type_model.used` and `type_model.cv` in configs/calibration.yaml
   hold both macro-F1s, both floor F1s, the counts per type and the left-out
   types. Copy them and the decision into docs/decisions.md (E's item 2).
   The fit note of the contact model now says how many dev racket and body
   candidates have no label.
4. **The scorer has only seen synthetic data.** After `after_review.py`, read
   `docs/results/eval_dev.md` before the freeze: the label counts in its
   header, the bounce-only tables, the hit precision lower bounds, the
   intervals and the coverage table. `score_eval.py` takes `--rallies`
   (`--pred` still works) and `--shots-pred` (the classifier's output, default
   `data/derived/shots_classified_dev.json`). The players section is a
   placeholder ("session E fills this in"); the throughput line is copied
   from speed.md.
5. **The bounce funnel:** `python scripts/bounce_funnel.py --split dev`
   (and `--split eval` after the freeze) writes `docs/results/bounce_funnel_<split>.{json,md}`
   and `docs/figures/bounce_funnel_<split>.png`.
6. **Rebuild the demo data before re-rendering:** the committed
   `demo/data/*/events.json` have no `rally_stats` yet, so the page draws no
   stats line until `scripts/build_demo.py` runs again.
7. **Kuwait:** after the freeze, `python scripts/run_video.py --video
   data/external/kuwait_2026/FqOTXaY-i_w_060-240s.mp4 --data
   data/runs/kuwait_2026 --prefix kuwait_` (it times every stage into
   `data/runs/kuwait_2026/run_video.json` and refuses `--data data/`). Only
   the events stages and `detect_shots.py` have run through `--data` so far;
   the shot features stopped on an 8-shot snippet (LIMITATIONS.md: at least
   5 main-camera shots must share a cluster), and the heavy perception
   stages have not run through it at all. The demo data for its clips go to
   `data/runs/kuwait_2026/demo/` with ids `kuwait_shot_NNN`; adding them to
   the page is E's.
8. **README placeholders:** `LIVE_PAGE_URL`, `DECK_URL` (the user's),
   `REVIEW_HOURS` (the user's), `EVAL_RALLIES`, `DEV_RALLIES`, `EVAL_RESULTS`
   (E's). The README's quick path has not been tried in a fresh clone (E's
   item 7).
9. **LIMITATIONS.md** still lacks D's and D2's suggested lines (E's item 7).
   Two of D2's are partly out of date now: serves no longer lean FAULT
   because of an unseen landing, and D2's runs of floor contacts are mostly
   gone (two remain, listed above).

## The other items in short

- **Item 3, the learned type step** (`padel.events.type_model`): a
  multinomial logistic regression, C = 0.1, on the contact model's features,
  the pipeline's type, the flight's type weights and the floor point with its
  wall and net distances; types with under 5 dev examples are left out and
  keep the pipeline's answer, but the pipeline's "other" (could not place it)
  may be typed. Leave-one-rally-out decides, with the rule fixed in code:
  learned macro-F1 (floor, glass, mesh, net, racket, those present in the
  labels) at least 0.05 above the pipeline's, and floor F1 no lower. It only
  retypes, never touches a contact a physical rule retyped, and records
  `type_before_learned`. In the synthetic test (two types, 4 rallies) it is
  used and retypes the glass contacts the rules miss.
- **Item 4, the scorer** (`padel.evaluation.rally_scores`): every number is
  a ratio of sums over labelled rallies, so one bootstrap over rallies (2,000
  resamples, seed 0) gives every 95% interval; labelled bounces match only
  predicted floor, glass, mesh or net contacts, hits only racket or body
  contacts (precision only, a lower bound); unfinished rallies are left out
  and counted; live-play shot classification with Wilson intervals (dev
  marked in-sample); the coverage table of all calls pooled and of in/out,
  with the frozen threshold's point and "answering everything" beside it.
  `after_review.py`'s dev scoring goes through the same script.
- **Item 5, the funnel** (`padel.evaluation.bounce_funnel`): per labelled
  bounce, WASB peak, TrackNetV3 peak (a side column), in the final track,
  candidate within 3 frames, type right, in/out right; "lost at" is the first
  no along WASB, track, candidate, type, in/out; near, far and net apart.
- **Item 6, the stats line:** counted at build time from the rally log
  (`rally_stats` in events.json), so the page and the video read the same
  numbers and only add the clock. On dev shot 80 it reads "Rally 1 · 0:10 ·
  hits A 2, B 2 · bounces 1 near, 2 far" at clip frame 341 and "Rally 1 ·
  0:17 · hits A 7, B 2 · bounces 1 near, 4 far" at 560
  (`demo/qa/e1/shot_080_0341.jpg`, `shot_080_0560.jpg`).
- **Item 7, the speed history:** 4.2 fps end to end over the timed stages
  after A and C2, 3.9 after C3 (the 3D flight stage, 14 ms a frame), 4.0
  after C4 (the flight stage's second run was faster on a shared Mac); pose
  and player detection are 84% of the time throughout. No timing run.
- **Item 8:** `scripts/download.py` fetches and checks every weights file
  (SHA-256 as in SOURCES.md) and the video (yt-dlp format `270+140-7`,
  27,835 frames at 30000/1001 fps); `--check` passed on everything here. Its
  network paths were not exercised (all files were present).
- **Item 9:** `--data` on every stage (default `data/`), `--no-click-references`
  for the court fit, `--no-verdicts` for the cameras, and `--demo-out`,
  `--prefix`, `--unseen` for the demo builder. Proof: the court-jump check,
  tracks, cameras, flights, contacts and rallies of dev shots 30 and 80,
  re-run through `--data data/scratch_e1` from copies of their perception
  inputs, equal the outputs in `data/derived/` apart from time and commit in
  meta. `detect_shots.py` through `--data` on dev frames 0-1387 gave exactly
  the full run's cuts there.

## Surprises

- **The server is not clearly in front of the line on either serve D2
  flagged, and the "bug" was in the foot point, not the line or the side.**
  The projected service line sits on the painted one. At the hit the planted
  back foot is about half a metre behind; the stepping front foot is on the
  line sliding (shot 30) or in the air over it (shot 80). Through the floor
  homography an ankle 8 cm up maps about 0.2 m towards the net for a near
  server (and away from the net for a far one), which with the 0.15 m
  stance margin pushed both to NO. Placing the front ankle by the camera
  softens shot 30's lean from 0.96 to 0.72; shot 80 stays at 0.87, because
  its front foot really is lifted over the line, which one camera cannot
  tell from a planted foot.
- **A physical rule can cost a serve that was found for a wrong reason.**
  Dev shot 77's serve (23620) was proposed through a "self-bounce" at 23595,
  which is the ball rising four frames after the real bounce at 23591; the
  one-bounce rule keeps 23591 (the flight types it floor), where the ball
  arrives too fast for the self-bounce test. The same happened in reverse
  first on dev shot 59 (the merged swing frames became an "other" with an
  upward kick, taken as the self-bounce); that one was a bug and is fixed.
- **Dev shot 9's serve is called out of the box from the wrong side,
  perhaps.** The server holds slot far_right but stands at x 4.6 m, and the
  box comes from the slot (LIMITATIONS.md). Left for the review's answers.
- **A YouTube section download is not frame-clean:** an edit list hides 69
  pre-roll frames, so the container count and the decoded count disagree
  (5,464 against 5,395); the pipeline would have stopped on it.
- **The synthetic test of the type step first did nothing,** because the
  rules type most synthetic candidates "other", which my first version
  treated as a left-out type. On the real clip 608 of 1,450 candidates are
  "other", so the same would have happened on dev.
