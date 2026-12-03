# Final report, session E (Thursday 3 Dec 2026: measure, freeze and finish)

Thursday 3 Dec 2026, from 15:16 (UTC+4). Brief: `~/padel-overnight/overnight-E.md`.
Decisions with reasons: `docs/decisions.md`, section "2026-12-03, session E".
New failures: `LIMITATIONS.md`, entries dated "2026-12-03 (session E)".

**Frozen pipeline: commit `e89f7c5`** ("Freeze the pipeline: ..."). Eval was
scored once on the logs written at that commit (`results/rallies/`).

## Read this first (three things only you can settle)

1. **No missed contact was saved in any rally.** Every `added` list in
   `data/review/answers.json` is empty (20 rallies), and so are the first
   pass and both backups in `~/padel-overnight/review_backup/`. Your brief
   says you added missed bounces for most rallies: if you pressed `A` on the
   misses step, those adds did not reach the answers file (the page's flow
   test in node adds one correctly, so look at the page in Chrome). As
   committed, every labelled contact is a proposal you confirmed or retyped,
   so every recall number is recall among the pipeline's own proposals, and
   the README, eval.md and LIMITATIONS.md say exactly that. If the adds
   exist somewhere, re-running `ReviewStore.write_labels()` and the scorer
   would lower recall (more labelled contacts) and could raise precision (a
   prediction now counted false may match an added contact); the pipeline
   itself would not change.
2. **What did "out" mean on a floor bounce?** 18 of your 20 eval "out"
   labels lie beyond a service line (within 3.05 m of a back wall) and 18 of
   20 are inside the court's lines; only 2 of 29 "in" labels are beyond a
   service line. The labels agree with "out = beyond the service line" on 45
   of 49 eval bounces (`docs/results/error_analysis.md`). The pipeline's
   in/out is "inside the 10 x 20 m lines", which in a padel rally is nearly
   always "in". I reported the mismatch and changed nothing.
3. **Eval demo clip shot 47** is one you skipped in Part 2 as "not a live
   point". The fixed clip rule picked it (pre-label live, good court fit,
   long); I kept the rule. Swap it by hand only if you want, and say so.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Start checks | done: main, right folder; no review server running; C4, D2, E1 done; labels exist; no `build_review.py --force` in C4's log or decisions.md | |
| 1 | Labels, review page, merge | done: label files rebuilt from answers.json once (no problems) and committed; review page committed (its node test needed the fake video's `play()` to return a promise); demo-d was already merged (E1); 409 tests | `labels/`, `review/` |
| 1b | Physical rules, serve calls | done by E1, checked (tests pass; before/after counts below); after the review: what the rules removed, below | `src/padel/events/physical_rules.py` |
| — | The labelling rules | done before the freeze: "other" labels and their matched predictions out of every score and the dev fits; unfinished rallies out (none); the funnel's half from the labelled pixel | `padel.evaluation.events.without_unsure` |
| 2 | Calibrate on dev | done: contact model fitted (102 dev candidates, 37 real); type step **not used** (rules 0.730 against learned 0.676 macro-F1); sigma not fitted (4 in, 2 out); dev scores, dev checks, reliability | `configs/calibration.yaml`, `docs/results/eval_dev.md` |
| 3 | Freeze, score eval once | done: freeze `e89f7c5`; events stages re-run at the freeze equal after_review's; eval scored once, no scorer crash | `docs/results/eval.md` |
| 3b | Processing time | done: 115.6 min for the 15.5-min video, 7.5 min per min, 4.0 fps | `docs/results/speed.md` |
| 3c | Label agreement | done: 6 rallies in both passes | `docs/results/label_agreement.md` |
| 4 | Error analysis | done | `docs/results/error_analysis.md` |
| 5 | Ball models | done | `docs/results/ball_models.md` |
| 6 | Final demo | done: 3 eval + 3 dev clips, labelled; calibrated confidences; header, results panel, side view; eval reel 23.2 MB | `demo/`, `demo/media/demo_reel.mp4` |
| 7 | README, LIMITATIONS, SOURCES, CLAUDE.md | done; fresh clone: 415 tests pass, 5 skip (WASB submodule), the scorer reproduces eval.json exactly without data/ or weights/; SOURCES unchanged (nothing new: the Kuwait entry was E1's) | `README.md` |
| 8 | Figures, site | done: 17 figures with a README; dist/site re-exported after item 9: 36 files, 91.3 MB (largest 13.2 MB), every file served by `http.server` and fetched once | `docs/figures/`, `dist/site/` |
| 9 | Another match | done: the Kuwait window (60-240 s) through the frozen pipeline with `run_video.py`, 25.2 min for 3 min of video; one crash in the camera stage fixed (no Rotterdam output changed); 2 of its 3 clips on the page (the third would take the site over 100 MB); not in the reel (over 25 MB) | `data/runs/kuwait_2026/`, `demo/data/kuwait_shot_*` |
| 10 | Report | done | this file |

Tests: 424 pass in the repo (`~/.venvs/padel-cv/bin/python -m pytest -q`).

## Headline: eval beside dev

Eval: 14 finished rallies (one more skipped as not a point), 97 bounces (52
floor, 36 glass, 6 mesh, 3 net), 14 serves, 4 "other" contacts left out with
their 4 matched predictions; no unfinished rally. Dev: 5 rallies, 20
bounces, 5 serves, no "other". 95% intervals bootstrap over rallies (2,000
resamples). Dev is in-sample for the contact model and the shot classifier.

| Measure | Eval | Dev |
| --- | --- | --- |
| Bounces asserted (P(real) >= 0.5): precision | 72.2% [52.4, 91.7] (13/18) | 80.0% [66.7, 100] (4/5) |
| Bounce recall among proposals, asserted | 13.4% [6.2, 20.6] (13/97) | 20.0% [0, 33.3] (4/20) |
| Every candidate: precision / recall | 32.2% [25.5, 39.8] / 57.7% [45.5, 71.0] | 31.1% / 70.0% |
| Floor, every candidate: precision / recall | 37.5% (30/80) / 57.7% (30/52) | 33.3% (6/18) / 60.0% (6/10) |
| Glass, every candidate | 24.1% (14/58) / 38.9% (14/36) | 17.6% (3/17) / 37.5% (3/8) |
| Mesh, every candidate | 12.5% (3/24) / 50.0% (3/6) | 25.0% (2/8) / 100% (2/2) |
| Net, every candidate | 8.3% (1/12) / 33.3% (1/3) | 0/2 / none labelled |
| Racket precision, a lower bound (asserted) | 75.0% [57.1, 89.5] (18/24) | 77.8% (7/9) |
| In/out: abstain rate / right if all answered | 100% (27/27) / 63.0% [42.3, 83.4] | 100% (6/6) / 83.3% (5/6) |
| Serve legality: abstain rate / right if forced | 100% (1/1) / 0/1 | 100% (3/3) / 0/3 |
| All calls at 0.90 | 0 of 35 made | 0 of 21 made |
| All calls answered by their leaning | 62.9% | 61.9% |
| All calls at 0.90 if the event is real | 85.7% made, right on 63.3% | 38.1% made, right on 87.5% |
| Rally start error, median | 0 frames (n=14) | 0 (n=5) |
| Rally end error, median | 163 frames (n=1; 13 eval rallies cut before the end) | none (all cut) |
| Live-play shot classification | 97.1% [85.1, 99.5] (34 shots) | 100% (in-sample) |
| Players (proxy, no labels): frames with 2 per half | 97.9% of 7,580 | 96.6% of 9,560 |
| Throughput (M4) | 4.0 fps end to end | |

**Which product this is:** at the frozen 0.90 threshold it defers every
call to a person; answering everything by its leaning it is right on 63%.
A contact proposer with an honest abstain, not a referee yet. The logged
confidence multiplies the call's own confidence by P(real) of its bounce,
which the dev-fitted contact model rarely puts near 1; given a real bounce,
the in/out geometry is overconfident instead (25 calls at about 1.00, right
on 64%), largely because of the "out" labels above.

**The abstain threshold** stays 0.90: a wrong call priced at ten
abstentions, call when (1 - c) x 1 <= 0.1 (`configs/events.yaml`, set
before any label). Too few dev examples to calibrate: the in/out sigma (4
in, 2 out; stays 1.0), serves (no learned step; rules' p), the rally outcome
(always abstains).

## Calibration on dev (item 2) and the dev checks

- Contact model: 102 dev candidates in 5 rallies, 37 real; 6 racket or body
  candidates with no label counted false; 0 left out for "other".
- Type step: leave-one-rally-out over 4 rallies with matched candidates (37:
  10 floor, 8 glass, 2 mesh, 17 racket; mesh left out): macro-F1 rules 0.730
  against learned 0.676, floor F1 0.706 against 0.700: not used.
- By `type_source` (dev): flight-typed contacts matched a label 53% of the
  time (9/17), type right 78%; rule-typed 31% (22/72), 77%.
- Serves the pipeline did not propose: 2 of 5 dev (shots 7 and 50).
- C4's rules on reviewed dev rallies: its one checkable far bounce (shot 80,
  24798) and side-wall retype (shot 30, 8676) were both "not a contact". On
  eval: 1 rally-structure bounce, a real floor; 7 side-wall retypes, 2 real
  glass, 5 not contacts.
- E1's physical rules (item 1b; before/after counts on dev in
  `docs/e1_report.md`: floor contacts near 76 to 52, far 45 to 35, hits near
  43 to 38, far 137 to 87, serves found 8 to 7): on eval the one-bounce rule
  was right on 21 of 28 retypes; of its 7 "real floor removed", 4 were pairs
  you confirmed twice under 12 frames apart. The swing merge was right on 22
  of 47; of its 25 "real racket removed", 15 were swings confirmed twice and
  10 kept the wrong frame.

## Ball models (item 5)

100 random eval frames (Part 3): 47 ring on the ball, 31 ball elsewhere
(clicked), 21 no ball, 1 ring off with no click. Within 15 px on the 78
ball frames: **TrackNetV3 rank 1 81%, WASB rank 1 65%, final track 60%**;
a point on the 21 no-ball frames: 90%, 100%, 10%. TrackNetV3 wins even on
the 47 frames whose truth is the WASB-based ring (44 against 40). WASB was
kept (chosen before any label, 34.5 against 5.6 fps); the final track's
36% of ball frames with no point is the only true-recall measure in the set.

## Error analysis in short (item 4)

- **The type stage, not the detector, loses bounces:** all 97 eval bounces
  had a candidate (by construction: every label is a proposal); 44 were typed
  wrong: 19 left "other", 7 floor and glass confused near the camera, 12
  removed by the physical rules, 5 taken for a hit.
- **Where a 3D flight fit types a contact it is right 15 of 17 times; the
  image rules 33 of 65.** Near and far halves type equally (54%, 53%); glass
  is worst (39%); fast balls are not worse.
- **False bounces are a far-half problem:** 86 of the 118 unmatched
  bounce-typed candidates; 11 rejected guesses sit on a reflection by the
  mirror test, 10 in the far back glass (shots 18 and 67, rally 7 of the
  queue is shot 18, which also has the most rejected guesses, 39); C3's
  reflection removal caught none.
- **The finding that teaches something:** on this footage the hard part of
  officiating padel is which surface the ball touched and in what order, not
  where it landed; one camera cannot see depth along its line of sight, so a
  bounce, a glass touch and a ball in the air further away draw the same
  pixels, and only a physical fit (gravity and drag between two contacts)
  separates them. The labels made the same point from the other side: the
  reviewer read a painted line as the boundary, while the padel question near
  the back glass is "floor before glass, or glass first". Dev and eval agree
  on all of this; their gap is inside the label noise (two passes agree on
  53% of contacts).

## Labels (item 3c)

Two passes over 6 rallies (2 dev, 4 eval): contacts 38.1% raw (kappa 0.30,
n=218); 61 contacts were first-pass "other", second-pass "not a contact"
(the rule change); without them 52.9% (kappa 0.41, n=157); in/out on
contacts both call floor 92.3% (n=26); start frames differ by a median of
18 frames (largest 435), end frames by 0 (largest 3); winner 6 of 6, end
reason 4 of 6. Deck line: "Labelling the same rallies twice agreed on half
the contacts: the labels are a noisy yardstick, so only large differences in
the scores mean anything."

## Processing time (item 3b)

The front stages, timed on the whole video for the first time: shot cuts
244 s, shot features 39 s, pre-labels 5 s, court fit 217 s, court-jump check
39 s. End to end 115.6 minutes for 15.5 minutes of video (7.5 minutes per
minute, 4.0 fps); pose 46%, player detection 32%, WASB 11%. Session by
session (`docs/results/speed_history.md`): 4.2 fps (A, C2), 3.9 (C3, the
flight stage), 4.0 (C4), 4.0 over the whole video (E). Biggest speed-ups,
not made: pose on the GPU every other frame (about 45 minutes saved),
batching the detector (about 20), heavy stages on rally spans only (about
20). **The measured check:** the Kuwait window ran end to end, every stage
included, in 1,513 s for 5,395 frames (3.0 minutes of video): 3.6 fps, 8.4
minutes per minute of video, against Rotterdam's 4.0 fps and 7.5. The two are
within 12%, and the gap is mine: I rendered the demo and ran the error
analysis on the same Mac while Kuwait's detector and pose ran (detection 8.1
fps there against 11.7, pose 7.6 against 8.0, WASB 25.9 against 34.5). Its
live share was lower (3,767 of 5,395 frames, 70%, against 92%).

## What the page and the reel show now (item 6)

- **Page** (`demo/`, exported to `dist/site/`): a header (what it is;
  "Precomputed on a laptop (about 4 fps end to end), so this page plays the
  results back"; the footage credit; the repo link); the clip picker with
  eval clips first (shots 20, 18, 47, "eval: never tuned on"), then dev
  (32, 80, 30, "dev"), and the current clip's label above the video; the
  overlay with calibrated confidences ("abstained 0.42, leans IN"); D2's
  event panel and minimap, with the rally-stats line ("Rally 1 · 0:10 · hits
  A 6, B 2 · bounces 2 near, 1 far"); a side view of the fitted 3D flights
  under the video (a band 0.8 m wide, contacts in the log's colours, gaps
  where no flight was fitted); a Results panel with the eval headline and its
  abstain rates, linking to eval.md and the error analysis; the event table
  and the scouting panel. After the eval clips come two Kuwait clips
  ("Kuwait 2026: another match, never tuned on", shots 3 and 15 of the
  window), credited in the footer with their link; then the dev clips.
  `dist/site/`: 36 files, 91.3 MB, largest 13.2 MB.
- **Reel:** the 3 eval clips with title cards (labelled "eval: never tuned
  on"), 105 s, 23.2 MB. `open ~/Computer_vision_test/demo/media/demo_reel.mp4`
- **Stills checked:** `demo/qa/e/` (3 per clip): the strip label, the stats
  line, the badges and the bounce ring on the ball (shot 18, source frame
  4395). Frame sync: every cut clip's first frame matches its source frame
  (`media_check` in `demo/data/clips.json`). The page has still only run in
  node with a fake DOM: open it in Chrome before you upload.

## The other match (item 9)

**Footage:** "Coello/Tapia vs Tello/Arce | HIGHLIGHTS Premier Padel - Kuwait
2026" (beIN SPORTS USA), https://www.youtube.com/watch?v=FqOTXaY-i_w, the
window 60 to 240 s fixed before anyone looked (E1 downloaded it and made it
frame-clean, 5,395 frames). Frame numbers below count from the window's
first frame. One command, frozen: `python scripts/run_video.py --video
data/external/kuwait_2026/FqOTXaY-i_w_060-240s.mp4 --data
data/runs/kuwait_2026 --prefix kuwait_`. No labels, so no accuracy.

**What holds:**
- **Shots and live play:** 27 shots, 8 candidate live by the pre-label rule
  (3,767 frames). The demo's first clip is shot 3 (frames 679-1685); its rally
  log runs 743-1665 and starts at a found serve.
- **The court and the camera:** the court fit passes its own check on every
  sample of 6 of the 8 live shots, and the recovered camera sits where
  Rotterdam's does (median centre 5.0, -17.8, 8.25 m; f 2,776 px against
  2,698 to 2,775 on Rotterdam): same court colour, same broadcast position.
  The projected lines lie on the painted ones in the stills
  (`demo/qa/e/kuwait_shot_003_0503.jpg`).
- **Players:** four named players per frame, orange far team and white near
  team by shirt colour (team_A far, team_B near), boxes on the players.
- **The ball and the flights:** the track follows rallies, and C3's flight
  fit draws a lob from the far player's hit (shot 3, frame 1182, green arc).
- **Serves:** 3 of 7 rally logs start at a found serve (shots 3, 15, 26).

**What breaks:**
- **The camera stage crashed** on court samples marked ok whose homography
  fits no camera: shot 7, a changing view, where 10 of 28 court samples pass
  the fit's own check, 2 of those 10 fit no camera, and 1 of the remaining 8
  cameras passes the camera check (f 3,060 px against 2,776 on the good
  shots). Shot 21 has no court fit at all. Fixed after the freeze (such a
  sample gets no camera; the 46 Rotterdam camera files are unchanged), then
  the run resumed.
- **False wall contacts on the far half, in bursts:** shot 15, frame 3653
  (clip frame 413): four lines "Wall · mesh, mesh, mesh, glass" within a
  few frames on a ball high at the far back fence, near the crowd. The same
  pattern as on Rotterdam's eval clips (shot 47, about 13689).
- **Far bounces are over-counted here, not missed:** shot 3 at 0:14 reads
  "bounces 1 near, 7 far", and hits lean to the far team ("hits A 7, B 3"):
  the far half invents events, as the Rotterdam error analysis found (86 of
  118 unmatched bounce candidates on the far half).
- **Types are mostly "other":** of shot 3's 103 logged contacts, 40 are
  "other"; across the window, no call reaches 0.90 (0 of 69).

So the geometry and the trackers carry over to another court and another
broadcast; the contact typing and its confidence do not get better, and its
failures look the same as on Rotterdam.

## Figures for the deck

`docs/figures/README.md` lists each with the numbers behind it: an eval demo
still, the court and walls, a rally's flights from above and the side,
reliability (dev, eval), coverage (dev, eval), per-surface precision and
recall (eval), the bounce funnels, one crop strip per main failure type, and
the ball model comparison.

## Before you submit

1. Settle "Read this first" 1 and 2 (and 3 if you like).
2. Fill `LIVE_PAGE_URL`, `DECK_URL` and `REVIEW_HOURS` in README.md.
3. Open the page in Chrome: `cd ~/Computer_vision_test/dist/site && python3 -m http.server 8000`, then http://localhost:8000.
4. Push (`git push origin main`; nothing was pushed tonight), upload
   `dist/site/` to the host, and make the repo public or invite the reviewers.
5. Watch the reel: `open ~/Computer_vision_test/demo/media/demo_reel.mp4`.

## Next (with another week, from the error analysis)

1. **Type from physics:** wherever two contacts bound a fitted flight, let
   the fit decide floor, glass or racket (88% right against 51%), and make the
   image rules abstain near the back glass instead of guessing.
2. **Separate "is it a bounce" from "is it in"** in the confidence: show the
   event's own probability and condition the in/out call on it, with its
   own threshold; today the product of the two sits under 0.90 for every
   call.
3. **Replace rally in/out with the padel question:** floor before glass, or
   glass first (an ordering of contacts), and use the service line only for
   the serve's box.
4. **Label better, not more:** one proposal per physical event in the review
   (merge candidates inside the physical windows first), check that added
   misses save, and add missed contacts; that is the only way to measure
   recall.
5. **Try TrackNetV3 where it matters:** it beat WASB on the reviewed frames;
   run it on the far half only, or as a second opinion where WASB's track has
   a gap, to keep most of WASB's speed.
6. **A reflection filter before the Viterbi** using the flight-free mirror
   test, aimed at the far back glass.
