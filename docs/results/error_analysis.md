# Error analysis (after the freeze; nothing here changed an output)

Pipeline frozen at `e89f7c5`; rally logs in `results/rallies/`. Numbers come
from `scripts/error_analysis.py` (`docs/results/error_analysis.json` holds every
row with its shot and frame), the bounce funnels (`docs/results/bounce_funnel_{dev,eval}.md`)
and the label comparison (`docs/results/label_agreement.md`). Eval: 14 finished
rallies, 97 labelled bounces (52 floor, 36 glass, 6 mesh, 3 net). Dev: 5
rallies, 20 bounces. Counts are small: read every share with its n.

## Read this first: what these labels can and cannot measure

1. **No missed contact was added in any rally.** All 20 rallies of the final
   pass, and the 8 of the first pass, have an empty `added` list
   (`data/review/answers.json`). Every labelled contact is a pipeline proposal,
   confirmed or retyped. So the funnel's detector stages (WASB peak, track,
   candidate) pass by construction (97 of 97 eval bounces had a candidate),
   and every "recall" in `eval.md` is recall among the pipeline's own
   proposals. **True detection recall is not measured.** The only evidence on
   it is Part 3's random ball frames (`ball_models.md`) and C4's look by eye
   (`day2_report_C4.md`: far bounces lost where the tracker had no detection).
2. **The labels hold physically impossible duplicates.** One event shown as
   two proposals a few frames apart was often confirmed twice: 4 pairs of
   eval floor bounces under 12 frames apart with no hit between (for example
   shot 18, 5013/5017/5021, all confirmed floor), and 15 pairs of racket hits by
   one team under 15 frames apart (one swing). E1's physical rules remove the
   second of each, so those count as missed contacts against the pipeline.
3. **The in/out label follows the service line, not the court's lines.**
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
   places inside the lines, and no label "in" was called out. The reviewer
   should confirm what "out" meant before any in/out number is quoted.
4. **The labels are noisy.** Two passes over 6 rallies agree on 53% of
   contacts (kappa 0.41) once the O-to-X rule change is set aside
   (`label_agreement.md`). Differences of a few points between dev and eval,
   or between two versions of a rule, are inside that noise.

## Bounces: where each labelled bounce was lost

The type stage, not the detector. Eval funnel (`docs/figures/bounce_funnel_eval.png`):

| Lost at | Near (56) | Far (38) | Net (3) | All (97) |
| --- | --- | --- | --- | --- |
| WASB raw peak (the track was filled in there) | 1 | 2 | 0 | 3 |
| Track, candidate | 0 | 0 | 0 | 0 |
| Type | 25 | 17 | 2 | 44 |
| In/out (floor labelled in or out) | 8 | 5 | 0 | 13 |
| Kept to the end | 22 | 14 | 1 | 37 |

The half comes from the labelled pixel through the homography; it disagrees
with the label's side (the pipeline's own guess) on 1 of 94 bounces.

**Failure types of the 60 eval bounces lost** (dev in brackets, of 10):

| Failure | Eval | Dev | Examples (shot:frame) |
| --- | --- | --- | --- |
| Rules could not place it ("other") | 19 (10 near, 8 far, 1 net) | 4 | 18:5017, 18:5021, 19:5608, 19:5624, 20:6186 |
| Lost at in/out (see "read this first", 3) | 13 | 1 | 18:4133, 18:5013, 20:6364 |
| Floor and wall confused | 7 (near) | 2 | 18:4206, 18:4791 (glass typed floor), 41:12217 (floor typed glass) |
| Removed by the one-bounce rule | 7 (near) | 1 | 20:6456, 20:6604, 41:12194, 65:19750 |
| Removed by the one-swing rule (typed racket, merged) | 5 | 1 | |
| Taken for a hit | 5 | 0 | 20:6182, 43:12491, 60:18258 (glass typed racket) |
| Lost at the WASB peak | 3 | 0 | 19:5540, 60:18232, 84:25678 |
| Floor typed net | 1 | 1 | |

Crop strips (frames -2, 0, +2): `docs/figures/errors_rules_could_not_place_it__other.jpg`,
`errors_floor_and_wall_confused.jpg`, `errors_lost_at_in_out_right.jpg`.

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
"glass" (43) and "floor" (45) on the far back glass and its base.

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

**On this footage, the hard part of officiating padel is not where the ball
lands but which surface it touched, and in what order.** Every labelled
bounce had a contact candidate; the losses are in deciding floor, glass, mesh
or racket, and one camera cannot see depth along its line of sight, so a
floor bounce, a glass touch and a ball in the air further away draw the same
pixels. Where the 3D flight fit pins the depth (gravity and drag between two
contacts), the type is right 88% of the time; where only the image rules
decide, 51%. The in/out label made the same point from the other side: the
reviewer, watching the same frames, read a painted line as the boundary,
while the padel question near the back glass is "floor before glass, or glass
first", which is an ordering question that a position call cannot answer.
And dev and eval agree on all of this (half, surface, source); the gap
between them is inside the label noise.

## What I would fix first (from this, not tuned here)

1. Type from the 3D flight wherever two contacts bound a fitted segment, and
   make the image rules abstain ("other") rather than guess between floor and
   glass near the back glass.
2. Ask the reviewer what "out" meant; if it is the service line, score the
   serve's box with it and drop rally in/out, which is "in" by construction
   on an enclosed court; replace it with "floor before glass".
3. Show one proposal per event in the review (merge candidates within the
   physical windows before proposing), so labels cannot hold duplicates; add
   missed contacts (the page supports it; none were added).
4. A far-back-glass reflection filter that works without a flight: the
   mirror test above, run on the candidates before the Viterbi.
