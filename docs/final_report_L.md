# Final report, session L (Sunday 6 Dec 2026: where each point starts, events from frame 1, hits checked by padel's logic, the whole rally rebuilt in 3D)

Started **10:14:10 (+04)**, Sun 6 Dec 2026. Item 3 starts by 15:14 at the latest; nothing new but item 4 and the
report after 20:14; everything stopped at 21:44; L.done by 22:14. Folder /Users/shridharpawar/Computer_vision_test,
branch main, at daf36c9. Free space at the start: 16 GiB. Fingerprint at the start: 865 files checked, 0 changed or
missing, 0 new. No other overnight session was running (two VS Code Claude sessions from Wednesday are interactive
IDE sessions, not `claude -p`; left alone). Tree clean; no earlier report L.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 10:14 | done |
| Baseline stills | 10:20 | done: `demo/qa/l/baseline/` (48 stills, repeat-identical) |
| 1a. The serve, checked by its own bounce | 10:22 | **done** 10:53 (commit 9b0b59a) |
| 1b. Events from frame 1 | 10:45 | **done** 10:58: page swapped in (`dist/site`; previous `dist/site_before_l`) |
| 2. Version 1.2 (hits checked by padel's logic) | 10:59 | **stopped on dev** 11:05: check 2 fails and no number can move it (no logged racket hit in the labelled dev rallies is a labelled floor bounce); not scored, not on the page; the rule, the switch (`PIPELINE_VERSION = "1.1"`) and the tests are committed |
| 3. The whole rally rebuilt in 3D | 11:03 | **done** 12:15: all 11 runs finished (last 12:06); rebuilt view behind the "Flights" and "Ball path" switches, defaults K3's and "tracked" (dev hold-out 26 px against a 12 px bound); page swapped in |
| 4. Rebuild | 12:14 | **done** 12:22: page data re-exported (byte-identical), site re-exported and checked under every switch position, regression check, swapped in; clips and reels not re-rendered (below) |
| 5. Report and finish | 12:24 | done: this report, 569 tests pass, fingerprint unchanged, L.done |

No pause: `~/padel-overnight/logs/L.runs.log` has one try (started 10:14:07). Free space at the end: 14 GiB. Every
item finished well inside its time; item 2 was not unfinished but stopped by its own rule, so there was nothing to
go back to after item 3.

## Item 1a: the serve, checked by its own bounce

The test is `padel.viz.serve_bounce` (display only); its bounds, chosen on dev, are in docs/decisions.md
(session L): bounce within 1.5 m of the foot point, the ball beside the body (box widened 0.3 box heights, one stray
point allowed) for 0.5 s before, at most 0.3 box heights sideways from the bounce to the hit, no floor or racket
contact and no fitted point on the other half in the 2 s before, the same player's hit 0.2 to 1 s after; the
serve's crossing after the hit (any contact on the other half, or a fitted point, within 3 s) is recorded apart.
Serves whose own bounce is not tracked are found where they land (from behind the service line, first bounce in
the diagonal box), only at a clip's first frame or for the hit a logged "serve" came over the net from.

**Dev check** (labelled dev rallies 7, 30, 34, 50, 80): the three labelled serves the track covers (dev 80, 30,
34) are "own bounce"; dev 7 and dev 50 serve at their shot's first frame (dev 7 found where it lands; dev 50 not
found). One labelled non-serve racket hit passes: dev 30 frame 8819, which the sheet shows is a second serve (the
first, 8570, hit the net at 8584). No other labelled racket hit passes.

### Per clip

Times are clip seconds. Drop and sideways are from the test (box heights times 1.7 m).

| Clip | Logged serve | Test on its bounce | Serves the test finds (time, server, drop, sideways, bounce to hit) | In the log? | Score graphic inside the clip |
| --- | --- | --- | --- | --- | --- |
| eval 20 | 14.41 s, far left (team_A_right) | **came over the net** (fitted point on the near half at 12.6 s; 8 of 15 points away from the body) | serve at **0.00 s** by far left, found where it lands (near right box, 0.77 s); its own bounce is before the cut | no | **none**: 15-15 for all 37 s (2-2 games and no points before the cut, 15-15 from the first frame) |
| eval 18 | 3.80 s, far left | **came over the net** (near right's racket hit at 2.17 s) | serve at **2.17 s** by near right (team_B_right), found where it lands (far left box, 3.34 s); own bounce not tracked | no (the log has the return as the serve) | none (0-0 to 15-15 at 6 frames before the clip) |
| eval 67 | none (rally under way at the first frame) | n/a | none | n/a | none (40-40 from the first frame) |
| Kuwait 3 | 2.14 s, far left | **came over the net** (near left's racket hit at 0.77 s) | serve at **0.77 s** by near left (team_B_left), found where it lands (far left box, 1.90 s; its own bounce at 0.53 s has 4 points: not tracked) | no | none (games only, 2-0, from the first frame; a transition and the cut just before it) |
| Kuwait 15 | 0.97 s, near left | **own bounce** (0.6 m drop, 12 cm sideways, 0.50 s to the hit), crossing seen (net contact) | the logged one | yes | none (a transition and the cut just before it) |
| dev 32 | none (log starts mid-rally) | n/a | none | n/a | a transition at the first frame only |
| dev 80 | 0.93 s, near right | **own bounce** (1.3 m, 5 cm, 0.30 s); crossing not seen | the logged one | yes | none |
| dev 30 | 2.64 s, near left | **own bounce** (1.3 m, 15 cm, 0.47 s); crossing not seen | the logged one, and the **second serve at 10.94 s** (bounce 10.48 s, 0.7 m drop, 8 cm sideways, 0.46 s; crossing: glass far) | the second serve is in the log as a hit | game won at 20.65 s (3-3 40-0 to 4-3), 20 frames before the labelled end |

### Eval 20's story

- **The crop:** the 3 s of source before the clip (frames 5587 to 5676) are the same broadcast camera view with
  the players walking between points; the score graphic changes there (1-40 to a new game: 2-2, no points) and
  again at the cut (15-15). At the cut the players and the board advertising jump (the boards go from univé to
  Heineken): an editor's cut inside one camera view, which shots.json found (`diff_spike`). The clip opens on
  the serve's hit: at frame 0 the far left player's racket has just met the ball, which lands in the near right
  box at 0.77 s. The server's own bounce was cut off.
- **Where the point starts and ends:** it starts with that serve at 0.00 s. The score graphic reads 15-15 for the
  whole clip, so as far as the broadcast's own score shows, no point ends inside the clip; the labels' point end
  (a double bounce at 6782 to 6791) is at the clip's end.
- **13.98 s and 14.5 s:** the ball reaches the far left player low from the near half at about 12.7 s (session
  K's fit puts it on the near half at 12.6 s), stays beside her, bounces at 13.98 s about 0.5 m to her side, and
  she plays it at 14.41 s (the log's "serve") and sends it high to the right (14.6 to 16 s). By the test, the
  13.98 s bounce came over the net; she is the player who served at 0.00 s, from the same side (a next point's
  serve comes from the other side); about 4 s separate K2's "end of play" at 10.7 s from it; and the score does
  not change. So 14.41 s is a shot inside the point, not a serve, and K2's "previous point" is most likely the
  start of the same point. One reading I cannot rule out from the sheets: the slow ball may have bounced twice
  beside her (about 12.9 and 13.98 s), which would end the point there; the score graphic, unchanged for the next
  23 s, argues against it.
- **Sheets:** `demo/qa/l/serve/eval20_0-3s.jpg`, `eval20_10-16s.jpg`, `eval20_3s_before.jpg`,
  `shot_020_before_logged_serve.jpg`; score graphic crops `data/scratch_l/score_shot_020.jpg` (and the digit scan
  in `data/scratch_l/score_e20_digits.jpg`).

### Evidence (demo/qa/l/serve/)

`eval20_0-3s`, `eval20_10-16s`, `eval20_3s_before`, `eval67_first_3s`, and the 2 s before each logged serve
(`<clip>_before_logged_serve`) and each found serve (`shot_030_found_serve_8819`); crops every 3rd frame with the
track (magenta detected, cyan filled in), session K's fit through the frame's camera (green) and the players'
boxes. Score graphic crops at each change: `demo/qa/l/serve/score_<clip>.jpg` (every demo clip, from 3 s before it
to its end; a frame difference of the points column, `data/scratch_l/score_graphic.py`). No clip's score changes
inside it except dev 30's, at 20.65 s, 20 frames before its labelled point end.

### On the page (display only)

- The serve block's new last line: eval 20, eval 18, Kuwait 3 "Server's own bounce: not seen: the ball came over the
  net just before this hit, so it looks like a return, not a serve"; Kuwait 15 "seen (dropped about 0.6 m beside
  their feet, 12 cm sideways)"; dev 80 "seen (1.3 m, 5 cm)"; dev 30 "seen (1.3 m, 15 cm)".
- K2's "Server's bounce" tag reads "Bounce (came over the net, not the server's own)" on eval 20, eval 18 and
  Kuwait 3, and stays on Kuwait 15, dev 80 and dev 30.
- Serves the log does not have: dev 30 at 10.94 s, "Serve (found by its own bounce, not in the rally log)" with its
  own block (K2's lines from calls built the pipeline's way, then the new line); eval 20 at 0.00 s, eval 18 at
  2.17 s and Kuwait 3 at 0.77 s, "Serve (found where it lands, its own bounce not seen; not in the rally log)" with a
  short block (server, own bounce not tracked, where it lands; no call).

## Item 1b: events from frame 1

| Clip | Header | Shown before the log (by type) | Hidden (untyped or merged) | K2's sheets saw | Item 1a found |
| --- | --- | --- | --- | --- | --- |
| eval 20 | Start of this point, before the log picks it up at 14.41 s: serve at 0.00 s | serve 1 (0.00), bounces 3 (0.77, 6.11, 10.84), hits 3 (4.37 near right, 7.57 and 8.64 far), walls 4 (7.14 mesh, 10.18, 10.38, 13.81 glass) | 7 | hits about 3.0, 4.7, 7.4, 8.6; bounces 0.8, 6.1 | one point from 0.00 s |
| eval 18 | Start of this point, before the log picks it up at 3.80 s: serve at 2.17 s | hit 1 and serve 1 (2.17) | 4 | "the ball passed to the server" | the serve, not a pass |
| eval 67 | none: K2's line stays | none | 0 | play under way at the cut | rally under way |
| Kuwait 3 | Start of this point, before the log picks it up at 2.14 s: serve at 0.77 s | hit 1 and serve 1 (0.77), net 1 (1.37) | 4 | "the ball passed to the server" | the serve, not a pass |
| Kuwait 15 | none: K2's line stays | none (its server's bounce is K2's row) | 2 | players getting ready | own bounce, logged serve |
| dev 32 | none: K2's line stays | none | 0 | players getting ready | no serve |
| dev 80 | none: K2's line stays | none (its server's bounce is K2's row) | 0 | players getting ready | own bounce |
| dev 30 | Before the serve: play not in the rally log (not scored) | hit 1 (1.90 s: the server tapping the ball with the racket, typed racket) | 3 | players getting ready | own bounce |

On eval 20, K2's 3.0 s hit is the candidate at 2.97 s, untyped (hidden like the log's untyped contacts); K2's 4.7 s
and 7.4 s are the merged second frames of the 4.37 s and 7.57 s swings. No clip has a point the log misses, so no
point line was added. Stills: `demo/qa/l/item1b_stills/0_{0030,0090,0150,0240}_video.jpg` (eval 20 at 1, 3, 5
and 8 s) and `2_{0005,0015,0030,0060}_video.jpg` (eval 67's first 2 s: no rows before its log, K2's line).

## Regression check after item 1

`dist/site_l1b` (swapped in as `dist/site`) against `demo/qa/l/baseline/`: 8 of 48 overlay stills differ, all
inside the event panel's box (x 18 to 1125, y 474 to 929 of 1920 x 1080) and all where item 1 adds lines (eval 20
at 1.1, 7.4 and 14.9 s; eval 18 at 1.1 s; Kuwait 3 at 1.0 s; dev 30 at 0.6, 4.3 and 12.8 s); the side view and 3D
stills: 0 differ; the event list differs on the six clips with a serve line or rows before the log; no console
error. Overlay and scouting data byte-identical on all 8 clips.

## Item 2: hits checked by padel's logic (version 1.2): stopped on dev

**The dev measure** (`docs/hits_check_dev.md`, 5 labelled dev rallies, matched as the scorer matches): version
1.1 logs 19 racket hits there: 13 labelled racket, 6 with no label; **none is labelled a floor bounce, glass or
mesh**. 7 pairs of consecutive racket hits by one end with nothing logged on the other half between them; in 2
pairs both hits are labelled racket (dev 30, 8819 and 8894; dev 80, 24816 and 24848): there the other team's hit was
missed, not a hit invented.

**The rule** (`padel.events.hits_v1_2`): of two hits in a row by one end (at most 90 frames apart, no contact on
the other half between), the weaker is retyped: floor if the ball is at floor height (0.15 m), "other" if no wrist
is within 0.6 box heights, else the lower P(real) if at least 0.2 lower; a hit at floor height with no wrist in
reach is a floor bounce on its own. Everything after the type stage runs unchanged. The switch is
`PIPELINE_VERSION` in that module ("1.1" by default; `scripts/calls_versions.py --check` rebuilds results/ and
results_v1_1/ unchanged with it). Each number and why: docs/decisions.md (session L, item 2).

| Dev check | Version 1.1 | Version 1.2, first try | Version 1.2, P_MARGIN 0.2 | Passes? |
| --- | --- | --- | --- | --- |
| 1. Retypes right at least twice as often as wrong | | 2 right, 2 wrong | 2 right, 0 wrong | yes |
| 2. More labelled floor bounces shown as floor | 8 of 28 | 8 | 8 | **no** |
| 3. Racket precision up, at most 2 labelled hits lost | 0.684 (13 of 19) | 0.733 (13 lost 2: 11 of 15) | 0.765 (13 of 17) | yes |

**Check 2 cannot pass on dev:** no logged racket hit in the labelled dev rallies is within the scorer's 3 frames of
a labelled floor bounce, so no retype can add a floor tag; the floor-height rule fires on two dev hits, both outside
the labelled rallies. So, as the brief says, **version 1.2 stops here: no eval score**, no results_v1_2/, no
docs/results/ file, the page stays on version 1.1 and gets no version 1.2 switch, and the app is unchanged.
Versions 1.0, 1.1 and 1.2 on eval: not run. Item 3 builds on version 1.1's log.

What the measure says about the user's two observations: "2 racket hits can't be there in the same side
consecutively" is right as padel's logic, and the logs break it often (24 retypes over the dev shots), but on the
labelled dev rallies such a pair more often hides a missed hit by the other team than a false one; "ground hits
captured as hits" does not occur in the labelled dev rallies, so dev cannot test a fix for it. Item 3 uses the
first observation the other way round: it infers the missing hit.

## Item 3: the whole rally rebuilt in 3D (display only, not scored)

**How** (details and every rule's reason: docs/decisions.md, session L, item 3):

- `padel.v2.rally_fit` takes an optional soft anchor per knot (3 residuals, its miss in sigmas times 6 px). With
  none, the problem is session I's exactly: a test checks the residuals and the sparsity are identical, and on the
  real clips every chain with no hit in it came out with session K's RMS to the hundredth (dev 30: 16.44, 26.63,
  89.02 px).
- `scripts/v2_rebuild.py`: the log's racket hits (version 1.1's, since version 1.2 stopped; the play before the log
  included) and item 1's found serves, each anchored at the hitter's wrist lifted onto their foot plane (0.5 m);
  hits inferred by padel's logic between two hits in a row by one end; session K's chains with every hit as a knot,
  solved with the anchors; bridges over the gaps from the rally's first event to its last. Runs detached
  (`data/scratch_l/launch_l.py`, 4 at a time, one thread, 90-minute limit; logs `data/scratch_l/rebuild_*.log`),
  output `data/demo_v2_rebuild/<clip>.json`.
- `padel.viz.rebuild_display` and `scripts/v2_rebuild_block.py` make the page's `rebuild` block in each
  overlay.json: one position per frame, solid only on detections within 12 px of the path and short gaps between
  them, dashed elsewhere; the serve's own bounce (where item 1a saw it) as a vertical drop at the bounce point;
  the speed off the racket and the peak height per shot; bridge flights longer than 2.5 s, running into a serve, or
  failing a physics check left out; chain flights failing a physics check replaced by an arc between their knots.

### QA per clip

Frames: from the rally's first event to its last (the serve's drop included). Hit miss: the fit's point at a hit
against its anchor (m, median / worst). Physics breaks and jumps: K3's measures, on what is drawn. All runs finished
inside the 90-minute limit.

| Clip | Frames | With a position | Solid | Dashed | Hits (anchored, inferred) | Hit miss (m) | Flights left out or replaced | Breaks | Jumps | Solve (min) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dev 32 | 703 | 703 (100%) | 381 | 322 | 15 (14, 4) | 1.3 / 10.6 | 0 | 0 | 0 | 19.9 |
| dev 80 | 667 | 651 (98%) | 308 | 343 | 14 (14, 5) | 1.3 / 6.3 | 1 arc, 2 left out | 0 | 0 | 16.5 |
| dev 30 | 563 | 434 (77%: the dead ball between its two serves) | 153 | 281 | 6 (6, 1) | 1.0 / 1.3 | 2 bridges left out | 0 | 0 | 6.4 |
| eval 20 | 1115 | 1068 (96%) | 492 | 576 | 17 (16, 5) | 0.7 / 5.5 | 1 arc, 1 left out, 2 bridges | 0 | 0 | 24.8 |
| eval 18 | 1006 | 912 (91%) | 347 | 565 | 23 (23, 5) | 1.0 / 13.1 | 3 left out | 0 | 0 | 29.7 |
| eval 67 | 752 | 718 (95%) | 366 | 352 | 8 (8, 2) | 1.6 / 5.0 | 1 left out, 1 bridge | 0 | **1** | 20.2 |
| Kuwait 3 | 970 | 965 (99%) | 660 | 305 | 23 (23, 3) | 0.6 / 10.7 | 1 left out | 0 | 0 | 39.9 |
| Kuwait 15 | 810 | 810 (100%) | 580 | 230 | 31 (31, 10) | 1.0 / 11.1 | 1 arc | 0 | 0 | 30.9 |

**Hold-out, on dev only** (every third run of 10 frames of detections hidden from the solve, the path drawn by the
same rules): dev 32 a median 8.9 px from the hidden detections (p90 178 px, 121 detections), dev 80 49.2 (162, 132),
dev 30 53.5 (295, 65); **pooled 26.2 px, p90 234 px** (318). The caption's N is 26 px. Inside the hold-out runs'
chains the hidden detections sit a median 17 to 21 px from the path; most of the error is in bridges, where a missed
bounce or hit in the gap leaves one flight to explain a V.

**The defaults, decided on dev:** the hold-out bound is 12 px (K3's bound for a drawn flight); 26.2 px fails it, so
**the side view and the 3D view stay on K3's whole-rally fit**, and the rebuilt view is the third choice of the
"Flights" switch. On the dev 80 crop sheet (`demo/qa/l/rebuild_on_video_shot_080.jpg`) the solid parts stay on the
ball (after the second solid rule), but where the ball reappears the dashed path meets it smoothly in about 6 of 10
crops; **the video stays "tracked (as now)"** and the rebuilt trail is the switch's second choice. Every other
check of the brief passes on dev: no physics break, no jump; positions on 100%, 98% and 77% of the frames (dev 30's
missing frames are the dead ball between a faulted first serve and the second serve).

**Stills** (`demo/qa/l/`): before `item3_before/<clip>_<frame>_{video.jpg,side.png,view3d.png}` and after (both
switches on the rebuilt view) `item3_after/`, for eval 20 (clip 0: frames 200, 600, 900), eval 18 (clip 1: 300, 600,
900) and eval 67 (clip 2: 200, 400, 650); crop sheets of the rebuilt path on the video:
`rebuild_on_video_shot_080.jpg` (dev, the decision), `..._shot_030.jpg`, `..._shot_020.jpg`.

**Regression check after item 3:** with both switches at today's values, the 48 stills and texts of
`dist/site_l3` equal those after item 1 exactly (0 differences, no console error); with the switches on
"checked"/"rebuild" and "rebuild"/"tracked", no console error on any clip. overlay.json differs from before only by
the new `rebuild` block (22 to 51 kB per clip); site 37 files, 92.0 MB, largest 13.2 MB. Swapped in as `dist/site`
(previous: `dist/site_l1_kept`).


## Item 4: rebuild

- **Page data:** `scripts/refresh_display.py`, `scripts/v2_page_block.py --write` and `scripts/v2_rebuild_block.py
  --write` run again on all 8 clips: byte-identical (no file under `demo/data/` changed).
- **Site:** `scripts/export_site.py --serve-check --port 8010 --out dist/site_l4`: 37 files, 92.0 MB, largest
  13.2 MB, all 38 URLs served and fetched once on 8010 (the export's own server, stopped by it). Swapped in as
  `dist/site`; kept beside it: `dist/site_l3_kept` (item 3's, identical), `dist/site_l1_kept` (item 1's) and
  `dist/site_before_l` (K3's).
- **Headless Chrome** (`~/padel-overnight/l_regress.py`, served on 8010 and stopped by it): 48 stills (6 per clip)
  under each switch position: "Flights" whole-rally fit, checked flights and rebuilt, with "Ball path" tracked and
  rebuilt (v2/tracked, v2/rebuilt, checked/tracked, checked/rebuilt, rebuilt/tracked, rebuilt/rebuilt): no console
  error, and the overlay, side view and 3D view all draw in every still (`data/scratch_l/ink_check.py`).
- **Regression check, last time:** with both new switches at today's values, against `demo/qa/l/baseline/`: the only
  differences are item 1's (8 overlay stills, all inside the event panel; the event lists of 6 clips; K2's line
  replaced by the header on eval 20, 18, Kuwait 3 and dev 30); against item 3's stills: identical.
- **Clips and reels: not re-rendered.** The video's default did not change. The panel's lines did change on the
  page (item 1), but the renderer (`padel.viz.render.live_badges`) draws only the tags: a re-render would put the
  play before the log on the reels as tags without their header ("not in the rally log, not scored") and still
  without the serve block, which the reels never had (K2 and K3 did not re-render either). So the reels keep
  session J's panel, as they did after K2 and K3; 14 GiB were free, so space was not the reason.

## Tests, fingerprint, what changed on the page

- **Tests:** the whole suite once at the end: **569 passed** (189 warnings, as before). New: `tests/test_serve_bounce.py`
  (8: own bounce, came over the net, a fitted point counts, arrived not dropped, not tracked, no hit, the diagonal
  from where the server stands, the landing box), `tests/test_hits_v1_2.py` (7: the brief's five and two more),
  `tests/test_rebuild_display.py` (5), two solver tests in `tests/test_v2_rally_fit.py` (anchors off is session I's
  problem exactly; an anchor places an unseen knot); the page test drives the header line, the found serves and
  both new switches.
- **Fingerprint:** after items 1a, 1b, 2, 3 and 4 and at the end: 865 files checked, 0 changed or missing, 0 new.
  `scripts/calls_versions.py --check` after item 2: results/ and results_v1_1/ rebuild unchanged.
- **Nothing scored:** no score_eval run, no file under results/, results_v1_1/, labels/, configs/,
  data/derived/events/ or docs/results/ written; nothing of this session under data/derived/.
- **What changed on the page:** item 1's lines (the serve block's own-bounce line, the server's bounce tag where the
  ball came over the net, the serves the log does not have, the play before the log with its header, in the panel
  and the event list only); the "Flights" switch's third choice and the "Ball path on the video" switch (both off
  by default); overlay.json's `rebuild` block; events.json's `before_log`, `before_log_tag_counts`, new rows and
  the serve line (documented in demo/README.md). The ring, the trail, the tags of the log, the point and serve calls
  of version 1.1, K2's serve block lines and K3's side and 3D views are unchanged in their default view (the
  regression check). Ports: only 8010, each server stopped by the script that started it.
- **Committed:** 9b0b59a (1a), 5b37ec9 (1b), 067d586 and a report commit (2), 45a33f5, 9e377a1, 78fabbb (3), and this
  report. QA stills and sheets (`demo/qa/l/`) and scratch scripts (`data/scratch_l/`) are not committed, as no
  session's QA images are; the rebuild runs are in `data/demo_v2_rebuild/` (gitignored).

## Left for me, in order

1. **Item 1a disagrees with the rally logs and with your eval labels** (nothing was changed; both are frozen):
   - **eval 20:** the log's serve at 14.41 s (6109) and your labelled serve at 6126 are, by the test, a shot inside
     a point that started with the serve at 0.00 s (the score graphic reads 15-15 for the whole clip; the same
     server, same side; the ball came over the net before the 13.98 s bounce). The one reading I could not rule
     out: a slow ball bouncing twice beside the far left player (about 12.9 and 13.98 s), which would end the point
     there, though the score does not change for the next 23 s. Sheets: `demo/qa/l/serve/eval20_10-16s.jpg`,
     `eval20_0-3s.jpg`, `eval20_3s_before.jpg`, `score_e20_digits.jpg`.
   - **eval 18:** the log's serve (3.80 s, far left) is the return of near right's serve at 2.17 s (from behind her
     service line, landing in the far left box at 3.34 s); your labelled serve is at 4041 (2.84 s, far left), between
     the two. Sheet: `demo/qa/l/serve/shot_018_before_logged_serve.jpg`.
   - **Kuwait 3:** the log's serve (2.14 s) is the return of near left's serve at 0.77 s (no labels).
   - **dev 30:** frame 8819 (10.94 s) is a second serve (the first hit the net at 8584), labelled a plain racket hit.
     Sheet: `demo/qa/l/serve/shot_030_found_serve_8819.jpg`.
   - What a pipeline rule would change ("a rally starts at a serve that follows the server's own bounce, and a live
     shot can hold more than one point"), per clip: docs/decisions.md, session L, item 1a. Decide whether it
     becomes a later version.
2. **Look at the rebuilt view** on the page (Flights: "whole rally, rebuilt"; Ball path: "whole rally (rebuilt)").
   Its dashed parts are honest about their error (26 px median on dev) and it is not the default; the defaults are
   one constant each in `demo/app.js` (`FLIGHTS_DEFAULT`, `BALL_PATH_DEFAULT`), then `scripts/export_site.py`.
3. **Version 1.2 is not shipped:** to test "ground hits captured as hits" it needs dev labels where a logged racket
   hit is a floor bounce (the 5 labelled dev rallies have none). `PIPELINE_VERSION` stays "1.1".
4. **Reels:** if you want the play before the log on the rendered reels, the renderer needs the header line first
   (`padel.viz.render`); then `scripts/render_demo_video.py`.
5. **Everything from sessions J and K3's lists still stands** (make the repository public and push `main`, never
   `backup-before-rewrite`; fill LIVE_PAGE_URL and DECK_URL; upload `dist/site/`, now 37 files, 92.0 MB; the deck).
6. **Local copies to delete once you are happy:** `dist/site_before_l`, `dist/site_l1`, `dist/site_l1_kept`,
   `dist/site_l3a`, `dist/site_l3_kept`, `dist/probe_l.html`, `data/scratch_l/`, `demo/qa/l/` (stills and sheets),
   plus K3's list. Keep `data/demo_v2_rebuild/` (the page's rebuilt block is made from it).
