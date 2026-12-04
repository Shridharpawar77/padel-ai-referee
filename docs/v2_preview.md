# Version 2 preview: one rally solved as one physics problem (one dev rally, not scored)

Session I, 5 Dec 2026. **A preview, not part of the frozen pipeline:** the code
(`src/padel/v2/`, `scripts/v2_preview.py`) is imported by nothing the pipeline
runs, nothing is scored, and nothing goes on the page. It was run on one dev
rally only (dev shot 32; never an eval clip). Numbers: `docs/v2_preview.json`;
figure: `docs/figures/v2_preview_dev_shot_032.png`.

## Why

Today's flight stage (`padel.ball.flight`) fits each stretch of track on its
own. One camera fixes depth along its line of sight only to about 0.8 m, so a
fit can slide under the net or behind the glass and still match the pixels:
the side view hides 25 of the 54 demo flights for failing a physics check
(LIMITATIONS.md). G's camera check put the net tape within 1.5 px, so the
camera is good enough; what is missing is the physics joining one flight to
the next.

## Method

- **The path is a chain of flights** under gravity and drag (the same model
  and integrator as `padel.ball.flight`, and the same quarter-frame time
  tolerance for the interlaced broadcast), joined at **knots**: every contact
  the rally log holds (an asserted one, P(real) at least 0.5, carries its
  surface; the others are free, since their typing is weak) and every sharp
  turn in the track away from a logged contact (`padel.viz.ball_track`'s
  trail cuts: over 45 degrees). A chain ends where the ball is unseen for
  more than 15 frames (half a second): a contact may hide in such a gap.
- **Unknowns:** each flight's start state (position and velocity) at its
  first knot: 6 numbers per flight.
- **One robust least-squares problem** fits every flight of every chain at
  once to the 2D detections through each frame's camera (soft L1, 3 px
  scale, as today's stage), with stiff penalties (1,000 px per metre: a 1 cm
  violation costs as much as a 10 px miss):
  - continuity: each flight ends where the next one starts;
  - a floor knot on the floor (the ball's centre one radius up), a wall knot
    on its wall's plane;
  - the net's plane crossed above the tape (0.88 to 0.92 m) plus the ball's
    radius, unless the flight ends at a net knot;
  - the ball inside the enclosure (a radius inside the walls, above the
    floor).
- **Start:** each knot from today's flight that passed the checks through
  that frame, else the rally log's own 3D point for the contact, else the
  detection's viewing ray meeting the knot's surface (or the plane z = 1 m
  for a free knot); each flight then starts with the drag-free launch from
  its knot to the next.
- **Solver:** `scipy.optimize.least_squares` (trust region, finite
  differences with the problem's sparsity: a flight's rows depend only on
  its own 6 numbers, a continuity row on two flights'), all flights
  integrated together on a quarter-frame grid.

## The solver's own test first: a simulated rally

A known 3D rally (`padel.v2.simulate.DEMO_RALLY`: a serve, a bounce in the
far box, a lob return, a bounce, a drive that comes off the far back glass,
the last hit; 8 flights, 206 frames) projected through **dev shot 32's real
camera** with 2 px of noise, and frames 60 to 75 (inside the lob) lost. The
brief's bar: recover the heights within 0.3 m.

| Measure | Result |
| --- | --- |
| Height error, every frame: worst / median | **0.125 m** / 0.022 m (bar: 0.3 m): **passed** |
| Height error in the 16 lost frames: worst | 0.044 m |
| 3D error: worst / median | 0.54 m / 0.105 m (mostly along the camera's line of sight) |
| Reprojection RMS | 2.0 px (the noise), 98.9% of detections within 6 px |
| Penalty violations | 0.000 m |

The optimiser stopped at its 400-evaluation budget, not at convergence, with
the answer above. Heights are pinned by the floor and wall knots and by
gravity across the chain; depth along the line of sight stays the weakest
direction (worst 0.54 m, median 0.11 m). **This simulation is given the
right knots and their surfaces**, which the real rally never has (below).

The unit tests (`tests/test_v2_rally_fit.py`) run the first 4 flights of the
same rally through a broadcast-like camera (17.5 m behind the near baseline,
8.2 m up, f 2,730 px) and assert the same bar, and check that a bounce left
out of the knots is found again (a knot inserted within 3 frames of it).

## Dev shot 32, against today's per-flight fits

Dev shot 32 is a 23 s rally (frames 57 to 760) with 450 detections, 39
logged contact candidates and only 5 asserted contacts (one floor bounce,
four racket or body hits). The track's sharp-turn rule found 1 turn. Five
chains (the ball unseen for over 0.5 s splits them); **31 missed contacts
were inserted** where one flight could not explain its pixels, 11 of them
at a logged candidate's frame. That left 42 flights, a median of 9
frames each (4 to 59).

| | Today (per-flight fits) | Version 2 (one solve per chain) |
| --- | --- | --- |
| Flights that pass the side view's checks | 7 of 11 | **40 of 42** (failing: one passes 1 mm under the tape plus the ball's radius, one is faster than 45 m/s) |
| Frames of ball path the side view can draw (passing) | 154 (206 fitted) | **583** (607 fitted) |
| Reprojection RMS on the 190 detections today's flights cover | **5.25 px** | 10.1 px (83.7% within 6 px) |
| Reprojection RMS on all 450 detections | n/a (today fits only 190) | 34.0 px (64.0% within 6 px) |
| Penalty violations (net, walls, floor, continuity) | n/a | at most 1 mm |
| Net crossings, height above the floor | 4: 3.04, 3.48, 5.07, 3.93 m (all lobs) | 9: 2.05, 2.57, 1.81, 0.94, 1.79, 4.39, 2.63, 2.76, 4.95 m |

The one crossing both see at the same moment (frame 114 today, 111 in
version 2): 3.04 m today, 2.57 m in version 2. The other crossings do not
line up within 5 frames. Version 2 finds more crossings because it draws
more of the rally, and its crossings are lower, as most padel shots are.
**The reprojection RMS rose** (5.25 to 10.1 px on the same detections). The
brief expected it to barely rise, so this is not yet a fit to trust over
today's. The figure (`docs/figures/v2_preview_dev_shot_032.png`, labelled
"version 2 preview, one dev rally, not scored") shows the trade: today draws
a few long lobs; version 2 draws a whole rally's worth of shots between the
ends, off the near glass and over the net, each obeying the physics, but
each a little further from its pixels. Two of the five chains stopped at
their 600-evaluation budget rather than converging.

How the method got here (`docs/decisions.md`, session I; each run on this
dev rally only):

1. Knots at the 5 asserted contacts and the 7 turns found: flights up to
   2.5 s long spanned bounces and hits nobody logged. 229 px RMS; failed.
2. Every logged candidate as a free knot: 45 flights, 80 px RMS. One chain
   still held a 2.4 s flight over 59 detections.
3. Knots inserted where a flight cannot explain its pixels, as close as 3
   frames apart: the knots chased stray detections, and flights shrank to a
   median 5 frames that could fit almost anything (13.5 px on today's
   detections).
4. As 3, with at least 6 frames each side of an inserted knot, snapped to a
   logged candidate when one is within 3 frames, starting from the asserted
   contacts only: the numbers above.

## Limits

- **One dev rally, not scored.** No eval clip was touched; nothing here
  changes a pipeline output, a score or the page.
- **Missed contacts are the hard part.** The rally log asserts 5 of the
  rally's 20-odd contacts, so most knots are found by the fit itself
  (inserted where a flight cannot explain its pixels). A wrong knot lets
  the path turn where the ball did not; a missing one forces a compromise
  arc. This needs a real contact detector, or a search over knot positions,
  before the numbers mean much.
- **The reprojection RMS doubled** on the detections today's fits explain:
  the physics and the continuity pull each flight off its pixels by a few
  px. Some of that is the solver stopping at its budget (two chains), some
  is stray detections the soft-L1 loss still feels, and some may be real
  (the camera itself is 2 to 10 px off the court fit near the near
  baseline, LIMITATIONS.md).
- **Inserted knots are free:** a missed floor bounce gets no "on the floor"
  constraint, so its height comes only from the arcs either side.
- **Assumptions carried over from today's stage:** no spin, the FIP ball's
  mass and size, drag coefficient 0.55, and each frame's camera from the
  floor homography (square pixels, centred principal point).
- **Speed:** 27 minutes for this 23 s rally on one core (31 re-solves). A
  real version 2 would solve the Jacobian analytically or batch the finite
  differences, as today's stage does.
