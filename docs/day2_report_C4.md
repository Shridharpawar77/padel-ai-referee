# Day 2 report, session C4 (far-side bounces, fixes from the demo)

Wednesday 2 Dec 2026, 16:25 to about 17:20 (UTC+4). Plan: `~/padel-overnight/overnight-C4.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C4").
Failures and assumptions: `LIMITATIONS.md` (entries dated "2026-12-02 (session C4)").

No labels exist yet, so **nothing below is an accuracy number**. Every
"what I saw" is my own look at dev shots, for development only. Eval shots
were only run through the pipeline, never looked at.

**In one paragraph:** the far-side gap is real, but part of it is a near
excess and most of the rest is the ball tracker, not the contact types. On dev, far floor contacts were 44 against 84 near; C4
adds 4 far bounces from the rally's structure, and its other fixes remove 3
wrong far "floors" (two side-wall contacts and one made by a false track
point), so the far count is 45 and the near count 76 (37% far, from 34%).
Most "missing" far bounces are not misses of the contact stage: in 19 of
the 45 dev windows that should hold one, the ball never reaches the far
floor in the image (the far player took a lob in the air), and in most of
the rest the ball tracker has no detection at the bounce. The near count was
inflated too (23 of 84 near floors were within 8 frames of another). The
five demo fixes are in; one of them (removing still false points) cost dev
shot 32 its serve, which had only been found through a false point.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Measure the gap | done | table below; `data/qa/events/c4/counts_per_half.csv` |
| 2 | Find the far-side bounces | done; 4 on dev rallies (1 eval, 2 straddle) | `src/padel/events/rally_structure.py`, `far_bounces.py`; `scripts/qa_far_bounces.py`; `data/qa/events/c4/topview_dev.jpg`, `far_bounces_dev.jpg` |
| 3a | Bounces outside the side walls | done; 9 dev contacts retyped | `src/padel/events/enclosure.py` |
| 3b | Court fit that jumps | done; shots 30 (9071-9121) and 25 (7669) fixed and re-run | `src/padel/court/jumps.py`, `scripts/check_court_jumps.py`, `data/qa/events/c4/court_jumps/` |
| 3c | Serve self-bounce speed | done; shot 80's serve found | `contacts.arrival_step_px`, `serve_calls.arrives_slowly` |
| 3d | Static false track points | done (net-band point looked at, not fixed) | `padel.ball.track` (fixed spots, isolated still runs) |
| 3e | Airborne contacts' court point | done | `rally_builder.event_court_m` |
| 4 | Re-run and wire it in | done | rally logs rebuilt and validated; `build_review.py` runs the court check; run once |
| 5 | Report and finish | done | this file, LIMITATIONS.md |

Tests: 354 passing (`~/.venvs/padel-cv/bin/python -m pytest -q`), 18 more
than C3's 336: windows and the far kick on a synthetic far bounce
(`tests/test_far_bounces.py`), the side-wall retype, the court jump on a
still and a panning synthetic picture, still false points, the robust
arrival speed, and null court points. `after_review.py`'s synthetic end-to-end
test passes with the new fields.

Commits: the far-bounce search; side walls and null court points; the court
jump; still false points; the serve speed; the wiring; this report.

## 1. The gap on dev (before C4)

From the rally logs as C3 left them (copied to `data/derived/events/c4_before/`
at the start), per dev rally. Hits are racket and body contacts by side;
"floor far after C4" is the final count.

| Shot | Hits near | Hits far | Floor near | Floor far | Floor far after C4 |
| --- | --- | --- | --- | --- | --- |
| 2 | 2 | 9 | 4 | 3 | 3 |
| 7 | 0 | 0 | 1 | 0 | 0 |
| 9 | 1 | 5 | 4 | 0 | 1 |
| 11 | 2 | 4 | 2 | 3 | 3 |
| 12 | 4 | 10 | 5 | 3 | 3 |
| 14 | 2 | 5 | 0 | 3 | 3 |
| 25 | 3 | 11 | 9 | 4 | 4 |
| 27 | 2 | 2 | 1 | 0 | 0 |
| 30 | 2 | 1 | 6 | 1 | 0 |
| 32 | 3 | 13 | 8 | 1 | 0 |
| 34 | 0 | 5 | 1 | 1 | 1 |
| 37 | 2 | 0 | 2 | 2 | 2 |
| 50 | 0 | 2 | 2 | 3 | 3 |
| 52 | 1 | 4 | 3 | 1 | 1 |
| 53 | 1 | 4 | 1 | 2 | 2 |
| 55 | 3 | 0 | 1 | 0 | 0 |
| 57 | 1 | 6 | 2 | 1 | 0 |
| 58 | 1 | 10 | 0 | 3 | 3 |
| 59 | 1 | 13 | 8 | 2 | 2 |
| 72 | 0 | 8 | 1 | 3 | 4 |
| 73 | 2 | 5 | 5 | 2 | 2 |
| 75 | 4 | 9 | 6 | 0 | 1 |
| 77 | 1 | 4 | 4 | 0 | 0 |
| 79 | 1 | 5 | 3 | 1 | 1 |
| 80 | 3 | 10 | 5 | 5 | 6 |

Totals: hits 42 near against 145 far; floor contacts 84 near against 44
far (34% far). Two things stand out besides the far gap:
- **Far hits are over-counted and near hits lost.** In padel the teams hit
  in turn, so the two counts should be close. C2's far box test fires on
  several frames of one swing and on far players near a passing ball; the
  near ball is often lost close to the camera.
- **Near floors are inflated.** 23 of the 84 sit within 8 frames of another
  near floor contact (dev shot 32: 9249 and 9253; 9372, 9376 and 9380). A
  ball does not bounce twice on one half in a quarter of a second: these are
  the near back glass and the floor typed alike, or two candidates on one
  bounce. So the near/far imbalance is partly a near excess.

**Far-side exchanges by eye** (dev shots 9, 32 and 80; stroboscopic images
of each window, where every pixel shows the frame it was most ball-coloured,
and crop strips; scratch files, not kept). Each far bounce I could see, and
what the pipeline did:

| Shot | Bounce (frames) | What it is | Pipeline before C4 |
| --- | --- | --- | --- |
| 9 | 1515 | serve self-bounce, far right | floor (C2) |
| 9 | 1619 | bounce in front of the far-left player | typed other (C2 candidate at 1619) |
| 32 | about 9216-9219 | serve self-bounce, far left | ball lost near the floor: the track starts at 9216 with the ball already rising; C2's "other" at 9223 is 4 frames late |
| 80 | 24715 | lob landing deep on the right | floor, placed (8.9, 19.7) m |
| 80 | about 24786-24798 | drive landing deep, at the back-wall base, then rising | typed far glass at 24798 |
| 80 | 24930 | bounce before the far player's return | floor, placed (5.7, 17.4) m |

No far bounce I could see was typed floor but placed clearly wrong. Windows
with no far bounce to see: shot 32, 9261-9292 and 9497-9539 (lobs the far
player smashed in the air; the floor point runs out to 30-58 m); shot 80,
24655-24683 and 24816-24848 (the window's far "hit" is a still false point;
the lob comes down in the next window, or goes to the near side); shot 9,
1628-1650 (one swing split into two hits). Shot 32, 9738-9803: the ball
flies along the camera's line of sight to the far glass (9744-9759, image
steps slowing from 19 to 3 px with no kink); I could not tell whether or
where it bounced.

## 2. Far-side bounces from the rally's structure

**Windows** (`padel.events.rally_structure`): before every far hit the ball
must touch the far floor once, after the near team's shot, unless the far
player volleys. Hits within 15 frames count as one swing (the last kept). A
window runs from the previous far hit, or from the last moment the ball was
certainly on the near half if later, to the far hit. "Certainly near": a
near player's hit, or a detection whose floor point is 0.5 m short of the
net (a ball in the air maps further from the camera, never nearer). A last,
open window runs to the end of the track when a far contact shows the ball
went there. A volley is assumed when the receiver stands 0.5 m or more
inside the far service line, or C3's hit is 1.8 m high or more. Bounding
the windows by near events alone was tried first and gave 48 windows on 23
dev shots, because the near ball is lost so often (shot 80: one "visit" ran
7 s over several exchanges); anchoring on the far hits gives 86.

On dev: 86 windows; 22 already hold a far floor contact, 19 look like
volleys, **45 need a bounce**. Of those 45, 19 never show the ball on the far
floor in the image (lobs taken in the air: no bounce is missing there), and
most of the rest have no detection where the bounce should be.

**Search** (`padel.events.far_bounces`): an image cue tuned for the far
half. At a far bounce the ball, moving away from the camera, starts to climb
the image faster (its vertical velocity flips). The kick is the change of
the image's vertical velocity over C2's 3-frame windows, divided by the
camera's pixels per metre of height at the floor point, in m/s: far balls
move fewer pixels, so a pixel threshold tuned near is too strict far. A
frame qualifies only with its floor point on the far half (0.5 m past the
net, 0.3 m margin), not by a near player (a near volley at the net also
kicks upwards and maps onto the far half), not within 4 frames of a hit,
with the ball rising afterwards and not reversing across the image. The
window's best frame is accepted at a kick of 5 to 30 m/s: on dev the best
frames of windows without a visible bounce scored -3.4 to 2.0 m/s, the
bounces 5.7 to 12.6 m/s; nothing fell between, so the threshold is not
what limits recall. A 35.7 m/s kick at a far player's swing (shot 79, frame
24110) is rejected by the upper bound.

**Accepted on dev rallies:** shot 9 frame 1619 (12.5 m/s), shot 72 frame
22004 (7.5), shot 75 frame 23154 (5.7), shot 80 frame 24798 (12.6); plus
shot 59 frame 17501 (11 m/s), just before that rally's start. All five
look like a ball falling then rising on the far floor in the crops
(`far_bounces_dev.jpg`); 24798 may be the glass contact right after a deep
bounce (see the failures). Each became a floor contact with
`type_source: "rally structure"` and a `rally_structure` block (window,
receiver, kick, velocities, rule); three retyped a C2 "other", one a same-frame
C2 "glass". A wall call 2 or 3 frames after the bounce is kept beside it.

**Floor, then glass:** a far glass contact inside a window does not stop the
search; the kick is looked for before it, and a glass candidate 2 or 3
frames after an accepted bounce is kept.

**Routes not used:** the brief's route (i), C3's floor fit at C2's other or
far-glass candidates, has almost nothing to work with: of 223 far other,
glass and mesh candidates on dev, 116 have no joint fit (too few detections
on a side), 86 never tried floor (the ray meets the floor outside the
court), 12 had an invalid floor fit, 2 a valid one. A kick across track gaps
(velocity before a gap against after it) found 3 cases on dev, the
strongest just behind the net and more likely a near volley; not added.

**Landing point:** the bounce pixel through the homography (no joint fit was
good at any of them); its in/out sigma adds the ball's image speed times one
frame to the 4 px, before the homography's Jacobian (about 0.5 m along the
court on the far half).

## 3. Fixes from the demo report (checked on dev)

- **Bounces outside the side walls** (`padel.events.enclosure`): a floor
  point more than 2 sigma beyond a side wall's line becomes a contact on that
  wall (glass or mesh by the panel where the image ray meets it) and loses
  its in/out call. 9 dev contacts: shot 30 frame 8676 is now mesh on the
  left wall, 0.4 m up by the net post (as the demo still shows); shot 32
  frame 9262 mesh on the right wall. Shot 32 frame 9670 (x = -0.02 m) stays
  a floor bounce: on the line within its sigma.
- **Court fit that jumps** (`padel.court.jumps`): a sample is rejected when
  the court's landmarks move by more than 20 px (median) from the last
  consistent sample while the picture, measured by optical flow on the
  background with the graphics masked, moves by at most 4 px. It falls back
  to that sample's homography, keeps its own as `H_fit`, and is flagged.
  Over the 46 live shots it flags shot 30 frames 9071-9121 (64-68 px) and
  shot 25 frame 7669 (66 px), both dev, both cases C2 had doubted and blamed
  on a view change. The QA images show the fallback on the painted lines
  and the rejected fit locked onto the wrong lines
  (`data/qa/events/c4/court_jumps/shot_030_09101.jpg`). Shots 25 and 30 were
  re-run: cameras (all 64 of shot 30's samples now ok, f 2,676-2,751 px),
  players with pose (215 foot points changed on shot 30, all from 9067 on,
  up to 4.6 m), ball tracks, flights, contacts and rallies. A first version
  using the largest landmark move flagged half of all samples: good fits
  wobble up to 15 px at one corner.
- **Serve self-bounce** (`contacts.arrival_step_px`): shot 80's serve was
  rejected because one track point on the server's raised racket (frame
  24418) entered C2's 3-frame arrival window: 0.26 box heights per frame
  against the 0.15 bar. The arrival speed is now the median of the last 3
  single-frame steps (0.10 there), unknown when the step into the bounce
  frame is itself a jump. On dev serves: 9 kept (1519), 80 found (24430),
  32 lost (see 3d). Shot 27's low retrieval (8205), which C3 judged not a
  serve, is no longer proposed; two mid-rally "serves" the median alone let
  in (shots 12 and 58) are kept out by the jump test.
- **Static false track points** (`padel.ball.track`): fixed spots (peaks
  within 4 px in at least 10 frames of a shot) and isolated still runs (3 or
  more detections, every step at most 9 px, no ball on either side) are
  removed and the Viterbi re-run. Shot 32's points at 9875-9878 and
  9882-9884 are gone. Dev tracks lost 183 of 6,103 detections; of 16
  removed runs checked by eye, 15 were heads, graphics, the far wall or balls
  held or resting, one (shot 32, 9481) looked like a slow real ball. **Side
  effect:** shot 32's serve (9227) is no longer proposed: it was found only
  because the old track jumped to the fixed spot (1124, 145) three frames
  after the hit. The net-band point (shot 32, 9736) is not fixed: a white
  spot on the net's bottom band scored 0.48 against the real ball's 0.32, 35
  px away; it fires in 3 frames, not a fixed spot.
- **Airborne contacts' court point:** a racket, body, net or "other" contact
  now has `court_m: null` unless the flight gives its 3D point; wall
  contacts keep their point on the wall, floors their floor point. On dev
  rally logs 349 contacts have a null court point.

## 4. Wiring

- `scripts/detect_contacts.py` runs the far-bounce search and the side-wall
  retype after C2's rules and C3's flight evidence; each contacts file gets a
  `far_bounce_search` report per window (best frame, kick, accepted, how).
- Rally logs rebuilt for all 46 live shots and validated
  (`event_log.validate()`); a rally-structure bounce's in/out evidence says
  `found_by: "rally structure"` and its extra pixel sigma.
- `after_review.py` passes the dev sigma multiplier to the contact stage
  (the side-wall test uses it); its synthetic end-to-end test passes. New
  contacts carry every feature the learned contact step uses.
- **Speed** (`docs/results/speed.md`, refreshed): the far-bounce search and
  side-wall retype run inside the contact stage (9,829 fps with them); the
  track's still-point passes slow the track stage to 30,572 fps (from
  76,518), still negligible. The court-jump check is not in the table: about
  25 s over the 46 shots, almost all of it decoding the sample frames. End to
  end over the timed stages: 4.0 fps (3.9 before).
- `build_review.py` now runs `check_court_jumps.py` first; it was run once at
  the end (17:10 to 17:16: 44 review clips, frame timing ok on all; the flight stage took 253 s on 7 processes; the court check changed nothing). It does not re-run the players' pose for a shot the
  court check changes; the script prints those shots.

## Before and after on dev (no accuracy)

Over the 25 dev rally logs (310.6 s before, 315.3 s after: shot 32's rally
now starts at its first ball frame, not at the lost serve):

| | Before (C3) | After (C4) |
| --- | --- | --- |
| Floor contacts, near half | 84 | 76 |
| Floor contacts, far half | 44 | 45 (4 from the rally's structure) |
| Far share of floor contacts | 34% | 37% |
| Racket and body contacts, near / far | 42 / 145 | 43 / 137 |
| Contacts | 649 | 622 |
| Contacts per minute | 125.4 | 118.4 |
| Serves proposed (dev rallies) | 9 | 8 |
| In/out calls | 128 | 121 |
| Contacts with no court point | 0 | 349 |

Far floor contacts that changed: added at shot 9 (1619), 72 (22004), 75
(23154), 80 (24798); removed at shot 30 (8676, now a left-wall contact) and
32 (9262, now a right-wall contact), and shot 57 (16735: its candidate
existed only because the old track jumped to a fixed spot right after it).
Near floor contacts, 84 to 76: 6 retyped as side-wall contacts (shots 2, 9,
12, 57, 73, 75); 2 lost with the track changes (shot 52, 15362; shot 77,
23832); shot 80's serve self-bounce (24421) now lies before the rally's
start (the serve at 24430); one added on shot 30 (8895, after the court fix).

Serve proposals over all 46 shots: 13 (C3: 13); on dev: 80 gained, 27 and
32 lost.

## What I saw (in words, no accuracy)

- **The far player takes many lobs in the air.** In this final the near
  team lobbed often, and the far players answered with overheads: the ball's
  floor point runs out to 40-57 m and comes back at the hit, never touching
  the far floor. Those windows are not missed bounces, and a referee aid
  should not expect a far bounce there.
- **When a far bounce is visible, it is usually deep**, within 1-2 m of the
  back glass, and the glass contact follows within a few frames. In the
  image the ball then moves almost along the camera's line of sight: kinks
  are small and a 3-frame window can hold both contacts.
- **The tracker is the limit.** Near the far floor the ball is small, against
  a busy background, and often lost for the frames that matter; the serve
  self-bounce is typically seen only from the bounce on.
- **The court fit's own score cannot see a fit that locks onto the wrong
  lines**; the picture's own motion can.
- **Several "contacts" were artefacts of false track points**: shot 32's
  serve hit, shot 57's far floor. Removing false points takes both away.

## Failure types (dev frames)

| Failure | Example (dev) | Status |
| --- | --- | --- |
| Far bounce never detected (ball lost near the far floor) | shot 32, serve self-bounce about 9216-9219 | open |
| Far bounce typed other or far glass | shot 9, 1619 (other); shot 80, 24798 (glass) | fixed where the kick passes (4 on dev) |
| Floor and back glass within one window | shot 80, 24786-24798 | open; the accepted floor may be the glass contact |
| Window from a false far hit | shot 80, 24816-24848 (the "hit" at 24848 is a still point) | open; harmless unless a kick also passes |
| Far hits over-counted, near hits lost | 145 far against 42 near (before) | open |
| Near floor contacts duplicated | shot 32, 9372/9376/9380 | open |
| Far floor points on or beyond the far baseline | shots 11, 34, 50, 72 (top views) | open |
| Floor bounce outside the side walls | shot 30, 8676; shot 32, 9262 | fixed (retyped as wall contacts) |
| Court fit locks onto wrong lines with the camera still | shot 30, 9071-9121; shot 25, 7669 | fixed (falls back) |
| Serve rejected by a false point in the arrival window | shot 80, 24418-24421 | fixed |
| Static false points (held ball, logo, head) | shot 32, 9875-9884; a spot near (840, 115) on many shots | fixed for fixed spots and isolated still runs |
| Real slow ball removed as still | shot 32, 9481 | accepted |
| Serve found only through a false point, lost when it went | shot 32, 9227 | open (the review adds it) |
| False detection on the net band | shot 32, 9736-9737 | open |

## Decisions (details and reasons in `docs/decisions.md`)

- Far-bounce windows anchored on the far hits (one per swing, 15 frames);
  near events only trim their start, read from the homography one way.
- Volley: receiver 0.5 m inside the service line, or a C3 hit 1.8 m high.
- The far cue is an upward kick in m/s via the camera's vertical scale,
  accepted at 5 to 30 m/s, the ball rising after it; route (i) and a
  gap kick were tried and not used.
- An accepted bounce retypes a C2 "other" (or a same-frame wall call), never
  a type a good C3 flight fit chose; its in/out sigma adds one frame of
  image speed.
- Far half only (the near half has its own ambiguity and duplicates).
- Side walls: 2 sigma beyond the line; material by the panel.
- Court jump: median landmark move over 20 px with the picture still within
  4 px, against the last consistent sample; a separate script re-checks the
  existing files without refitting.
- Still false points: fixed spots and isolated still runs only; runs next
  to a jump are kept.
- Serve arrival: median of single steps, unknown after a jump into the frame;
  no rule on hits before the serve.
- Airborne contacts: `court_m` null unless placed in 3D.

## QA files to look at first

1. `data/qa/events/c4/far_bounces_dev.jpg`: the 5 far bounces found on dev
   shots, crops 4 and 2 frames before, at, and after (ring at the bounce).
2. `data/qa/events/c4/topview_dev.jpg`: per dev rally, floor bounces from
   above before (left) and after (right); near blue, far orange, rally-structure
   bounces ringed.
3. `data/qa/events/c4/court_jumps/shot_030_09101.jpg`: the rejected court fit
   (red) and the fallback (green); the other 6 images in that folder.
4. `data/qa/events/c4/counts_per_half.csv`: the per-rally numbers above.
5. `data/derived/events/contacts/shot_080.json`: `far_bounce_search`, and the
   contact at 24798 with its `rally_structure` block.
6. `data/derived/events/rallies/shot_080.json`: the serve at 24430.

## For Thursday

- The review will show far bounces as missing more often than near ones;
  the A key adds them. Watch whether the added far bounces sit in windows
  the search looked at (the contacts files list them): that says whether
  the tracker or the search is the limit.
- After the review, check C4's four dev far bounces and nine side-wall
  retypes against the answers before trusting either rule.
- Shot 32's serve and shot 30's player positions after 9071 changed today;
  the demo (session D2) rebuilds from these outputs.
