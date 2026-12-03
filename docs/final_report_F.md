# Final report, session F (Thursday 3 Dec 2026, night: the second look, in/out on serves, the last fixes)

Brief: `~/padel-overnight/overnight-F.md`. Decisions with reasons:
`docs/decisions.md`, section "2026-12-03, session F". New failures:
`LIMITATIONS.md`, entries dated "2026-12-03 (session F)".

**Frozen pipeline: commit `e89f7c5`** (unchanged tonight; the rally logs in
`results/rallies/` were not regenerated). Started 21:26 (UTC+4); E.done was
already there, nothing answered on port 8001, the working tree was clean.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Start checks | done: main, right folder; E.done present; nothing on port 8001; tree clean | |
| 1 | Bring in the second look | done: merge check ok, then `--write` ok (19 rallies reopened, all finished, 154 added, no conflict, no label problem, no label difference); the label diff holds only `source: added` contacts; 116 of the 154 are inside the labelled rallies (22 dev, 94 eval), 38 fall before the serve hit or after the end; review page updated (its sha matched), node test passes | `labels/`, `review/review.js`, `docs/results/second_look.md` |
| 2 | In/out where the labels mean it | done: in/out scored on serves (lands in box); rally in/out out of the scored calls; serve bounce against the box answer, service-line check of the labels, out calls followed by play (no labels), and "play continued" (truth from the rally); halves; first labels and double labels scored in the same run; tested on synthetic data and on dev | `src/padel/evaluation/in_out_checks.py`, `scripts/in_out_label_check.py`, `docs/results/in_out_labels.md` |
| 3 | Score eval once more | done: one run, no crash; its first-labels block equals E's first score exactly; dev re-scored; funnel with "added" columns; error analysis and "the finding" rewritten | `docs/results/eval.md`, `eval_first_labels.md`, `error_analysis.md` |
| 4 | Swap demo clip 47 | done: rule leaves out non-points (test); eval clips now 20, 18, 67; page data, renders and reel rebuilt (reel 22.4 MB); stills and frame sync checked | `src/padel/viz/clips.py`, `demo/data/`, `demo/qa/f/` |
| 5 | Speed and height on the side view | done: page and deck still; shown only under 15% uncertainty | `src/padel/viz/overlay_data.py`, `demo/app.js`, `docs/figures/side_view_eval_shot_018.png` |
| 6 | What E left | nothing to do: every row of E's status table is "done", including item 9 (another match) | |
| 7 | Everything that quotes a number | done: README, LIMITATIONS, figures and their README, the page's Results panel, `dist/site/` (36 files, 89.9 MB, largest 13.2 MB, each fetched once), label_agreement line | |
| 8 | Report and finish | done | this file |

Tests: 437 pass (`~/.venvs/padel-cv/bin/python -m pytest -q`).

## 1. The second look, in numbers

`docs/results/second_look.md` lists every added bounce per rally with its
frame. Half = labelled pixel through the shot's nearest homography.

| Split | Surface | Near | Far | Net | All |
| --- | --- | --- | --- | --- | --- |
| eval | floor | 24 | 35 | | 59 |
| eval | glass | 16 | 14 | | 30 |
| eval | mesh | 1 | 1 | | 2 |
| eval | net | | | 3 | 3 |
| eval | all | 41 | 50 | 3 | **94** |
| dev | floor | 9 | 9 | | 18 |
| dev | glass | 1 | 1 | | 2 |
| dev | net | | | 2 | 2 |
| dev | all | 10 | 10 | 2 | **22** |

- **Unfinished rallies: none.** The second look finished all 19 it reopened,
  so every recall below is on all finished rallies.
- **38 more added bounces are outside their rally's labelled span** (29
  before the serve hit, 9 at or after the end) and are not in the label
  files: the label builder keeps [start, end) only. Many of the 29 are floor
  bounces labelled "out" a few frames before the hit: most likely the
  server's own bounce. Listed in `second_look.md`, not scored.
- **Double labels:** 10 added eval bounces (1 dev) lie within ±3 frames of a
  labelled contact of the same type (shot 20, frames 6182 to 6186: four
  glass labels). I did not change the labels; `eval.md` gives recall with
  and without them (a rule fixed before the eval run).
- The rebuild also rewrote `updated_utc` in `ball_review.json` and
  `shots_rotterdam.json`; I put those two files back, so the label commit
  changes rallies only.

## 3. The first score beside the new one (eval; freeze `e89f7c5`)

Same frozen logs, same scorer, same matching. The new run also scores the
first labels (today's minus the added bounces); that block equals E's first
score exactly, so the columns compare like for like. Precision / recall,
95% bootstrap over 14 rallies, counts.

| Contacts | Group | First labels | After the second look |
| --- | --- | --- | --- |
| asserted (P(real) >= 0.5) | any bounce | 72.2% [52.4, 91.7] (13/18) / 13.4% [6.2, 20.6] (13/97) | 72.2% [52.4, 91.7] (13/18) / **6.8% [2.9, 10.9] (13/191)** |
| asserted | floor | 58.3% (7/12) / 13.5% (7/52) | 58.3% (7/12) / 6.3% [1.1, 11.8] (7/111) |
| asserted | glass | 50.0% (3/6) / 8.3% (3/36) | 50.0% (3/6) / 4.5% [0.0, 9.3] (3/66) |
| asserted | mesh, net | none asserted / 0 of 6, 0 of 3 | none asserted / 0 of 8, 0 of 6 |
| asserted | near half | 84.6% (11/13) / 19.3% [8.1, 28.0] (11/57) | 84.6% (11/13) / 11.2% [3.8, 17.1] (11/98) |
| asserted | far half | 40.0% (2/5) / 5.4% (2/37) | 40.0% (2/5) / 2.3% [0.0, 5.4] (2/87) |
| every candidate | any bounce | 32.2% [25.5, 39.8] (56/174) / 57.7% [45.5, 71.0] (56/97) | **36.8% [29.5, 45.6] (64/174) / 33.5% [27.2, 39.1] (64/191)** |
| every candidate | floor | 37.5% (30/80) / 57.7% (30/52) | 43.8% [36.6, 50.8] (35/80) / 31.5% [23.3, 38.3] (35/111) |
| every candidate | glass | 24.1% (14/58) / 38.9% (14/36) | 25.9% [12.6, 47.6] (15/58) / 22.7% [13.0, 32.8] (15/66) |
| every candidate | mesh | 12.5% (3/24) / 50.0% (3/6) | 12.5% (3/24) / 37.5% [0, 100] (3/8) |
| every candidate | net | 8.3% (1/12) / 33.3% (1/3) | 8.3% (1/12) / 16.7% [0, 33.3] (1/6) |
| every candidate | near half | 62.1% (36/58) / 63.2% (36/57) | 69.0% [60.0, 76.9] (40/58) / 40.8% [30.0, 48.7] (40/98) |
| every candidate | far half | 17.3% (18/104) / 51.4% (19/37) | 20.2% [10.0, 35.1] (21/104) / 26.4% [19.3, 33.0] (23/87) |

Dev beside it (in-sample for the contact model): asserted 80% (4/5) / 20%
(4/20) then 9.5% [0, 20.5] (4/42); every candidate 31.1% (14/45) / 70.0%
(14/20) then 37.8% [25.0, 50.0] (17/45) / 40.5% [29.4, 52.0] (17/42).

**What moved and why:**
- **Recall roughly halved** everywhere: the labels gained the 94 bounces the
  pipeline never proposed, and it finds almost none of them (4 of 94 are
  asserted by the stage test; 1 survives the whole chain, and that one is a
  double label). The far half's recall falls most (asserted 5.4% to 2.3%;
  every candidate 51% to 26%), because 50 of the 94 are far.
- **Asserted precision did not move** (13 of 18): none of the 5 asserted
  false bounces is near an added bounce.
- **Every-candidate precision rose** (32% to 37%): 8 logged candidates now
  match an added bounce. In the first pass the reviewer had answered "not a
  contact" to the proposal at each of those frames (shot 86, frame 25976:
  proposal rejected, bounce added at the same frame), so the first pass and
  the second look disagree there.
- **Calls did not move** (same serves, same logs): 0 of 8 eval serve calls
  made at 0.90; 5 of 8 right if each is answered by its leaning.
- **Double labels** cost little: recall without them 7.2% asserted, 35.4%
  every candidate.

## Where the missed bounces are lost (the funnel) and "Next"

`docs/results/bounce_funnel_eval.md`, `docs/results/error_analysis.md`
(section "The bounces the pipeline missed"), `docs/figures/bounce_funnel_eval.png`.

| Lost at | Added: near (41) | Added: far (50) | Added: net (3) | Added: all (94) | First labels: all (97) |
| --- | --- | --- | --- | --- | --- |
| no WASB peak at the ball | 9 | 18 | 2 | **29** | 3 |
| not in the final track | 14 | 9 | 0 | **23** | 0 |
| no contact candidate (±3 frames) | 10 | 8 | 1 | 19 | 0 |
| type wrong | 5 | 10 | 0 | 15 | 44 |
| contact model P(real) < 0.5 | 2 | 5 | 0 | 7 | 38 |
| kept to the end | 1 | 0 | 0 | 1 | 12 |

- **TrackNetV3 had a peak at 93 of the 94 missed bounces, and at 28 of the 29
  WASB missed.** The strip `docs/figures/errors_added_lost_at_wasb_peak.jpg`
  shows the ball plainly visible in each ring.
- **Of the 23 with a candidate, what dropped them:** the type stage 15 (taken
  for a hit 5; E1's one-bounce rule 3 and one-swing rule 2; the rules could
  not place it 3; floor and wall confused 1; floor typed net 1), the contact
  model 7, the rally structure none.
- **The finding that teaches something, rewritten:** E's "the hard part is
  the surface, not seeing the ball" held only because every label was a
  proposal. With the misses added, the first loss is seeing the ball at the
  bounce (74 of the 191 eval bounces never reach a candidate), and it sits
  in the one choice made without a labelled test: WASB over TrackNetV3. The
  surface is still the second wall (88% right where a 3D fit decides, 51%
  where the image rules do).
- **The contact model was fitted before the second look:** 4 of its 102 dev
  candidates, learned as "not a contact", match a bounce added later (shot
  7 frame 1256; shot 80 frames 24622, 24626, 24715). Refitting (41 real of
  102 instead of 37) would raise P(real) for floor-typed candidates like
  these and assert more bounces at 0.5: more recall, probably a little less
  precision. Not refitted.

**Next (not done: the pipeline is frozen):**
1. Put TrackNetV3 back in the ball stage, as a second opinion where WASB's
   track has a gap or on the far half, or alone; measure it on dev first.
2. Refit the contact model on the dev labels with the second look's bounces.
3. Type from the 3D flight wherever two contacts bound a fit; let the image
   rules abstain near the back glass.
4. Replace rally in/out with "floor before glass"; keep the service line for
   the serve's box.
5. Show confirmed proposals on the review's misses timeline and merge
   candidates inside the physical windows before proposing, so labels
   cannot double an event.
6. E's other items: a reflection filter before the Viterbi; separate "is it
   a bounce" from "is it in" in the confidence.

## In/out, as it is now scored

- **Serves:** in/out is the serve's lands-in-box check, already scored with
  the serve checks: eval n = 1 (abstained; right if answered), dev n = 3
  (all abstained; 3 of 3 right if answered). The pipeline pairs a serve with
  only 2 of 14 eval labelled serves, so this n stays tiny.
- **The box answer against the serve bounce's I/K answer:** agree on 7 of 10
  eval serves (3 of 4 dev). 2 of the 3 eval disagreements (39:10857,
  84:25467) are floor bounces 3 frames after the labelled hit, too soon for
  the serve's bounce: most likely the server's own bounce. The in/out answer
  cannot show a serve landing in the wrong box across the centre line.
- **Rally bounces:** never scored against the I/K answers. Two checks instead:
  on the 31 labelled eval floor bounces that the rally shows were in (another
  labelled contact follows), the pipeline's in/out leans in on 30 (dev 7 of
  8); and with no labels, of the 93 eval in/out calls on logged floor
  candidates, 6 lean out and 2 of those are followed by an asserted contact
  (none called out at 0.90; dev 4 of 7).
- **What the K labels do check** (`docs/results/in_out_labels.md`): the
  labelled position lies on the side of the service line the answer says on
  100 of 106 eval bounces (E's 45 of 49 among them; 55 of 57 added) and 27
  of 28 dev. The 7 that disagree are listed by shot and frame.
- E's rally in/out numbers (63% if forced, 17 of 27) stay only in
  `eval_first_labels.md`, marked as measuring a different question.

## The clip swap and the side view

- **Clip rule:** `padel.viz.clips.not_a_point` leaves out a shot whose rally
  was skipped (Z) or whose shot label is not live (tested). Eval clips: 20,
  18, **67** (was 47); dev 32, 80, 30; then the two Kuwait clips. The reel is
  the three eval clips, 22.4 MB. Stills in `demo/qa/f/` (shot 67: frames
  201, 383, 687) show the overlays on a live rally. **Frame sync:** the cut
  clip equals the source at offset 0 on six mid-clip frames; at the fastest
  frames WASB's own point leads the ball by about 25 px (a detection error,
  not a sync error). **Visible failure on the new clip:** its stats line
  reads "hits A 6, B 0" at 0:22 while the near team plays the lob on screen
  (LIMITATIONS.md).
- **Side view:** each flight is labelled at its highest point with its speed
  just after the contact that started it and its height, each only where
  the fit's own relative uncertainty is under 15% ("uncertain" otherwise;
  no speed when no contact starts the segment). Uncertainty is first order
  from the fit's sigmas, components treated as independent (the fit stores
  no correlations); said in the code and LIMITATIONS.md. Over Rotterdam's
  185 good flights: 104 of 145 speeds shown (median 41 km/h, largest 139),
  148 of 185 heights (median 3.1 m, largest 6.4 m). The deck still
  (`docs/figures/side_view_eval_shot_018.png`) numbers each flight and lists
  the labels above.

## What E left

E's status table has every item "done", including item 9 (the other match),
so there was nothing to pick up. E's one open hand-over still stands: the
page has only run in node with a fake DOM, never in a browser (below).

## Before you submit

1. Open the page in Chrome once: `cd ~/Computer_vision_test/dist/site &&
   python3 -m http.server 8000`, then http://localhost:8000. Check the eval
   clip 67, the side view's labels and the Results panel.
2. Fill `LIVE_PAGE_URL`, `DECK_URL` and `REVIEW_HOURS` in README.md (the
   review: about 2 h 50 min for the final pass, plus the first pass, plus
   the second look, 16:45 to 17:35).
3. Push: `git push origin main` (nothing was pushed tonight).
4. Upload `dist/site/` to the host (36 files, 89.9 MB, every file under 25 MB).
5. Make the repo public, or invite the reviewers.
6. The deck: the numbers to quote are at the top of `docs/results/eval.md`
   and in `docs/figures/README.md`; the reel is
   `demo/media/demo_reel.mp4` (eval clips only).
