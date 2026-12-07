# Final report, session N (the app finds the court on other venues)

**In short:** the app never saw the Madrid court you asked for. The time box read "2.10" as 2.1 seconds, so every
try fetched a fraction of a second of the video's opening, a Paris rally. The video is also a compilation: the
Madrid point is 1:07 to 2:09, and 2:10 to 2:40 is Brussels and a World Padel Tour court. On the real Madrid point
the frozen court fit failed too, and worse than "no court": it "passed" 84% of samples with a **wrong** court (too
short, 0.3 px line error). The cause is the floor's colour (hue 112-113, on the frozen range's edge) and its
lighting (dimmer towards the near wall). **Fixed, in the app's runs only:** a fallback behind the frozen fit learns
the floor's colour, tries a dimmer near-half mask, and accepts a court only if each painted line is on paint
(stricter than before; the 4 px bound is unchanged). Through the app: Madrid 1:10-1:40 now gets its court on 100%
of samples, right by eye; the WPT court too; the grey Brussels court is refused with a message saying why. The
time box now refuses "2.10" and asks for a colon. The upload page states the frame rates. **Nothing on Rotterdam
moved:** the reference run through hosted mode is identical to session M's in every field but meta; the
fingerprint, calls_versions --check and dist/site/ are unchanged; 647 tests pass. Madrid's results beyond the court
are weak (every call abstains): reported, not tuned. Your first step: redeploy ("Left for me").

**This start: 22:58:10 (+04), Mon 7 Dec 2026.** Time rules from it: item 2 starts by 00:58 at the latest; nothing new
but item 5 and the report after 05:58; everything stopped at 07:28; N.done by 07:58.

Start checks: on `main` in /Users/shridharpawar/Computer_vision_test; no other overnight session running (the only
`run_overnight.sh` is N's; three VS Code Claude processes are interactive IDE sessions, left alone; a `python -m
http.server 8030` is yours, left alone); tree clean, HEAD e0acfb0 (session M's last commit; go_live.py has not been run
since); no earlier start of this session (no final_report_N.md). Fingerprint: 865 files checked, 0 changed or missing,
0 new. Free space: 19 GiB.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 22:58 | done |
| 1. Reproduce and find the cause | 23:00 | **done** 23:08, committed 97afc53 (cause below; sheets in `demo/qa/n/court/`) |
| 2. The fix | 23:09 | **done** 23:29, committed 3dc2901 (647 tests pass, fingerprint unchanged) |
| 3. Madrid end to end | 23:29 | **done** 23:59 (both clips through the app on 8010; stills in `demo/qa/n/app/`) |
| 4. Frame rates stated before the upload | 23:36 | **done** 23:45, committed 51b987d |
| 5. Checks and the report | 23:33 | **done** 00:01, committed 031931d (checks below); N.done written 00:01 |

## Item 1: why the app found no court

**Three things, in the order they bit.**

1. **The app never ran the part of the video you asked for.** Your three runs tonight (`data/uploads/cb6a02bb171c6350`,
   `98411ae05c320816`, `7413b19f7ce5f447`, their state.json) asked for 0 to 0.40, 1.05 to 2.09 and 2.10 to 2.40. The
   time box (`padel.app_rules.parse_time`) reads a dot as a decimal point, so "2.10" became 2.1 **seconds**: yt-dlp
   fetched 0.3 to 1.04 s from the very start of the video (the 2.10 run: 10 frames, one 0.33 s shot). Those frames are
   a Paris Premier Padel Major rally from the video's opening, in sunlight (`demo/qa/n/court/upload_7413_frame5.jpg`),
   not Madrid. The cold fit refused them ("start not plausible": the whole court is lit, so the near-half guess is
   the whole court; `app_run_2p1s_f4_frozen.jpg`).
2. **The video is a compilation:** yt-dlp reads its title as "The Best POINTS in All of Padel HISTORY" (TOP PADEL,
   7:26, 2024). The Madrid P1 point (Lebron/Galan against Chingotto/Tello, "MADRID P1" on the net) runs from about
   1:07 to 2:09 (`preview_040_130_contact.jpg`, one tile every 3 s). 2:10 to 2:40 is a close-up of Lebron, then a
   Brussels P2 rally on a grey court and a World Padel Tour rally on a blue court (`madrid_130_160_contact.jpg`).
3. **On the real Madrid footage the frozen fit still says "no court", by a narrow margin.** 1:10 to 1:40, fetched
   with the app's own yt-dlp call and rewrite (`data/scratch_n/fetch_clip.py`): one shot (frames 0 to 900, live,
   p_live 0.997, main camera). The fit passed its own check on 76 of 91 samples (84%) at a median 0.30 px, but the
   app counts a shot as calibrated only at 90% (`MIN_SELF_CHECK_OK_SHARE`), so it stops. The 15 samples that fail
   are the first 15 (frames 0 to 140): they have no previous fit to start from, the automatic reference (the cold
   fit on frame 450) failed too, and the cold fit itself passed on only 2 of the 91 samples (frames 150 and 390);
   after frame 150 each sample starts from the previous one. **Found in item 2: those 76 "passing" fits are
   wrong** (a court drawn too short, `madrid_f450_frozen_fit_full.jpg`): the pooled line error passes them.

**Why the cold fit fails on Madrid** (numbers from `data/scratch_n/court_diag.py`, which replays
`padel.court.fit.fit_frame` step by step with the frozen code; JSON lines in `data/scratch_n/diag_*.jsonl`):

| | Rotterdam dev 80 (f341) | Kuwait (f679) | Madrid 1:10-1:40 (f450) | WPT court, 2:10-2:40 (f691) |
| --- | --- | --- | --- | --- |
| Floor colour (OpenCV H, S, V, median of the lower middle) | 102, 240, 208 | 110, 206, 236 | **112, 222, 231** (H 112-113) | **114**, 203, 253 (H 111-116) |
| Floor mask (frozen: H 95-112, S >= 150, V >= 190), share of the frame | 24.7% | 26.6% | 16.1% | 12.9% |
| Its three largest regions (a region counts from 3%) | 8.3, 6.0, 5.9% | 9.4, 6.2, 5.6% | 4.7, 4.0, 2.4% | 4.1, 3.8, 1.5% |
| Near-half hull | 4-sided | 4-sided | **not 4-sided** | **none** (the kept regions' hull is under 10% of the frame) |
| White-line mask, pixels | 126,617 | 171,129 | 86,234 | 92,601 |
| Straight segments in the line mask (diagnostic only; the fit uses none) | 235 | 316 | 188 | 195 |
| Best fit's median line error (bound 4 px) | 0.21 px, ok | 0.31 px, ok | none | none |
| Refused because | | | no 4-sided quad | no near-half hull |

- **The lines are there** (your point): the white-line mask finds Madrid's lines (`madrid_f450_frozen.jpg`, bottom
  left). The fit never gets to them: it needs a first guess from the near half's floor, and that guess is what fails.
- **(a) The floor colour.** The frozen range (95 to 112) was set on Rotterdam (102). Madrid's floor sits on its top
  edge (half its pixels at 113), so the mask loses about a third of the floor (16% of the frame against Rotterdam's
  25%). Your hint was right about the colour.
- **(b) The court's size in the picture.** Madrid's camera shows the near half at about 17% of the frame against
  Rotterdam's 23%. The painted lines (service line, centre line) and a player cut the near half's floor into
  pieces, and at Madrid's scale each piece is under the 3% minimum (`FLOOR_MIN_COMPONENT_SHARE`), so the hull loses
  a service box and is not 4-sided. **Widening the hue alone does not fix it:** at 104 to 120 the mask grows to 21%
  but the hull is still not 4-sided on all 6 frames tried (`madrid_f450_hue104_120.jpg`). Joining the pieces too (a
  closing wider than a painted line) makes the cold fit pass on all 6 (`data/scratch_n/try_close.py`).
- **The WPT court in 2:10 to 2:40** is the pure colour case: hue 114, outside the range; with the range centred on
  its own hue the cold fit passes on 3 of 3 frames (0.0 to 0.24 px). **The Brussels grey court** has no coloured
  floor at all (the mask is empty; `w130_brussels_f233_frozen.jpg`), and the pre-label did not call it the main
  camera.

**Session M's "short clips often get no court" is a related but different cause.** On Rotterdam the colour is well
inside the range and the mask is whole, but the cold fit is fragile anyway: on the 540 to 560 s cut
(`diag_rot540.jsonl`), of 6 frames, 1 passed (0.0 px), 3 converged 23 to 28 px off, 1 had no 4-sided quad and 1 (a
different camera) had no floor. A long run hides this (many shots, 8 reference frames, each good sample carried to
the next); a short clip has few tries, so a few failures at a shot's start drop it under 90%. Madrid adds the colour
and the size on top, so there the cold fit fails nearly everywhere.

Clips (ffprobe): the app's 2.10 run: 1920x1080, 30 fps, 10 frames, 0.33 s. Madrid 1:10-1:40 and 2:10-2:40: 1920x1080,
30 fps from YouTube (yt-dlp's best 1080p), rewritten by the app's rewrite to 29.97 fps, 900 frames, 30.03 s. All
under `data/madrid/` (gitignored).

## Item 2: the fix

**The fallback (`src/padel/court/fallback.py`, wired in `scripts/fit_court.py --court-fallback`):** the frozen fit
runs first, unchanged. On a shot where it passed on fewer than 90% of its samples (the app's and the page's own
rule), the shot is fitted again; the result replaces the frozen samples only if more samples pass. It is on in the
app's runs (`run_clip.py` → `run_video.stages(court_fallback=True)`; local, hosted and Modal all run run_clip.py) and
off in `run_video.py`'s default. Its decisions and constants: docs/decisions.md, "session N".

**What it does, in the order the evidence forced it** (each step's sheet in `demo/qa/n/court/`):

1. The floor's hue learned from the frame (the median hue in the lower middle, the frozen range's width around
   it). Enough for the WPT court (hue 114): 0% → 100%. Not for Madrid: the hull was still not 4-sided.
2. Closing the mask so painted lines don't cut it: **dropped.** On Madrid, Rotterdam and WPT it joined the two
   halves, the "near half" became the whole court, and the refinement drew a court twice its length at 2.2 to
   2.7 px, inside the bound and wrong (`debug_union_closed.jpg`). This is where I found that the bound alone cannot
   be trusted on another venue.
3. **The frozen fit's own Madrid fits are wrong** (`madrid_f450_frozen_fit_full.jpg`): centre line on the centre
   line, far service line on the net's white tape, near service line on nothing; 0.3 px pooled. My first fallback
   had carried them to 100%. Hence the line-by-line check: each painted line must be within 4 px on its own.
   Wrong fits: the near service line at 30 px (the cap). Right fits (dev 80, WPT): every line within 1.6 px.
4. Why Madrid's cold fit goes wrong: its floor dims towards the near wall (V 243 mid court, 192 at the wall's
   middle, under 190 at the corners), so the frozen V >= 190 mask ends near the service line and every guess is
   too short. A second mask down to 75% of the floor's own brightness, closed, largest region, with a guess from
   its 4 extreme points, gives right fits on Madrid (all lines within 0.4 to 0.9 px, `try_extreme_madrid_v170.jpg`).
5. One wrong fit still got through, at frame 280: a floor guess squeezed the court between the near service line
   and the net tape, all three lines on paint, and beat the right fit carried from frame 270 on cost. The jump
   check caught it (61 samples flagged), but now the carried fit is kept while it passes and floor guesses are
   tried only when it fails: 0 jumps.
6. Two passes over the shot, forward then backward, so the samples before the first good fit start from it.

**Results with the fallback** (fit_court.py on the runs' own shots; sheets `fallback_final_madrid_w070.jpg`,
`fallback_final_w130_wpt.jpg`, every tile checked by eye):

| Shot | Frozen fit | With the fallback |
| --- | --- | --- |
| Madrid 1:10-1:40, shot 0 (91 samples) | 84% "ok", all wrong; 16% none | **100%, right** (1 floor guess, 90 carried; median 0.0 px, max 0.11) |
| 2:10-2:40 shot 3, WPT court (42) | 0% (no floor mask) | **100%, right** (median 0.0 px, max 0.22) |
| 2:10-2:40 shot 1, Brussels grey court (44) | 0% | 0%: refused (no floor colour), as it should be |
| Rotterdam dev 80 (go_live reference run) | 100% | identical: the fallback never runs |
| Kuwait run, all 8 shots, without the flag | | identical to the stored run |

**Why it cannot change Rotterdam's results:** the frozen run and run_video.py's default never pass the flag; with
the flag, the fallback runs only on shots under 90%, and dev 80 (the app's reference run) has none, so its court
samples come back byte for byte (checked with and without the flag, `data/scratch_n/check_frozen.py`). The one edit
to `padel.court.fit` is a split with the frozen defaults; fit_court.py without the flag gives the stored samples of
dev 80 and all 8 Kuwait shots exactly.

**The line-by-line check on the frozen Rotterdam run** (3 ok samples per shot, 137; `recheck_runs.py`): it refuses
3. Shot 34 (f10413) is visibly off at the near-left corner; shots 30 (f8491) and 7 (f1213) look right but their
far service line is 7.6 px off or missing from the line mask (`recheck_rot_*.jpg`). So it is strict at the far
end; in the fallback that means a refusal, never a wrong court. LIMITATIONS.md, 2026-12-07 (session N).

**The fallback's cold fit where the frozen fit works or fails** (no starts, `cold_final_rotterdam_kuwait.jpg`):
on dev 80 (f0, f341) and Kuwait (f103, f679, f1182) it gives the frozen fit's court to within 0.04 px; on the
Rotterdam 540 s cut, where the frozen cold fit settles 23 to 28 px off (f60, f138, f220), it refuses, and on f180,
where the frozen one finds nothing, it finds the right court (0.36 px). Every court it accepted was right by eye.

**The refusal message** keeps its first sentence and says what failed: "I couldn't find a live-play shot from the
broadcast camera in this video." / "I couldn't find a padel court in its live-play shots: no court floor with
lines I could fit." / "I found court lines, but couldn't match them to a padel court closely enough: the match
held on 90% of the frames in G of F live-play shots, and 50% of the shots need it."

**The time box:** "2.10" is refused ("Write the times with a colon, for example 2:10 and 2:40 (minutes:seconds); a
dot is not read as one."), and a part under 6 s is refused (the page's shortest clip).

**Tests** (`tests/test_court_fallback.py`, 10; 4 more in `tests/test_app_rules.py`): a synthetic deep-blue court
(hue 118) the frozen fit refuses and the fallback recovers within 3 px of the true corners; two of three lines on
paint passes the pooled bound but not the line-by-line check; no lines or a grey floor is refused, even from the
true homography; a carried fit that still passes is kept; the fallback never runs when the frozen fit passed 90%
(it would fail the test if called); it is kept only when more samples pass; it is on in run_clip's stages and off
in run_video's, every other stage the same; each refusal message. **The whole suite: 647 pass.**

## Item 4: frame rates, stated before the upload

The refusal stays (23.98, 24, 25 and 50 fps). It is now said before anyone uploads:

- **The upload page** (`upload/index.html`, `upload/home.js`), in local and hosted modes, in the limits line beside
  the length and size: "mp4, mov or mkv; up to 10 minutes. Broadcast footage at 30 or 60 frames per second (29.97
  and 59.94 included). Other frame rates aren't supported yet." (hosted: "up to 60 seconds and 300 MB."). The
  static text before the script runs says the same. Stills: `demo/qa/n/app/home_local.png`,
  `demo/qa/n/app/home_hosted.png`.
- **The YouTube box's note** (local mode) now starts "Write the times as minutes:seconds with a colon, for example
  2:10 to 2:40" and gives the 6 s minimum.
- **README, section 5:** a "Frame rates" line with the reason, an "Other venues" line for the court fallback, and
  the colon and the 6 s minimum under "YouTube links".
- **LIMITATIONS.md, 2026-12-07 (session N):** the frame-rate limit, dated, with the reason (limits counted in frames
  at 29.97 fps, for example two bounces on one side count as a double bounce only within 75 frames, 2.5 s, of each
  other: `DOUBLE_BOUNCE_MAX_FRAMES`; your brief said "of the last hit", the code's rule is between the two bounces),
  nothing measured at other rates, and the fix (count in seconds, measure again on labelled footage at each rate).

## Item 3: Madrid end to end

Both clips uploaded through the app's own home page in local mode on 8010 (headless Chrome, session M's probe with
three moments added: `data/scratch_n/n_browser.py`; runs in `data/scratch_n/app_runs/`), so the app ran them as it
runs any upload: its lossless rewrite, `scripts/run_clip.py` (court fallback on), then `scripts/run_fit.py` in the
background. Stills (video with its overlay, side view, 3D view at 20%, 45% and 70% of the clip):
`demo/qa/n/app/madrid_w070/` and `demo/qa/n/app/w130/` (each with `sheet_3_moments.jpg`); the event rows and the
panel counts in each folder's `run_log.json`. No labels, so no accuracy: what I see.

| | Madrid P1, 1:10-1:40 | 2:10-2:40 (Brussels P2, then WPT) |
| --- | --- | --- |
| Shots | 1 (0-900, live, p 0.997, main camera) | 4: replay 0.6 s, **live 14.4 s (Brussels, not main camera by the pre-label)**, close-up 1.1 s, **live 13.9 s (WPT, main camera)** |
| Court fit (fallback) | **100% of 91 samples, median 0.07 px**; fallback used (frozen: 84% wrong) | Brussels: 0% (refused, grey floor); WPT: **100% of 42, 0.03 px**, fallback used. The run goes on: 1 of 2 live shots (the half rule) |
| Camera | f 6,140 px at (5.35, -47.3, 17.3) m: about 47 m behind the near baseline, 17 m up (a long lens from far back) | WPT: f 3,181 px at (5.03, -17.3, 8.0) m |
| Rotterdam's camera, for comparison | f about 2,730 px, 17.5 m behind, 8.2 m up (Kuwait: 2,776 px, 17.8 m, 8.25 m) | |
| Players | 4 tracks kept, 4 players on 99.9% of frames, 0 slot conflicts | WPT: 4 players on only 43.5% of frames, 58 slot-conflict frames (one far player often missing) |
| Ball (WASB, the track) | detected on 697 of 901 frames (77%), 40 interpolated | WPT: on 363 of 418 frames (87%) |
| Contacts | 65: racket 18, floor 10, glass 3, mesh 2, net 1, other 31; 8 with p >= 0.5 | 52: racket 7, floor 8, glass 10, mesh 1, net 3, other 23; 9 with p >= 0.5 |
| Calls | 15, **all abstained**: 10 in/out (all lean IN, event p 0.15 to 0.61), the serve block's 5; point: no call ("no bounce after the last hit") | 8 in/out, all abstained; point: no call ("nothing logged after the last hit"); no serve found |
| Page | no console error; every panel draws (overlay, side, 3D, 58 event rows, scouting, JSON download) | no console error; every panel draws (28 event rows) |
| Whole-rally fit (run_fit.py, 15 min limit) | stopped at the limit, 3 of 5 chains; the page then draws 10 of its 11 flights, 44% of the rally, and says the fit covers part of it | stopped at the limit, 1 of 2 chains |
| Time on the M4 (app run) | 310 s: players 69 + 98, flights 49, court 37 (the fallback's two passes and recheck), ball 24 | 339 s: players 95 + 97, court 49, ball 31, flights 24 |

**By eye** (the stills):
- **Held:** the court lines on the video lie on the real lines on both courts at all three moments; the 4 Madrid
  players are boxed and labelled in the right slots (team A near, team B far, each on its own side); the ball's
  ring follows the ball where it is tracked; the page works end to end.
- **Broke or is weak:** most contacts are typed "other" with low p; every call abstains, so the page has no in or
  out call to show; the clip starts mid-rally, so the logged "serve" at 8.51 s is a mid-rally hit (the serve block
  itself says "looks like a return, not a serve"); the side view says "ball: not tracked here" at the three moments
  and one inferred arc on Madrid climbs to about 7.5 m with no detections (it is marked "inferred, no
  detections"); on WPT one far player goes unboxed for stretches. Nothing of this was tuned (the brief): these are
  the frozen pipeline's results on a camera twice as far away (Madrid) and a venue it has never seen.

## Item 5: the checks

- **Fingerprint:** 865 files checked, 0 changed or missing, 0 new, at the start and after every item.
- **`scripts/calls_versions.py --check`:** version 1.0 rebuilds results/rallies's 46 logs; version 1.1 rebuilds
  results_v1_1/rallies's 46; every field but the calls equals the frozen log's on all 46.
- **The app's reference run** (dev 80's 22.8 s cut): `scripts/go_live.py http://127.0.0.1:8010 --dry-run` against
  hosted mode on this Mac, as session M did: every check passed (hosted mode, no YouTube box, a 61 s upload refused,
  the home page and two samples with no console error and every panel drawn, the upload run to its results, the
  JSON download), **55 of the reference's 55 log events within 2 frames, the calls the same on 9 of 9**. Stricter
  (`data/scratch_n/compare_logs.py`): the new run's event_log.json, its court samples and the page's events.json
  are **identical to `data/app_test/go_live_reference_run`'s in every field but the meta blocks**; its court file has
  no fallback record (the frozen fit passed, so the fallback never ran). The dry run's report overwrote
  `data/go_live/report_dry_run.md`; session M's copy is `data/scratch_n/report_dry_run_M.md`.
- **The frozen court fit itself:** fit_court.py run from scratch on dev 80's and the Kuwait run's shots gives their
  stored court samples back exactly, without the flag (dev 80: 1 of 1 shot; Kuwait: 8 of 8) and with it (dev 80:
  the fallback never runs; Kuwait: it runs on shots 7 and 21, is not used, all 8 identical).
- **dist/site/:** 37 files, none modified since this session started (newest 07:25, session M).
- **Tests:** the whole suite once at the end: **647 pass** (633 at session M's end; 14 new).
- **Nothing left running:** the apps I started on 8010 (local, hosted, local again), the browser probes (8011, and
  random ports for go_live's), the two whole-rally fits and the hosted run's fit (stopped: nothing needs it) are
  all stopped; 8010 is free. Free space at the end: 17 GiB (19 at the start: the Madrid clips, the test runs).

## Left for me

1. **Redeploy the app** so the hosted version has the fallback, the clearer refusals and the page's new lines:
   `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (the link stays the same).
   Then try the Madrid link again in the local app (`scripts/app.py`, port 8003) **with colons:** the Madrid point is
   about **1:07 to 2:09** of that video (it is a compilation, "The Best POINTS in All of Padel HISTORY"); 2:10 to 2:40
   is Brussels P2 (refused: grey court) and a World Padel Tour rally (found). Typing "1.05" now gets a request for
   a colon instead of a third of a second. Local mode takes up to 10 minutes, so 1:07 to 2:09 (62 s) runs whole;
   the hosted page takes 60 s.
2. **Decide on the line-by-line check for every shot in the app** (LIMITATIONS.md, 2026-12-07, session N): today it
   guards only the shots the frozen fit missed. A Madrid clip where the frozen fit's too-short court passes 90% of
   samples would still be drawn wrong. Applying it to every app shot would refuse those, at the cost of a few
   usable Rotterdam fits (2 of 137 checked); the reference run's samples all pass it (69 of 69), so its results would
   not move.
   I did not do it: you asked for a fallback that runs only where the frozen fit finds no court.
3. **What I saw on Madrid that is not fixed** (nothing tuned, as asked): every call abstains (most contacts "other",
   low p); the clip starts mid-rally, so the "serve" is a mid-rally hit (the serve block says so); one inferred arc
   climbs to about 7.5 m; on the WPT rally one far player goes unboxed for stretches (4 players on 43% of frames).
   The camera is twice as far as Rotterdam's (6,140 px focal length, 47 m back, 17 m up): the pipeline's pixel
   limits were set at Rotterdam's scale.
4. **Session M's list still stands** (the pose weights' licence before deploying, docs/GO_LIVE.md's steps, the
   earlier sessions' items).
5. **Local copies to delete once you are happy** (all gitignored): `data/madrid/` (the clips and test runs, 254 MB),
   `data/scratch_n/` (187 MB: scripts, logs, the app's test runs in `app_runs/` and `app_runs_hosted/`, the frozen
   checks), `data/uploads/cb6a02bb171c6350`, `98411ae05c320816`, `7413b19f7ce5f447` (tonight's three refused runs;
   left as evidence), `demo/qa/n/` (sheets and stills).
