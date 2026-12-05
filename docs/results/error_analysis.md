# Error analysis (after the freeze; nothing here changed an output)

Pipeline frozen at `e89f7c5`; rally logs in `results/rallies/`. Numbers come
from `scripts/error_analysis.py` (`docs/results/error_analysis.json` holds every
row with its shot and frame), the bounce funnels (`docs/results/bounce_funnel_{dev,eval}.md`)
and the label comparison (`docs/results/label_agreement.md`).

**Updated by session F (3 Dec, night) after the second look.** The reviewer
reopened every rally and added the bounces the pipeline missed: 94 on eval,
22 on dev (`docs/results/second_look.md`). Eval now has 14 finished rallies
with 191 labelled bounces (111 floor, 66 glass, 8 mesh, 6 net): 97 confirmed
proposals (the first labels, which E's sections below describe) and 94
added. Dev: 5 rallies, 42 bounces (20 and 22). The section "The bounces the
pipeline missed" is new, and the funnel and "the finding that teaches
something" were rewritten; the rest is E's, on the first labels. Counts are
small: read every share with its n.

## Read this first: what these labels can and cannot measure

1. **Missed bounces were added on a second look, so detection recall is now
   measured for bounces** (floor, glass, mesh, net; never racket or player
   hits). E found every `added` list empty after the review; the reviewer had
   pressed Enter through the misses step, then on 3 Dec (16:45 to 17:35)
   reopened every finished rally and added what the pipeline missed. Before
   that, every "recall" was recall among the pipeline's own proposals and the
   funnel's detector stages passed by construction (97 of 97 eval bounces had
   a candidate). With the added bounces, 29 of 94 had no WASB peak and 71
   never reached a contact candidate (52 never reached the final track; below). Missed hits were never added,
   so hits still get precision only.
2. **The labels hold physically impossible duplicates.** One event shown as
   two proposals a few frames apart was often confirmed twice: 4 pairs of
   eval floor bounces under 12 frames apart with no hit between (for example
   shot 18, 5013/5017/5021, all confirmed floor), and 15 pairs of racket hits by
   one team under 15 frames apart (one swing). E1's physical rules remove the
   second of each, so those count as missed contacts against the pipeline.
3. **The in/out label follows the service line, not the court's lines**
   (the reviewer confirmed it on 3 Dec: I meant in front of the service line,
   K behind it). Since session F in/out is scored on serves only, as the
   serve's lands-in-box check, and rally in/out is not scored against these
   answers (`eval.md`, "In/out: what these labels can check";
   `in_out_labels.md`). E's analysis, on the first labels:
   18 of the 20 eval floor bounces labelled "out" lie within 3.05 m of a back
   wall, that is beyond a service line (6.95 m from the net), and 18 of the
   20 are inside the 10 × 20 m lines by their labelled pixel through the
   homography; only 2 of the 29 labelled "in" are beyond a service line. The
   labels agree with "out = beyond the service line" on 45 of 49 eval
   bounces, and with "out = outside the lines" on 31 of 49 (dev: 9 and 9 of
   10). From the main camera the near service line looks like a tennis
   baseline (`docs/figures/errors_out_inside_lines.jpg`: shot 18, frames 5013
   and 5017, the ball on the near service line). In a padel rally the whole
   enclosed floor is in; the service line matters only for the serve. So the
   eval in/out accuracy (17 of 27 forced, 63%) mostly measures this mismatch,
   not the geometry: matching each label to the nearest logged floor call
   within 3 frames, all 12 wrong leanings are labels "out" that the pipeline
   places inside the lines, and no label "in" was called out. With the
   second look's bounces the same check agrees on 100 of 106 eval bounces and
   27 of 28 dev (`in_out_labels.md`, which lists the 7 that disagree).
4. **The labels are noisy.** Two passes over 6 rallies agree on 53% of
   contacts (kappa 0.41) once the O-to-X rule change is set aside
   (`label_agreement.md`). Differences of a few points between dev and eval,
   or between two versions of a rule, are inside that noise.

## Bounces: where each labelled bounce was lost

Eval funnel (`docs/figures/bounce_funnel_eval.png`, `bounce_funnel_eval.md`),
the first labels (confirmed proposals) and the bounces added on the second
look (missed by the pipeline) side by side. Since session F the chain's last
stage is "asserted" (the nearest candidate's P(real) from the dev-fitted
contact model is at least 0.5, as the headline counts), not E's "in/out
right", which compared with answers that meant the service line.

| Lost at | First: near (56) | First: far (38) | First: net (3) | First: all (97) | Added: near (41) | Added: far (50) | Added: net (3) | Added: all (94) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WASB raw peak | 1 | 2 | 0 | 3 | 9 | 18 | 2 | 29 |
| In the final track | 0 | 0 | 0 | 0 | 14 | 9 | 0 | 23 |
| Contact candidate (±3 frames) | 0 | 0 | 0 | 0 | 10 | 8 | 1 | 19 |
| Type | 25 | 17 | 2 | 44 | 5 | 10 | 0 | 15 |
| Asserted (P(real) >= 0.5) | 20 | 17 | 1 | 38 | 2 | 5 | 0 | 7 |
| Kept to the end | 10 | 2 | 0 | 12 | 1 | 0 | 0 | 1 |

The half comes from the labelled pixel through the homography; it disagrees
with the label's side (the pipeline's guess for a proposal, the click for an
added bounce) on 1 of 185 near or far eval bounces. Dev (42 bounces) points
the same way: the 22 added were lost at WASB 5, track 11, candidate 1, type
1, asserted 4.

**Failure types of the 60 eval bounces of the first labels lost at the type
or detector stages** (E's analysis, before the "asserted" stage; dev in
brackets, of 10):

| Failure | Eval | Dev | Examples (shot:frame) |
| --- | --- | --- | --- |
| Rules could not place it ("other") | 19 (10 near, 8 far, 1 net) | 4 | 18:5017, 18:5021, 19:5608, 19:5624, 20:6186 |
| Lost at in/out (see "read this first", 3; a stage dropped since) | 13 | 1 | 18:4133, 18:5013, 20:6364 |
| Floor and wall confused | 7 (near) | 2 | 18:4206, 18:4791 (glass typed floor), 41:12217 (floor typed glass) |
| Removed by the one-bounce rule | 7 (near) | 1 | 20:6456, 20:6604, 41:12194, 65:19750 |
| Removed by the one-swing rule (typed racket, merged) | 5 | 1 | |
| Taken for a hit | 5 | 0 | 20:6182, 43:12491, 60:18258 (glass typed racket) |
| Lost at the WASB peak | 3 | 0 | 19:5540, 60:18232, 84:25678 |
| Floor typed net | 1 | 1 | |

Crop strips (frames -2, 0, +2): `docs/figures/errors_rules_could_not_place_it__other.jpg`,
`errors_floor_and_wall_confused.jpg`, `errors_removed_by_the_one_bounce_rule.jpg`
(E's third strip, "lost at in/out", was removed with its stage;
`errors_out_inside_lines.jpg` shows the same labels).

## The bounces the pipeline missed (the second look)

The 94 eval bounces added on the second look are exactly the ones the review
never proposed. Where the frozen pipeline loses them (table above, "added"
columns; every row with shot and frame in `error_analysis.json`,
`bounce_errors` with `source: added`):

- **The ball detector and the track lose most of them: 71 of 94 never
  reach a contact candidate (52 never reach the final track).** 29 have no WASB peak (any of its top 3)
  within 30 px and ±1 frame of the labelled ball (18 far, 9 near, 2 net);
  23 more had a WASB peak but the final track was elsewhere (14 near, 9 far).
  **TrackNetV3, run on the same frames, had a peak at 93 of the 94**, and at
  28 of the 29 that WASB missed. Crop strip:
  `docs/figures/errors_added_lost_at_wasb_peak.jpg` (the ball is plainly
  visible in each ring: small, blurred, by a player or under the net tape).
- **19 were in the track but no contact candidate was found within ±3
  frames** (10 near, 8 far, 1 net). Why the candidate rules saw no turn
  there was not checked frame by frame.
- **Of the 23 with a candidate, what dropped them:** the type stage 15
  (taken for a hit 5, E1's one-bounce rule 3 and one-swing rule 2, the rules
  could not place it 3, floor and wall confused 1, floor typed net 1), the
  contact model 7 (typed right, P(real) under 0.5), the rally structure none.
  One was typed right and asserted: shot 86, frame 26077 (glass), one frame
  from the confirmed glass proposal at 26078, so a double label (below), not
  a miss.
- **Why precision moved:** 8 logged eval candidates now match an added
  bounce and matched nothing in the first labels (5 floor on a floor, 1
  glass on a glass, 1 glass and 1 net on a floor). In the first pass the
  reviewer had answered "not a contact" to the proposal at each of those
  frames (shot 86, frame 25976: proposal rejected, bounce added at the same
  frame). So the first pass and the second look disagree there: a proposal
  drawn at the wrong pixel, or label noise.
- **The contact model was fitted before the second look.** Of the 102 dev
  candidates it was fitted on (37 real in the first labels), 4 that it
  learned as "not a contact" match a bounce added later (shot 7 frame 1256,
  floor, P(real) now 0.17; shot 80 frames 24622 "other" 0.20, 24626 floor
  0.39, 24715 floor 0.46). Refitting with them (41 real of 102) would raise
  P(real) for floor-typed candidates like these and the base rate, so more
  bounces would be asserted at 0.5: more recall, likely a little less
  precision. Not refitted: the pipeline is frozen ("Next").
- **Double labels:** 10 of the 94 added eval bounces (1 of 22 dev) lie within
  ±3 frames of a labelled contact of the same type, most likely one event
  labelled twice (shot 20, frames 6182 to 6186: four glass labels). One
  prediction can match only one of them. Leaving them out, eval recall is
  7.2% asserted and 35.4% every candidate, against 6.8% and 33.5% (`eval.md`).

**Where typing goes wrong** (eval labelled bounces, typed right / all):

| Group | Typed right |
| --- | --- |
| Type chosen by a good 3D flight fit (`type_source: flight`) | 15 / 17 (88%) |
| Type chosen by the image rules | 33 / 65 (51%) |
| A good flight fit exists at the candidate | 16 / 19 (84%) |
| No good flight fit | 32 / 73 (44%) |
| Near half / far half | 30 / 56 (54%) / 20 / 38 (53%) |
| Floor / glass / mesh | 33 / 52 (63%) / 14 / 36 (39%) / 3 / 6 |
| Fast ball (over 30 px a frame before) / slower | 11 / 14 / 40 / 83 |

Dev points the same way (flight 2 of 4, rules 9 of 14; near 6 of 12, far 5 of 8).

## False bounces

Of the 18 bounce contacts the system asserts on eval (P(real) at least 0.5),
5 match no label: 4 the reviewer called "not a contact" (18:4687 glass,
43:12606 floor, 67:20044 glass, 67:20591 floor) and 1 a racket hit typed
floor (60:18088). Among every logged candidate typed as a bounce, 118 of 174
match no label; the reviewer called 114 of them "not a contact". **86 of the
118 are on the far half** (22 near, 10 with no half), against 38 of the 97
labelled bounces: the far half is where the pipeline invents bounces, mostly
"glass" (43) and "floor" (45) on the far back glass and its base. With the
second look's bounces (session F): 110 of 174 match no label, 83 of them on
the far half (36 glass, 29 floor, 18 mesh); the 8 that now match are listed
above.
The asserted false bounces are the same 5.

### Guesses on a reflection

The reviewer saw many guesses on the ball's reflection in the glass. Every
proposal answered "not a contact" was put through a mirror test
(`padel.evaluation.reflection_check`): the camera ray through the guess,
reflected off a glass panel, must pass within 8 px of another raw WASB peak
of the same frame. C3's flight-based test asks the same with the fitted 3D
path, so it only runs where a flight was fitted.

| | Eval | Dev |
| --- | --- | --- |
| Proposals answered "not a contact" | 291 | 70 |
| ... on a reflection by the mirror test | 11 | 6 |
| ... within 3 frames of a reflection C3 removed | 0 | 1 |

Per rally (eval, queue position in the review: shot): 7: 18 (3), 20: 67 (3),
2: 20 (2), and one each in 19, 60, 62. Rally 7 of the queue is shot 18, which
also has the most "not a contact" answers of any rally (39). 10 of the 11 eval
cases are in the far back glass (18:4710, 18:4714, 20:6296, 20:6300,
67:20278-20290). C3's removal could not have caught them: it needs a fitted
flight beside the reflection, and none of these frames had one near a
reflection C3 removed. The mirror test is a lower bound on reflections: it
needs the real ball among WASB's top 3 peaks in the same frame, and when the
track follows a reflection the real ball is often not there. Strip:
`docs/figures/errors_reflection.jpg`. Every one counts as a false positive.

## Racket hits

Asserted racket contacts are right at least 75% of the time on eval (18 of
24; a lower bound, since missed hits were not added). The swing merge's 25
"real racket removed" on eval are 15 swings the reviewer confirmed twice
(duplicates) and 10 where the merge kept the frame the reviewer rejected:
the wrist-swing speed picks the wrong frame of a swing about as often as the
right one.

## Serves

14 labelled eval serves; the scorer could pair a logged serve with 2 of them
(`eval.md`: serve checks n = 2). Dev: 3 of 5. The serve rule needs a seen
self-bounce beside the server and a low hit (C3); C4 found the self-bounce
unseen when the ball is lost near the floor (dev shot 32), so a missing
self-bounce is the likely cause, not checked frame by frame on eval.

## The finding that teaches something

**Rewritten after the second look.** E wrote that the hard part is which
surface the ball touched, not seeing it, because every labelled bounce had a
contact candidate. That held only because every label was a proposal: the
labels could not contain a bounce the pipeline never saw.

**With the missed bounces added, the first loss is seeing the ball at the
bounce, and it sits in the one choice made without a labelled test.** Of the
191 eval bounces, 74 are lost before any contact candidate exists (32 with
no WASB peak, 23 not in the final track, 19 with no candidate), 59 at the
type and 45 at the contact model; 13 survive. WASB was picked over
TrackNetV3 for speed (about 6 times faster here) and cleaner QA, with no
labelled bake-off. On the bounces it missed, TrackNetV3 had a peak at 28 of
29; on 78 random ball frames it was within 15 px 81% of the time against
WASB's 65% (`ball_models.md`). So the cheapest large gain is in the ball
stage, not in the rules.

**Which surface, and in what order, is still the second wall.** Where the
3D flight fit pins the depth (gravity and drag between two contacts), the
type is right 88% of the time; where only the image rules decide, 51%. One
camera cannot see depth along its line of sight, so a floor bounce, a glass
touch and a ball in the air further away draw the same pixels. The in/out
labels made the same point from the other side: the reviewer read the
service line as the boundary, while the padel question near the back glass
is "floor before glass, or glass first", an ordering question that a
position call cannot answer. Dev agrees (22 added: WASB peak 17 of 22,
TrackNetV3 21 of 22; 16 never reach a candidate).

## What I would fix first (from this, not tuned here)

1. Put TrackNetV3 back in the ball stage: as a second opinion where WASB's
   track has a gap or the far half, or alone, measured against the reviewed
   ball frames and these bounces on dev first (28 of the 29 missed bounces
   with no WASB peak had a TrackNetV3 peak).
2. Type from the 3D flight wherever two contacts bound a fitted segment, and
   make the image rules abstain ("other") rather than guess between floor and
   glass near the back glass.
3. Refit the contact model on the dev labels with the second look's bounces
   (4 candidates flip to real); E's "out" question is settled: the serve's
   box is the in/out that the labels can score, and rally in/out should
   become "floor before glass".
4. Show one proposal per event in the review (merge candidates within the
   physical windows before proposing), and show confirmed proposals on the
   misses timeline, so labels cannot hold duplicates (10 added bounces
   double a confirmed one).
5. A far-back-glass reflection filter that works without a flight: the
   mirror test above, run on the candidates before the Viterbi.
