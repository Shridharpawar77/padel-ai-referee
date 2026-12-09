# Session U report: TrackNetV3 fills WASB's gaps, as version 1.4, measured only

Started: Wed 9 Dec 2026, 09:13:13 (+04). Hard stop 12:13. Every decision and its reason is in docs/decisions.md,
"2026-12-09, session U".

## Status

| Item | Started | State | Commits |
| --- | --- | --- | --- |
| 0. Start checks | 09:13 | done: main, T.done present, tree clean, no other overnight session, fingerprint 865 / 0 / 0, 8.9 GB free | |
| 1. TrackNetV3's peaks where needed | 09:15 | done: all 19 shots already had them (2 Dec run), no new run | |
| 2. Fill WASB's gaps, decided on dev | 09:16 | done: **stopped on dev**, check 3 failed on both tries | 09ab7ba, 2e7efb7 |
| 3. Score version 1.4 once | | **not run**: the rule stops 1.4 on dev with no eval score | |
| 4. README, checks and the report | 09:33 | done; README and LIMITATIONS left alone (go_live had not committed), their lines are below | this report |

**In short:** TrackNetV3 does fill WASB's gaps, and its filled points are on the ball: on the 5 labelled dev
rallies the ball track covers 76.9% of the rally frames instead of 55.8%, labelled bounces in the final track go from
26 to 35 of 42, and 35 of 40 filled points drawn at random are on the ball by eye (1 off, 4 can't tell). **But the
stages after it, unchanged, turn the extra track into about as many false bounces as real ones:** the page's bounce
tags would gain 5 labelled floor bounces and 8 tags with no labelled bounce near them. That fails the third dev check,
on both tries the rule allowed, so version 1.4 stopped on dev: no eval score, no eval ball frames, no eval funnel, and
no look at your rallies 3 and 4 (all part of item 3). On dev the asserted bounces, the racket hits and the point
leanings get worse, not better. The ball step is no longer where most dev bounces are lost; the contact finder and
the contact model are. Nothing a visitor sees changed.

## Item 1: TrackNetV3's coverage and speed

- **All 19 shots already had TrackNetV3 peaks** (the 5 labelled dev rallies' shots 7, 30, 34, 50, 80 and the 14
  scored eval rallies' shots), from the 2 Dec run that F's funnel read: data/derived/ball/tracknetv3/, 50 live shots
  of Rotterdam, the repo's wrapper with `TrackNet_best.pt`. Running it again would only rewrite the same files, so
  nothing was run and nothing went to data/v1_4/tracknetv3/.
- **Coverage:** 10,438 of the 19 shots' 10,944 frames have at least one TrackNetV3 peak of 0.05 or more (WASB:
  10,149). A peak alone is not a ball (session E: raw peaks sit on most frames with no ball), which is why the fill
  runs them through the track stage's gates.
- **Speed (the 2 Dec run, not re-measured):** 25,652 frames in 4,607.8 s on MPS, **5.57 fps** end to end (decode,
  resize, background median, model, peak search), against WASB's 34.5 fps.

## Item 2: the rule, its numbers, dev, and the decision

### The rule (padel.ball.gap_fill; the switch is `scripts/fit_flights.py --pipeline-version 1.4`)

- **Where:** the flight stage rebuilds the track (C2's Viterbi on WASB's candidates, after its reflection test), and
  that rebuilt track is what every later stage reads. A point put into C2's track file would be thrown away by that
  rebuild, so the fill goes into the rebuilt track, with the first pass left as it is. The first pass, the
  reflections it rejects and the rebuilt WASB track are then exactly the default's, so **every default point stays
  where it is** and only frames with no point can gain one.
- **How:** in each gap (a run of frames with no track point), TrackNetV3's peaks are the candidates, and the track
  stage's own Viterbi (same costs, the shot's speed limit) picks at most one per frame, with the gap's ends pinned to
  the track points around it (one end at a shot's start or end). `padel.ball.track.viterbi` gained `pinned` for
  this; the default pins nothing.
- **Gates:** TrackNetV3's fixed spots removed (the track stage's rule); reflections removed (the flight stage's mirror
  test run on TrackNetV3's peaks, and any TrackNetV3 peak within 6 px of a WASB candidate already rejected as a
  reflection); a filled run touching no track point is dropped if shorter than 3 frames or still. Where nothing is
  accepted the frame stays empty: no interpolation, no guess.
- **Filled points** record source "tracknetv3" and TrackNetV3's score, and every later stage takes them as
  detections (a flight never replaces one). The stages after the ball run unchanged: second pass, flight fill,
  contacts, type rules, the contact model as fitted, calls version 1.1.
- **Beside the frozen versions:** `scripts/ball_v1_4.py --build` runs the flight, contact and rally stages in
  data/v1_4/ (its derived/ links, read only, to data/derived/) and writes results_v1_4/rallies/. `--check` runs the
  default the same way: **the rebuilt logs equal results_v1_1/rallies/ on all 19 shots** (fields recording when and
  with which commit aside), and the 1.4 logs differ from 1.1's only in what follows from the ball track (events,
  outcome, start and end, the meta's serve fields; never the shot, the split, the models or the calibration).

### The numbers, and why

| Number | Try 1 | Try 2 (final) | Why |
| --- | --- | --- | --- |
| Lowest TrackNetV3 score taken | 0.05 | **0.30** | Try 1 used the track stage's own floor. On try 1's crop sheet 5 of the 8 off-ball points scored 0.16 to 0.21 and 29 of the 30 on-ball points 0.31 or more; several new unmatched tags sat on fills of 0.10 to 0.28. |
| Longest gap filled | no limit | no limit | The track stage's Viterbi has none; nothing on dev pointed at gap length. |
| Gates (speed, Viterbi costs, fixed spots, short and still runs, reflections) | the track stage's | the same | No gate had to differ for a filled point. |

### Dev, version 1.1 against version 1.4 (docs/results/dev_v1_4.md has every table)

| | Version 1.1 | Try 1 | Try 2 |
| --- | --- | --- | --- |
| Labelled-rally frames with a track point | 55.8% | 81.6% | 76.9% |
| per rally (7 / 30 / 34 / 50 / 80) | 22 / 43 / 74 / 57 / 68% | 62 / 68 / 95 / 77 / 96% | 56 / 65 / 92 / 72 / 90% |
| Labelled bounces in the final track (42) | 26 | 38 | **35** |
| of the 22 added on the second look (missed): in track / candidate / typed right / asserted | 6 / 6 / 4 / 0 | 18 / 20 / 12 / 0 | 15 / 15 / 9 / 0 |
| the same, near half (10) / far half (10) in track | 4 / 2 | 7 / 9 | 7 / 6 |
| of the 20 first labels: asserted | 5 | 4 | 4 |
| J's count: labelled floor bounces with a bounce tag (28; near 16, far 12) | 10 (6 near, 4 far) | 18 | **15 (10 near, 5 far)** |
| J's count: bounce tags with no labelled floor bounce within 5 frames | 9 of 18 (4 near, 5 far) | 23 of 40 | **17 of 31 (6 near, 11 far)** |
| Filled points on the ball (crop sheet, 40) | | 30 on, 8 off, 2 can't tell | **35 on, 1 off, 4 can't tell** |

The crop sheet is `docs/figures/filled_points_dev_v1_4.jpg` (try 2, verdicts written on each cell; points in the
JSON beside it); try 1's is `..._try1.jpg`. Each cell shows the frame before, the filled frame with the point ringed,
and the frame after, at full resolution, enlarged 3 times. Try 2's one "off" is a yellow face mask in the crowd at the
top of the frame (shot 80, frame 24592); the four "can't tell" are a faint streak at the net tape, a point at the net
tape with the ball out of sight, a white streak under a dark bar at the top of the court (shot 34, frame 10225), and a point on the stand's stairs.

### The decision

| Check | Try 1 | Try 2 |
| --- | --- | --- |
| 1. More labelled bounces in the final track than the default (26) | 38: holds | 35: holds |
| 2. At least 85% of the judged filled points on the ball | 75%: fails | 87.5%: holds |
| 3. Tags gain more labelled bounces than tags with none near them | +8 against +14: fails | **+5 against +8: fails** |

**Version 1.4 stopped on dev, with no eval score.** Check 3 failed on both tries. Of try 2's 17 unmatched tags, 9 are
new, 6 of them on the far half and 8 with filled points within 3 frames. The crop sheet puts the fills on the ball, so
the new false tags come from the contact finder firing on the extra far-side track (direction changes near the far
glass and fence), not from the fill picking the wrong object.

**For the record, the scorer on dev** (docs/results/dev_v1_4.json; scored on results_v1_1's 46 logs with only the 5
dev shots' logs swapped, so the comparison is like with like): bounce recall over every candidate 17 → 22 of 42,
precision 37.8% → 34.9% (22 of 63); asserted bounces 4 of 5 right → 2 of 5 right (recall 4 → 2 of 42); racket hits,
precision lower bound 7 of 9 → 7 of 14; point leanings 1 of 3 right → 0 of 2 (none called in either); one new serve
leaning, wrong.

## Item 3: not run

The rule stops version 1.4 on dev after a failed check and one more try, so there is no eval_v1_4.json, no
eval_v1_4.md, no eval run of E's 100 ball frames, no eval funnel and no eval J count. The look at the sample match's
rallies 3 and 4 is part of item 3 and was not done either: it would build version 1.4's logs for shots outside the
19, which the stop rules out. What dev says about your question: on dev the far half's added bounces in the track go
from 2 to 6 of 10, but only 3 of 10 are typed right and none is asserted, so the far team's bounces in rally 4 could
well reach the track and still not reach the point call.

## For the deck (dev numbers: version 1.4 has no eval score)

1. **The ball track covers 77% of the labelled dev rally frames with TrackNetV3 in WASB's gaps, against 56% with WASB
   alone.**
2. **The filled points are real ball positions: 35 of 40 drawn at random are on the ball by eye (1 off, 4 can't
   tell).**
3. **Labelled dev bounces in the final track: 35 of 42, against 26 of 42.** Of the 22 the pipeline had missed, 15 now
   reach the track, against 6.
4. **But the page would gain 5 real bounce tags and 8 false ones (dev floor bounces), and the asserted bounces drop
   from 4 to 2 of 42.** The bottleneck has moved from the ball detector to the contact finder and the contact model,
   which were fitted on WASB-only tracks. So version 1.4 is not adopted: it stopped on dev, by the rule set before it
   was measured.

## Adding version 1.4 to the app (not done, from what is known, not run)

- **The Modal image** would need TrackNetV3's code (third_party/TrackNetV3, pinned) and `TrackNet_best.pt` (its
  download step is in SOURCES.md and the weights script), and the job a second ball stage on the live shots:
  `run_ball.py --model tracknetv3 --shots live` before the flights, which would take `--pipeline-version 1.4`
  (scripts/run_video.py's stage list).
- **Run time per 60 s clip (about 1,800 frames), from the Mac's measured speeds:** TrackNetV3 at 5.57 fps adds about
  5.4 minutes on the Mac on top of today's end-to-end 4.0 fps (about 7.5 minutes); the flight stage costs about the
  same as today (dev: 38 s against about 40 s for the same 5 shots). On the app's L4 GPU it has not been measured. The
  30-minute job limit leaves room either way.
- **go_live's reference** (data/app_test/go_live_reference.json, this Mac's run of the same cut through the app)
  would have to be rebuilt with version 1.4, because the events change; and the page's numbers (README section 7,
  eval.md) would need an eval score first, which version 1.4 does not have.
- Given the dev result, adding it would make the page's bounces and points worse, so it is not recommended without
  refitting the contact stage on filled tracks, which is a new version, not this one.

## README and LIMITATIONS: left alone, the lines for you

go_live had not committed when this session ended (`git log` has no go_live commit and the README's "Live app:" line
still reads LIVE_APP_URL), so neither file was touched. **The lines, to add once go_live has committed:**

- **README, section 7 (after the version 1.3 lines):**
  > **Version 1.4 (a fix after the freeze, measured on dev only, not on the page or in the app).** TrackNetV3 fills
  > the gaps in WASB's ball track (`scripts/ball_v1_4.py`). On the 5 labelled dev rallies the track covers 77% of the
  > rally frames instead of 56%, and 35 of 42 labelled bounces reach it instead of 26, but the unchanged contact stage
  > turns the extra track into 5 real and 8 false bounce tags, so it failed its dev check and has no eval score
  > (`docs/results/dev_v1_4.md`). It was decided on dev only; nothing was tuned on eval.
- **LIMITATIONS (dated, nothing removed):**
  > 9 Dec 2026: filling WASB's ball-track gaps with TrackNetV3 (version 1.4, dev only) puts more of the ball and more
  > labelled bounces in the track, but the contact finder and the contact model, fitted on WASB-only tracks, turn the
  > extra far-side track into about as many false bounces as real ones (dev: +5 real against +8 false bounce tags), so
  > better ball tracking alone does not improve the calls; and the fill's reflection gate does not re-run the
  > behind-wall test on filled points.

## Tests, checks and the fingerprint

- **New tests (tests/test_gap_fill.py, 10):** a default track point never moves or disappears; a gap with a peak the
  gates accept is filled (with source "tracknetv3" and its score); peaks the gates reject stay empty (beyond the speed
  limit; on a rejected reflection; at a fixed spot; a 2-frame run from nowhere); a gap at the shot's start has one
  pinned end; a gap longer than the limit is left; pinned frames must hold a candidate; and, where the derived data
  exists, on two real shots (7 and 45) every default detection stays and some gaps are filled, and the default
  flight, contact and rally stages run again give results_v1_1's logs.
- **`scripts/ball_v1_4.py --check`:** the default run again gives results_v1_1's logs on all 19 shots; the 5 version
  1.4 logs differ only in what follows from the ball track.
- **`scripts/calls_versions.py --check`:** passes (versions 1.0, 1.1 and 1.3 rebuilt equal their folders on all 46).
- **The whole suite:** 748 passed (738 before this session, plus the 10 new), in 65 s.
- **Fingerprint:** 865 files, none changed, missing or new, after every item.
- **Not this session's:** `scripts/go_live.py` has an uncommitted change (its status loop tolerates a status with
  no "state"), made at 09:26 while go_live may be running. It was left as it is and not committed.
- Nothing under demo/, dist/, results/, results_v1_1/, results_v1_3/, labels/, configs/ or data/derived/ was written;
  no port was used; no push, no deploy.

## Left for me

1. Send you the report and the crop sheet (`docs/figures/filled_points_dev_v1_4.jpg`; try 1's is
   `docs/figures/filled_points_dev_v1_4_try1.jpg`).
2. The deck, then final_links.py. If version 1.4 goes in, the "For the deck" lines above are dev numbers and say so.
   Once go_live has committed, add the README and LIMITATIONS lines above (or leave version 1.4 to the deck and the
   repo's docs).
3. Push main only (`git push origin main`; never `--all`, `--mirror` or `backup-before-rewrite`), then make the
   repository public.
4. The local folders you can delete (all gitignored): dist/site_before_t, data/scratch_t/ and data/scratch_u/, and the
   demo/qa/ folders once the deck is done. data/v1_4/ (version 1.4's stage outputs, 1.3 MB, with links into
   data/derived) can go too; `scripts/ball_v1_4.py --build` rebuilds it.
