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
| 3. The whole rally rebuilt in 3D | 11:03 | running: solver anchor term and rebuild script committed (45a33f5), the page's block and switches committed (9e377a1); dev runs and hold-outs finished 11:28, defaults stay K3's (decisions); eval and Kuwait runs launched 11:07 (detached, 4 at a time, 90 min limit) |
| 4. Rebuild | | not started |
| 5. Report and finish | | not started |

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
| Kuwait 3 | 2.14 s, far left | **came over the net** (near left's racket hit at 0.77 s) | serve at **0.77 s** by near left (team_B_left), found where it lands (far left box, 1.90 s; its own bounce at 0.53 s has 4 points: not tracked) | no | not checked (Kuwait's graphic not located) |
| Kuwait 15 | 0.97 s, near left | **own bounce** (0.6 m drop, 12 cm sideways, 0.50 s to the hit), crossing seen (net contact) | the logged one | yes | not checked |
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
boxes. Score graphic crops at each change: `data/scratch_l/score_<clip>.jpg` (Rotterdam clips; from 3 s before
each clip to its end).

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
