# Day 2 report, session C3 (the ball's flight in 3D)

Wednesday 2 Dec 2026, 11:20 to about 14:00 (UTC+4). Plan: `~/padel-overnight/overnight-C3.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C3").
Failures and assumptions: `LIMITATIONS.md` (entries dated "2026-12-02 (session C3)").

No labels exist yet, so **nothing below is an accuracy number**. Every
"what I saw" is my own look at dev shots, for development only. Eval shots
were only run through the pipeline, never looked at.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | The flight model and fit | done | `src/padel/ball/flight.py`, `contact_fit.py`, `flight_shot.py`, `flight_run.py`; `scripts/fit_flights.py`; `data/derived/events/flights/` (46 shots) |
| 2 | Reflections | done; the mirror test finds few (10 over 46 shots) | `src/padel/ball/reflections.py`, `data/qa/events/c3/reflections_*` |
| 3 | Better ball track, hits and landing points | done | `data/derived/events/flight_tracks/`, a `flight` block beside every C2 contact, `src/padel/events/flight_contacts.py` |
| 4 | Serves | done; 13 of 46 shots get a serve (C2: 43) | `src/padel/events/serve_calls.py`, rally logs |
| 5 | Wire it in | done | rally logs rebuilt and validated; `build_review.py` runs the flight stage (run once: 44 clips, frame timing ok); `docs/results/speed.md` |
| 6 | Look at dev shots | done | `data/qa/events/c3/flights_shot_{030,032,080}.mp4`, `flights_views_shot_*.png`, `docs/results/flight_sanity_dev.md` |
| 7 | Report and finish | done | this file |

Tests: 336 passing (`~/.venvs/padel-cv/bin/python -m pytest -q`), 38 more
than this morning: synthetic floor bounces, a far-wall rebound and a racket
hit with pixel noise and dropped frames; mirrored distractors; a candidate two
frames late; the serve rule; and `after_review.py` end to end with a flights file.

Commits today, one per item: the flight model and stage; reflections; the
flight beside C2's contacts; serves; the wiring; QA; this report. Each left
the tests passing.

## What changed in the pipeline, stage by stage

```
scripts/build_ball_tracks.py   C2, unchanged: top-3 peaks -> one track per shot (Viterbi)
scripts/build_cameras.py       C2, unchanged: a pinhole camera every 10 frames
scripts/fit_flights.py         NEW: flights in 3D, joint contact fits, reflections, a second track
scripts/detect_contacts.py     C2's candidates and rules on the new track, the flight beside them
scripts/build_rallies.py       landing points from flights for in/out; the new serve rule
scripts/build_review.py        runs all of the above (the flight stage adds 4 to 6 minutes)
```

**1. The flight (new, `padel.ball.flight`).** Between two contacts the ball
is a 3D state (position, velocity) moved by gravity and quadratic drag
(k = 0.0193 per metre from the FIP ball's size and mass and Cd 0.55; RK4 at
1/60 s), seen through C2's camera interpolated to every frame (flagged camera
samples are never bridged). A segment's fit minimises a soft-L1 pixel error
(3 px scale), starting from a closed-form drag-free fit and 8 depths along the
first ray. Two facts of this footage shaped it:
- **Depth along the camera's line of sight is barely seen by one camera.**
  On synthetic flights, fits as good in pixels as the truth were metres off in
  depth. Over the real segments, the median start-position sigma is 0.81 m and
  only 54% are under 1 m. So a court fit pays a penalty for leaving the court
  box, a segment with a sigma over 1 m is "weak" and keeps C2's answer, and the
  3D answers come from the joint fits at contacts.
- **The broadcast was interlaced:** a fast ball shows one copy per field, half
  a frame apart (dev shot 30, frames 8573-8574). Each residual is therefore the
  distance to the projected path within a quarter frame either side.

**2. Joint fits at contacts (new, `padel.ball.contact_fit`).** Where two
segments meet at a candidate, both flights are refitted through one shared
point at a sub-frame time, once per type: floor (z = 0), each wall's plane,
the net's plane, or a free point (racket or body). The type with the lowest
robust chi-square plus ln(N) per parameter (minus 2 for C2's rule type) wins;
weights exp(-score/2) say how clear it is (used at 0.8 or more). A plane type
must be approached and left on its own side and give no energy back (judged
against the fit's covariance); a free point must be within 1.5 m of the
nearest player's feet, at most 3 m high, with a confident wrist within 1 m.
The time lies in the gap between the detections either side, and the split
moves by a detection when the time ends on the gap's edge. Segments that one
flight cannot explain are split; the new cut is a contact "found by the
flight" (153 of them; on dev shot 30 this found the serve hit, fitted at
frame 8570.95, that C2's finder missed).

Numbers over the 46 live shots: 1,876 segments, 695 with a court fit, 183
good single fits; 1,626 contacts (1,473 C2 candidates on the cleaned track,
153 found by the flight), 311 with a joint fit, 274 explaining the pixels well,
**219 good with a clear type** (79 floor, 52 racket, 50 far glass, 18 near
back wall, 17 side walls, 3 net). Floor-or-near-glass ties broken by the plane
the incoming flight meets first: 2.

**3. Reflections (new, `padel.ball.reflections`).** Every flight trusted in
3D is mirrored through each glass wall and projected; a candidate within 6 px
of a mirror image that the camera can see in a glass panel is a reflection,
in frames where the path is on the ball, the ball is within 3 m of the glass
and the mirror image is at least 18 px from it. The near back glass never
shows the ball to this camera (it stands behind it). Removed candidates go,
C2's Viterbi runs again, and the flights are refitted. **10 candidates over 46
shots are rejected** (dev: shot 12 x 2, shot 50 x 1). No segment ever fitted
clearly better behind a glass wall than in the court, so the behind-wall rule
never fired. The tracks' detected frames did not change (13,927 before and
after): the rejected candidates were rank 2 or 3, not the track's choice.

**Report cue (vanishing point):** on the 10 rejected pairs, the line from the
detected ball to the reflection runs within 0.03 to 8.0 degrees (median 0.7)
of the line to the wall normal's vanishing point. It holds, but partly by
construction: the 6 px gate already puts the reflection near the fitted ball's
mirror line (fitted ball: 0.2 to 5.6 degrees, median 1.6); using the detected
ball makes it a check rather than an identity.

**4. The track (a new file; C2's kept).** `flight_tracks/<model>/` holds the
track after reflections are removed, with gaps of up to 10 frames filled from
a flight that fits the pixels (`source: flight`, 608 frames) and C2's straight
line elsewhere (`interpolated`, 723 frames). C2's `ball_tracks/` is untouched.

**5. Contacts (`padel.events.flight_contacts`).** C2's finder and rules run on
the new track as before; every candidate keeps `rule_type`, `frame_c2` and
`ball_px_c2`, and gets a `flight` block (type by fit, weights, refined time, 3D
point and covariance, speeds, cost per type). The flight's answer is used
(`type_source: flight`) only where the joint fit is good **and** names the same
surface family as the rules, or the rules said "other": **178 of 1,524
candidates** (109 agreeing, 69 where the rules gave up); 30 more carry a note
"the flight fit says ..." where they disagree. Those take the fitted time and
point, the hitter (the player whose wrist, lifted into 3D, is nearest the hit
point), and for a floor bounce the landing point with its covariance (74
landing points). Every candidate gets `wrist_swing` and `flight_good` as
features for Thursday's learned step.

**6. Calls (`padel.events.rally_builder`, `serve_calls`).** In/out uses the
flight's landing point where the candidate uses the flight (sigma = the fit's
own plus a 4 px camera-model error through the homography, times the dev
multiplier); the evidence says `point_source`. The serve rule now needs a
bounce beside the server's feet (in the image), arriving slowly, then a low
racket contact by that player, who stood behind the service line at the
bounce: **13 of 46 shots** get a serve, against C2's 43. Otherwise the log says
"not seen: the rally starts mid-point" and lists why each hit is not a serve.
The waist check is in metres: ball and hips lifted onto the plane across the
court through the server's feet. Before calibration every call still abstains
(contact p is 0.5 until `after_review.py`).

**Speed (Apple M4, `docs/results/speed.md`):** the flight stage runs at 72.7
fps on 7 CPU processes (334 s for 24,272 frames in `build_review.py`'s run;
from 4 to 12 minutes during the day, with other load and older code). End to
end over the timed stages: 3.9 fps (4.2 before), still dominated by pose and
player detection.

## What I saw on dev shots (in words, no accuracy)

- **Flights through the ball.** In the QA videos the white curves (flights
  trusted in 3D) run through the detections on lobs and long drives; the top
  and side views show lobs peaking at 3 to 5 m and floor bounces in the court.
  Over the 23 dev shots, 43% of detected track frames lie within 4 px of a
  flight that fits well; the rest sit in short, straight or depth-less segments.
- **Hits found where the ball was lost.** On shot 30 the serve hit sat in a
  6-frame gap (frames 8566-8571); the split found it and the joint fit placed
  it at frame 8570.95, ball 0.79 m up, about 11 frames after the self-bounce
  (fitted at 8559.95, but left ambiguous between floor and near back glass, so
  that contact keeps C2's answer).
- **Types where the rules disagree are a coin toss.** Of 13 dev candidates
  where a good fit and C2's rules named different surfaces, the fit looked
  right about 3 times (shot 34, frame 10101: a forehand the rules called
  floor), the rules about 4 times, and 6 were unclear. Before two rules were
  added, the free type won by default whenever the plane types failed their
  physics checks; that produced "racket" hits 2.5 to 3.3 m up by the far glass
  with no player in reach (shots 12, 25, 72, 79).
- **Floor against racket is decided by the penalty, not the pixels.** The
  brief's sanity check (free-fit heights at bounces near 0) failed: at 6 dev
  floor fits the free point sat 0.14 to 1.37 m up, always at the nearest
  player's foot y. Along the camera's ray a bounce and a hit further away
  explain the pixels alike.
- **Reflections are real but rare in what the test can see.** Shot 12 frame
  2511 and shot 50 frame 15174 show a striped ball image on the left glass
  exactly at the mirror point. Before the guards, real balls next to the far
  glass were rejected as their own reflections.
- **Serves.** Most dev clips open in serve formation. Of 4 dev proposals I
  looked at, shots 9 (frame 1519) and 32 (frame 9227) are serves (the far
  server bounces the ball beside her feet, then hits); shots 75 (22995) and
  27 (8205) are low retrievals after a slow bounce. Most serves are missed:
  usually no bounce-like candidate is found before the hit.
- **Lifted heights read low.** Lifting keypoints onto the plane through a
  player's feet gives noses at 1.2 to 1.4 m and hips at 0.63 to 0.74 m (dev
  shots 30, 32, 80), 10 to 20% below what these players' bodies should give.

Sanity numbers (`docs/results/flight_sanity_dev.md`, dev, not accuracy): 43%
of detected frames within 4 px of a good flight; free-fit heights at floor
fits median 0.69 m (n = 6, see above); hit heights median 0.72 m (0.25 to 1.72
m, n = 23); speed after hits median 18 m/s (9 to 32 m/s; only the part across
the image is well seen); 28 of 31 fitted floor bounces land inside the court;
3 reflections rejected on dev (shot 12: 2, shot 50: 1).

## Failure types (dev frame examples)

| Failure | Example (dev) | Status |
| --- | --- | --- |
| Depth along the line of sight not determined by one view | shot 80, frame 24613: a ball by the net fitted on the near back mesh at 3.8 m | open; weak flag, court penalty, plane contacts |
| Interlaced fields: the ball's time uncertain by half a frame | shot 30, frames 8572-8581 (steps 17, 48, 15, 10, 39 px) | mitigated: quarter-frame residual |
| Segment hides a hit (ball lost at the racket) | shot 30, frames 8566-8571 | fixed by the split (153 contacts found) |
| Contact time stuck on a whole frame or the window edge | 111 of 282 good fits (first version) | fixed: gap bound and split moves (74 of 219 left near a whole frame) |
| Free type wins by default: "racket" by the far glass | shots 12 (2445), 25 (7654), 72 (22149), 79 (24288) | fixed: reach and wrist rules |
| Real ball rejected as its own reflection | shots 2 (501), 77 (23727), 12 (2512) | fixed: guards |
| Far-wall spot taken for the mirror of a far ball | shot 75 (22988) | fixed: within 3 m of the glass |
| Fit and rules disagree on the type | shot 80 (24752, 24613); shot 34 (10101) the other way | open: rules kept, note added |
| Floor and a racket contact further along the ray fit alike | shots 2, 9, 52, 73, 77, 80 (one floor fit each) | open |
| Serve proposed on a low retrieval | shots 75 (22995), 27 (8205) | open |
| Serve missed: no bounce candidate before the hit | most dev shots (for example shot 2, frames 483-509) | open |
| Lifted heights 10 to 20% low | shots 30, 32, 80 | open; the waist check lifts both sides alike |
| Mirror test recall low | 10 rejections over 46 shots | open |

## Decisions (details and reasons in `docs/decisions.md`)

- Drag from the FIP ball (midpoints) and Cd 0.55; RK4 at 1/60 s (1/120 s gave
  the same fits at twice the cost).
- Residuals with a quarter-frame window for interlacing (half a frame left the
  speed free).
- One-camera depth: court-box penalty (30 px/m), weak above 1 m sigma, 3D
  answers from joint fits.
- Physics checks against the fit's covariance (2 sigma), not fixed tolerances.
- BIC type choice with a small C2 prior; a type is used at weight 0.8 or more.
- Racket or body contacts need reach (1.5 m), height (3 m) and a wrist (1 m).
- The flight's answer only where it agrees with the rules or the rules gave
  up; disagreements keep the rules' answer with a note.
- Mirror test only on flights trusted in 3D, with three guards.
- Serve proposals need the self-bounce (judged in the image) and a low hit;
  the waist check lifts ball and hips alike.
- The flight stage runs on all but 3 cores, one BLAS thread each (session D
  shares the Mac).

## QA files to look at first

1. `data/qa/events/c3/flights_shot_080.mp4` (then `_032`, `_030`): green
   detections, cyan flight fill, yellow rings straight fill, white curves
   flights trusted in 3D, grey curves that fit the pixels only, red crosses
   reflections, contact labels "by fit" or "by rules", yellow discs landing points.
2. `data/qa/events/c3/flights_views_shot_032.png`: the trusted flights from
   above and from the side (curves are drawn over each segment's whole span,
   so some dip a little below the floor where they are extrapolated).
3. `data/qa/events/c3/reflections_shot_012.jpg` and `reflections_shot_050.jpg`:
   green ring the fitted ball, red ring the rejected candidate, yellow cross
   the mirror image. Counts per shot: `reflections_per_shot.csv`.
4. `docs/results/flight_sanity_dev.md`.
5. `data/derived/events/contacts/shot_030.json`: a candidate's `flight` block
   beside C2's fields, `type_source`, and `notes`.
6. `data/derived/events/rallies/shot_009.json`: a proposed serve with the 3D
   waist check (`below_waist` evidence: ball and hip heights, B's image call).

## What Thursday should check first

1. **The review page still loads** with today's proposals (`build_review.py`
   ran once at the end of the session; the only new field in
   `proposals.json` is a contact's `type_source`). The checklist in
   `docs/day2_report.md` still applies. A rebuild now takes 4 to 6 minutes
   longer for the flight stage.
2. **After the review, split the dev contact scores by `type_source`**
   (flight against rules) before trusting either: today's look by eye says
   neither is better where they disagree.
3. **Serves:** count the serves the review confirms that were not proposed
   (S answers and added serves). If many, the self-bounce detector is the
   thing to fix (a dedicated look for a slow drop beside a standing player).
4. **The lift bias:** check the camera's vertical scale on something of known
   height at the players' depths (the net tape at 0.92 m, the glass top at
   3 m), or against the players' known heights.
5. **Then decide whether the flight's types should ever override the rules.**
   The refined times and landing points are the parts most likely to help;
   the choice between floor and racket is weak by geometry.
