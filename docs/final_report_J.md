# Final report, session J (Saturday 5 Dec 2026: tags on time, a point call that reads the bounces, missed bounces counted)

Brief: `~/padel-overnight/overnight-J.md`. Decisions with reasons: `docs/decisions.md`, section
"2026-12-05, session J".

Started **10:16 on Sat 5 Dec** (UTC+4, the Mac's clock; `date` read 10:16:21) on `main` in the right
folder; the tree was clean; fingerprint at the start: 865 checked, 0 changed or missing, 0 new.
Free space at the start (`df -h ~`): **16 GiB**. Time limits: nothing new after 13:01, everything stops
at 13:31, the report by 13:46.

## Status

| # | Item | Started | Status |
| --- | --- | --- | --- |
| 0 | Start checks | 10:16 | done: right folder, `main`, clean tree, fingerprint unchanged, 16 GiB free |
| 1 | Tags on time | 10:17 | done: no clock fault; the panel showed the newest line on top, so a tag reached the panel's fixed bottom line a median 55 frames late; now the newest line sits there from its own frame |
| 2 | Point call, version 1.1 | 10:50 | done (`ad624c8` the rule, then the page): judged after the last hit with padel's double bounce; no call without evidence; eval scored once: leans right on 6 of 12 (1.0: 4 of 12, 11 of them 0.00 defaults), none called at 0.90 |
| 3 | Bounces the page shows | 11:07 | done (counted, nothing changed): the page tags 31 of 61 labelled floor bounces (near 26 of 41, far 5 of 20); 20 of the 30 misses are not in the ball track |
| 4 | Two wording fixes | | not started |
| 5 | Rebuild | | not started |
| 6 | Report and finish | | not started |

`demo/qa/` and `data/` are gitignored, so every sheet named below is on this Mac only.

## 1. Tags on time

**Cause.** Not a clock: the page's frame equals the video's own frame on every presented frame (2,955 frames
of the three eval clips, played in headless Chrome), every tag is drawn from its logged frame, and the logged
frames are a median 0 frames (range -4 to +2) from the contact as the video shows it, with no growth over
time (every file is 29.97 fps, starts at 0 and has the frame count the page assumes). **The panel's order
was the cause:** it put the newest line on top while its bottom edge is fixed, so the line on that edge was
the oldest, and a tag moved down onto it only as older lines expired 2.5 s after their own events: a median
55 frames (1.8 s) after the visible contact. The event list highlighted every row of the last 2.5 s alike.

**Fix.** The newest line now sits on the panel's fixed bottom edge from its own frame, older lines dimmed;
in the event list only the newest event's rows are "current", older rows still in the panel a lighter
"recent". The video renderer follows the same order (the reels are re-rendered in item 5).

**Timing table** (clip frames at 29.97 fps; "visible" read off the crop sheets
`demo/qa/j/lag_0{20,18,67}_{a,b}.jpg`; page frames from headless-Chrome play logs, before on session I's
site, after on the fixed export; in brackets, frames after the visible contact):

| Clip | Event | Visible | Logged | Before: drawn / bottom line / row read as now | After: drawn / bottom line / row read as now |
| --- | --- | --- | --- | --- | --- |
| eval 020 | serve hit, far | 436 | 432 (-4) | 432 (-4) / 432 (-4) / 432 (-4) | 432 (-4) / 432 (-4) / 432 (-4) |
| eval 020 | floor, near | 687 | 687 (+0) | 687 (+0) / 690 (+3) / 690 (+3) | 687 (+0) / 687 (+0) / 687 (+0) |
| eval 020 | floor, near | 792 | 792 (+0) | 792 (+0) / 850 (+58) / 850 (+58) | 792 (+0) / 792 (+0) / 792 (+0) |
| eval 020 | racket, near | 1003 | 1004 (+1) | 1004 (+1) / 1068 (+65) / 1068 (+65) | 1004 (+1) / 1004 (+1) / 1004 (+1) |
| eval 020 | floor, near | 1065 | 1065 (+0) | 1065 (+0) / 1083 (+18) / 1083 (+18) | 1065 (+0) / 1065 (+0) / 1065 (+0) |
| eval 020 | floor, near | 1105 | 1105 (+0) | 1105 (+0) / never / never | 1105 (+0) / 1105 (+0) / 1105 (+0) |
| eval 018 | floor, near | 175 | 177 (+2) | 177 (+2) / 244 (+69) / 244 (+69) | 177 (+2) / 177 (+2) / 177 (+2) |
| eval 018 | racket, near | 743 | 743 (+0) | 743 (+0) / 806 (+63) / 806 (+63) | 743 (+0) / 743 (+0) / 743 (+0) |
| eval 018 | floor, near | 835 | 835 (+0) | 835 (+0) / 890 (+55) / 895 (+60) | 835 (+0) / 835 (+0) / 835 (+0) |
| eval 018 | racket, near | 848 | 848 (+0) | 848 (+0) / 901 (+53) / 910 (+62) | 848 (+0) / 848 (+0) / 848 (+0) |
| eval 018 | floor, near | 1057 | 1057 (+0) | 1057 (+0) / never / never | 1057 (+0) / 1057 (+0) / 1057 (+0) |
| eval 067 | floor, near | 16 | 15 (-1) | 15 (-1) / 84 (+68) / 84 (+68) | 15 (-1) / 15 (-1) / 15 (-1) |
| eval 067 | floor, near | 366 | 366 (+0) | 366 (+0) / 408 (+42) / 408 (+42) | 366 (+0) / 366 (+0) / 366 (+0) |
| eval 067 | floor, near | 544 | 544 (+0) | 544 (+0) / 599 (+55) / 599 (+55) | 544 (+0) / 544 (+0) / 544 (+0) |
| eval 067 | floor, near | 706 | 708 (+2) | 708 (+2) / 760 (+54) / 762 (+56) | 708 (+2) / 708 (+2) / 708 (+2) |
| eval 067 | floor, near | 728 | 730 (+2) | 730 (+2) / never / never | 730 (+2) / 730 (+2) / 730 (+2) |
| eval 067 | floor, near | 752 | 752 (+0) | 752 (+0) / never / never | 752 (+0) / 752 (+0) / 752 (+0) |

Bottom line after the visible contact: **before a median 55 frames (max 69, 4 never); after a median 0 (max 2)**.
The serve on eval 20 is logged 4 frames before the racket meets the ball (a pipeline matter, not moved).

## 2. The point call, version 1.1

**Causes** (one line per rally, dev, eval and Kuwait: `docs/point_calls_v1_0.md`):

- **0.00 with a leaning.** Version 1.0's rules stop at the first contact they read as point-ending. On 47 of the
  53 logged rallies (16 of 19 eval logs) racket hits came after it, so the outcome was overruled to abstain at
  confidence 0.0, but kept that early verdict's winner, which the page showed as the leaning. On eval 20 the
  verdict was at frame 6163 (clip frame 486), 20 seconds before the rally's end.
- **No double bounce at the end.** Nothing after the early verdict was ever judged. On eval 20, version 1.0's
  double-bounce rule would not fire even from the last hit: it counts bounces only on the side that did not hit,
  and the last hit (6681) is logged on the near side, the side of both bounces (6742 and 6782; clip 1065 and 1105).
  Eval 67 (708, 730, 752) would fire from the last hit.
- **"Serve · abstained 0.00, leans FAULT".** The serve verdict's confidence is set to 0.0 when a check was not
  seen (the serve's bounce), but its p stayed the product of the seen checks (below the waist, 0.37).

**The rule** (`src/padel/events/calls_v1_1.py`, behind `CALLS_VERSION = "1.1"`): the point is judged on the
contacts after the rally's last racket hit; version 1.0's other rules run unchanged; its double bounce is
replaced by padel's (two bounces in a row on one side, no racket hit between, glass, mesh and net between allowed,
within **75 frames, 2.5 s, chosen on dev**: the labelled dev double bounces are 17, 32, 64 and 68 frames apart).
Confidence: the two bounces' p times P(on that side), multiplied. No evidence: "no call" with the reason. A serve
check nobody saw and any call at 0.00 also read "no call". The tag names its rule.

**Version 1.0 left as it was:** `scripts/calls_versions.py --check`: the rally builder run again from
`data/derived/` with "1.0" gives all 46 frozen logs back (apart from when and with which commit they were made);
with "1.1" it gives `results_v1_1/rallies/`; every field of those logs but the calls equals the frozen log's
(46 of 46). The page data rebuilt with "1.0" equals session I's rows on all 8 clips. Scored results: on dev only
the serve legality and lands-in-box lines differ; on eval only the lands-in-box reliability bin (the unseen
check's stored confidence, 0.13 to 0.00). Nothing else differs.

**Dev, per rally** (version 1.0, version 1.1, labelled winner; 20 of the 25 dev rallies have no rally label, and
I did not judge their winners by eye: no time, see "Left for me"):

| Shot | Version 1.0 | Version 1.1 | Labelled winner (end) |
| --- | --- | --- | --- |
| 2 | abstained, leans near 0.00 (other; overruled: play went on after frame 499) | no call (nothing logged after the last hit) | not labelled |
| 7 | no call (no contact decides the point) | no call (no racket hit seen) | far (net) |
| 9 | abstained, leans far 0.00 (other; overruled: play went on after frame 1562) | abstained, leans near 0.00 (hitter's own side or two hits, far side) | not labelled |
| 11 | abstained, leans near 0.00 (other; overruled: play went on after frame 1987) | no call (nothing logged after the last hit) | not labelled |
| 12 | abstained, leans near 0.00 (double_bounce; overruled: play went on after frame 2491) | abstained, leans far 0.05 (double bounce, near side) | not labelled |
| 14 | abstained, leans far 0.00 (other; overruled: play went on after frame 2865) | no call (no bounce after the last hit) | not labelled |
| 25 | abstained, leans near 0.00 (other; overruled: play went on after frame 7532) | abstained, leans far 0.20 (double bounce, near side) | not labelled |
| 27 | abstained, leans near 0.00 (wall_first; overruled: play went on after frame 8197) | no call (nothing logged after the last hit) | not labelled |
| 30 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 8676) | abstained, leans near 0.12 (wall before the floor, near side) | far (double_bounce) |
| 32 | abstained, leans far 0.00 (double_bounce; overruled: play went on after frame 9453) | abstained, leans far 0.13 (hitter's own side or two hits, near side) | not labelled |
| 34 | abstained, leans near 0.00 (other; overruled: play went on after frame 10101) | no call (nothing logged after the last hit) | near (net) |
| 37 | abstained, leans far 0.00 (player_hit; overruled: play went on after frame 10565) | abstained, leans far 0.16 (hitter's own side or two hits, near side) | not labelled |
| 50 | abstained, leans near 0.00 (other; overruled: play went on after frame 15092) | abstained, leans near 0.04 (hitter's own side or two hits, far side) | far (double_bounce) |
| 52 | abstained, leans near 0.00 (other; overruled: play went on after frame 15481) | abstained, leans far 0.17 (hitter's own side or two hits, near side) | not labelled |
| 53 | abstained, leans far 0.00 (net; overruled: play went on after frame 15745) | no call (nothing logged after the last hit) | not labelled |
| 55 | abstained, leans far 0.06 (other) | no call (nothing logged after the last hit) | not labelled |
| 57 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 16676) | abstained, leans near 0.04 (hitter's own side or two hits, far side) | not labelled |
| 58 | abstained, leans near 0.00 (other; overruled: play went on after frame 17103) | no call (no bounce after the last hit) | not labelled |
| 59 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 17575) | abstained, leans near 0.09 (hitter's own side or two hits, far side) | not labelled |
| 72 | abstained, leans near 0.00 (other; overruled: play went on after frame 21964) | no call (nothing logged after the last hit) | not labelled |
| 73 | abstained, leans far 0.00 (wall_first; overruled: play went on after frame 22427) | abstained, leans far 0.01 (mesh after a bounce, near side) | not labelled |
| 75 | abstained, leans far 0.00 (other; overruled: play went on after frame 22999) | no call (nothing logged after the last hit) | not labelled |
| 77 | abstained, leans near 0.00 (other; overruled: play went on after frame 23591) | abstained, leans far 0.16 (hitter's own side or two hits, near side) | not labelled |
| 79 | abstained, leans near 0.00 (other; overruled: play went on after frame 24182) | abstained, leans far 0.14 (double bounce, near side) | not labelled |
| 80 | abstained, leans near 0.00 (other; overruled: play went on after frame 24613) | abstained, leans near 0.13 (hitter's own side or two hits, far side) | near (double_bounce) |

**Versions 1.0 and 1.1** (`docs/results/eval_v1_1.md`; eval scored once, after `ad624c8`):

| Call | Dev 1.0 | Dev 1.1 | Eval 1.0 | Eval 1.1 |
| --- | --- | --- | --- | --- |
| Point called at 0.90 | 0 of 5 | 0 of 5 | 0 of 12 | 0 of 12 |
| Point leaning shown | 4 (all 0.00 defaults) | 3; 2 no call | 12 (**11 were 0.00 defaults**) | 7; 5 no call |
| Point leaning right | 3 of 5 | 1 of 5 | 4 of 12 (without the defaults: 1 of 1) | **6 of 12** (6 of 7 leanings) |
| Serve verdicts at 0.00 with a leaning | 3 of 3 labelled | 0 (3 no call) | 2 of 4 eval logs with a serve (the 1 labelled serve was not one) | 0 (2 no call) |
| In/out | unchanged | unchanged | leans in on 30 of 31, none called | the same |

**Stills, the page itself before and after** (headless Chrome, video frame plus overlay):
`demo/qa/j/end_eval20_1114_before_after.jpg` (before "Point · abstained 0.00, leans NEAR WINS"; after "Point ·
abstained 0.17, leans FAR WINS · double bounce, near side"), `demo/qa/j/end_eval67_0760_before_after.jpg` (after
0.30, FAR WINS, double bounce, near side), `demo/qa/j/serve_eval20_0432_before_after.jpg` (after "Serve · no call
(not seen: lands in box)"). Eval 18's point now reads "abstained 0.01, leans FAR WINS · double bounce, near side".
Kuwait 3 and 15: "Point · no call (nothing logged after the last hit)" (both logs end on a racket contact).

## 3. How many bounces the page shows (counted after item 1; nothing changed)

Every labelled floor bounce (labels after the second look) of the clips with rally labels: eval 20, 18 and 67,
dev 30 and 80 (dev 32 has no rally label). Each goes to the first class that holds: a floor tag the page shows
within 5 frames; else the funnel's nearest contact candidate (the scorer's 3 frames) typed "other" (hidden as
untyped); else that candidate has another type; else the final track has the ball there (the funnel's 15 px,
+-1 frame); else not in the track. Near and far from the labelled pixel through the homography, as the funnel
does. The candidate and track stages are `padel.evaluation.bounce_funnel`'s own functions with the funnel
script's reader; recomputed for every eval rally they equal `docs/results/bounce_funnel_eval.json` row for row
(191 of 191). Script: `~/padel-overnight/j_bounce_count.py` (outside the repo: this item changes nothing).

| Clip | Half | Labelled floor bounces | Shown as a bounce tag (5 frames) | Candidate hidden as untyped "other" | Candidate typed as something else | In the track, no candidate | Not in the track |
| --- | --- | --- | --- | --- | --- | --- | --- |
| eval 20 | near | 11 | 9 | 1 | 0 | 0 | 1 |
| eval 20 | far | 4 | 1 | 0 | 0 | 0 | 3 |
| eval 18 | near | 11 | 8 | 0 | 0 | 0 | 3 |
| eval 18 | far | 6 | 1 | 0 | 1 | 0 | 4 |
| eval 67 | near | 9 | 5 | 0 | 2 | 2 | 0 |
| eval 67 | far | 2 | 0 | 0 | 0 | 0 | 2 |
| dev 30 | near | 6 | 2 | 2 | 0 | 0 | 2 |
| dev 30 | far | 1 | 0 | 0 | 0 | 0 | 1 |
| dev 80 | near | 4 | 2 | 1 | 0 | 0 | 1 |
| dev 80 | far | 7 | 3 | 0 | 1 | 0 | 3 |
| **all** | **near** | **41** | **26** | **4** | **2** | **2** | **7** |
| **all** | **far** | **20** | **5** | **0** | **2** | **0** | **13** |

Floor tags the page shows with no labelled floor bounce within 5 frames (inside the labelled rally): eval 20
5 of 13, eval 18 6 of 13, eval 67 7 of 12, dev 30 2 of 4, dev 80 3 of 7 (23 of 49).

**Read as:** of the 30 labelled bounces without a tag, at most 4 (13%, all near) are candidates a better display
could show, and showing untyped contacts would bring back many false tags; 4 are typed as something else and 2
are in the track with no candidate (the contact stage); **20 (67%) are not in the ball track at all, 13 of them on
the far half, and need a better ball tracker.** Crop sheets of the misses (the labelled pixel ringed on its
frame): `demo/qa/j/missed_bounces_eval20.jpg` (far bounces where the ball is a few faint pixels beyond the net,
a near ball rolling low by the side glass, and the last bounce typed "other") and
`demo/qa/j/missed_bounces_dev80.jpg`.
