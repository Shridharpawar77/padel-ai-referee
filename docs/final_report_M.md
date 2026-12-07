# Final report, session M (the AI referee as a web app)

**This start (the updated plan): 06:41:27 (+04), Mon 7 Dec 2026** (the runner's try 1 of this plan: 06:41:24). The
time rules count from it: item 3 starts by 11:41 at the latest; nothing new but item 6 and the report after 16:41;
everything stopped at 18:11; M.done by 18:41. An earlier start ran the plan before you updated it, 05:56:57 to
06:40:35 (exit 0): it finished item 1 (commit cd91193) and left items 2 and 3 started but uncommitted; this start
builds on that work (below). Free space: 14 GiB at the earlier start, 22 GiB at this one. Fingerprint at this start:
865 files checked, 0 changed or missing, 0 new. No other overnight session was running (two VS Code Claude sessions
from Wednesday are interactive IDE sessions: left alone; a `python -m http.server 8030` is yours: left alone). The
earlier start's test app on port 8010 (its own, pid 66719 and its supervisor) was still running: stopped.

**Uncommitted at this start, all the earlier start's** (no report line explained them, but each is the start of an
item and its decisions.md lines say what it does): scripts/app.py, upload/ (index.html, home.js, run.html, run.js,
run_view.js, style.css; upload.js removed), src/padel/app_rules.py, tests/test_app.py, tests/test_app_rules.py
(item 2: 43 tests pass); scripts/download.py (`--app`), Dockerfile, .dockerignore, requirements-app*.txt,
deploy/modal_app.py, deploy/modal_jobs.py, docs/DEPLOY.md (item 3, to the old plan); docs/decisions.md (session M's
item 2 lines). Built on, not discarded.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 05:57, again 06:41 | done |
| Baseline stills | 05:59 | done: `demo/qa/m/baseline/` (48 stills, no console error) |
| 1. One clip in, the demo's page out | 06:00 | **done** 06:30, committed cd91193; timings finished 06:39 (below) |
| 2. The web app | 06:10 (earlier start), 06:55 | **done** 07:23, committed (tests and stills below) |
| 3. Ready to host | 06:27 (earlier start) | started by the earlier start, to the old plan |
| 4. go_live.py | | |
| 5. README, the demo page and the checks | | |
| 6. Report and finish | | |

## Item 1: one clip in, the demo's page out

**The entry point** is `scripts/run_clip.py`, a thin wrapper around `scripts/run_video.py` (why: decisions.md, session
M). It runs run_video.py's stages unchanged (the frozen pipeline, then build_demo.py's clip files with the 720p clip
encoded for the web, index at the front), stops right after the court fit when the court is not found ("This app
needs the broadcast camera behind one end of the court. I couldn't find the court lines in this video."), then
`page_data`: each clip's display data made by the demo's own steps (`refresh_display.refresh_clip`: version 1.1's
calls, the clean ball, the side view's checked flights, the 3D view, the serve block with session L's own-bounce
line, the events from frame 1) and `event_log.json` (every rally log as the pipeline wrote it); then
`overlay_video` (the overlay burned in, for the download). `scripts/run_fit.py` runs the whole-rally fit afterwards
in the background: 15 minutes per clip, 4 chains at once; when it ends, the serve check runs again with it and
K3's `side_view_v2` block goes into overlay.json, so the side view and the 3D view offer it under "Flights" with
K3's caption ("The fit covers part of this rally." when it stopped early). No rebuilt view for uploads.

**The demo is unchanged:** the steps now take their folders as parameters (defaults: the demo's); run on a copy of
demo/data with the demo's folders they give all 25 page data files back byte for byte. The fit now leaves out
session L's before-log rows: on all 8 clips (10 fit files) that gives exactly the rows K's fits were made from.
dist/site/ needed no change and was left alone.

**A bug found and fixed:** build_demo.py's cut check refused a clip that starts at the video's first frame (every
upload's does): fixed in `padel.viz.media.check_first_frame`, with a test.

### Same results as the demo? (dev 80 and eval 20, cut from the source video)

The source frames of each demo clip (dev 80: 24402 + 683 frames; eval 20: 5677 + 1118) cut with ffmpeg as the app's
rewrite makes an upload (29.97 fps, 1080p, CRF 14; first frame checked against the source: offset 0, frame counts
exact), then `run_clip.py` and `run_fit.py`. Compared with the demo's page data (`data/scratch_m/compare_demo.py`;
JSON in `data/scratch_m/compare_*_fit.json`). Events: the rally log's rows (contacts, serve, rally start and end,
point), matched one to one by type within 2 frames.

| | dev 80 | eval 20 |
| --- | --- | --- |
| The run's clips | 1 (the whole cut, 683 frames) | 1 (1,118 frames) |
| Log events matched within 2 frames | **33 of the demo's 49 (67%)**, 25 at the same frame; 33 of the app's 55 | **45 of 59 (76%)**, 42 at the same frame; 45 of the app's 56 |
| By type (demo / app / matched) | racket 9/11/6, floor 7/7/5, glass 5/7/3, other 20/22/14, net 2/2/2, mesh 2/1/1 | racket 8/8/6, floor 13/11/9, glass 3/4/2, other 28/26/21, net 1/1/1, mesh 2/2/2 |
| Tags shown on the page | 19 of 28 matched (17 same text) | 31 of 41 matched (27 same text) |
| Point call | **the same**: abstained 0.13, leans near wins (hitter's own side or two hits, far side) | **differs**: demo abstained 0.17, leans far wins (double bounce, near side); app no call (no two bounces in a row after the last hit) |
| Serve block | same server, same own-bounce line (seen, 1.3 m, 5 cm); probabilities differ (behind the line p 0.05 against 0.13); verdict differs: demo no call (lands in box not seen), app abstained 0.48 leaning fault | **same lines** but one probability (below the waist p 0.38 against 0.37); own-bounce line "came over the net" as the demo's once the fit is in (without it: "arrived beside the server") |
| Events from frame 1 | none on either (as the demo) | **the same header** ("Start of this point, before the log picks it up at 14.41 s: serve at 0.00 s"); 17 rows before the log against 18 |
| Line before the first tag (K2) | not on uploads | not on uploads |
| Whole-rally fit (4 chains at once, 15 min) | stopped at the limit: 3 of 4 chains; 9 of 20 flights drawn, 25% of the rally (demo 29 of 54, 49%) | finished, 11 of 11 chains in 592 s; 38 of 75 flights drawn, 33% of the rally (demo 45 of 78, 36%); 0 jumps on both |

**Why they differ** (no setting differs: the same code and configs, calls version 1.1 applied the demo's way, which
is idempotent on all 48 logs checked; the court fits agree to 0.38 against 0.40 px line error, the cameras to 4 px of
focal length and 6 cm of position):
- **The pixels.** The cut is an x264 re-encode of the broadcast's own H.264, so a few grey levels move. The ball
  detector agrees to a median 0.1 px on frames both runs detect (p90 0.5 px on dev 80, 2 px on eval 20), but 24
  (dev 80) and 41 (eval 20) frames have a detection in one run only, and 10 and 13 pick another candidate. The
  contact model's frames and types follow the track, so some contacts move by a frame or more or change type, and
  the checked flights change with them (eval 20's checked flights cover 29% of the rally against 6%).
- **Calls that sit near a line flip.** Eval 20's point call is a double bounce on the near side made of two floor
  contacts at the clip's end; the app's run has one fewer floor contact there, so version 1.1 finds no two bounces
  in a row. Dev 80's serve: the server-behind-the-line check came out p 0.05 against 0.13 (the server's foot point
  moved a few pixels), which makes it a "no", and the serve verdict rule turns one failed check into a fault at
  that check's confidence (0.48, so abstained, leaning fault).
- **What only the demo has:** K2's line before the first tag is read by eye from each demo clip's sheets (keyed by
  clip id), so an upload has none.
- Nothing in the entry point used other settings than the demo did, so nothing was changed for these differences.

### Again with the demo's own pixels (this start)

The earlier start cut the two clips with a lossy encode (CRF 14), as the app's rewrite then made every upload. This
start made the app's rewrite lossless (item 2: a lossy rewrite tipped a 20 s clip's court fit into "no court"), so
the fair test is a lossless cut of the source frames (x264 -qp 0: the source decoder's own pixels, first frame
identical to the source's, difference 0.0; `data/scratch_m/lossless_compare.py`, JSON in
`data/scratch_m/compare_*_qp0_*.json`):

| | dev 80 | eval 20 |
| --- | --- | --- |
| Log events matched within 2 frames | **49 of 49, all at the same frame** (49 in the app's run) | **59 of 59, all at the same frame** (59) |
| Tags shown on the page | 28 of 28, same text | 41 of 41, 40 with the same text |
| Calls on matched events | 9 of 9 the same | 15 of 15 the same |
| Point call | the same | the same (abstained 0.17, leans far wins, double bounce near side) |
| Ball detections | 436 frames, the same frames | 645, the same |
| Events from frame 1 | none on either | 18 rows on both |
| Serve block, before the fit | the same | differs (it reads the fit: below) |

**So the app reproduces the demo exactly when it gets the same pixels**; item 1's differences above were the
re-encode's. With the whole-rally fit in (scripts/run_fit.py, 4 chains at once, 15 minutes per clip; dev 80
finished 5 of 5 chains in 698 s, eval 20 stopped at the limit with 11 of 12 chains), **both serve blocks are the
demo's, line for line, and all 41 of eval 20's tags read the same**; the side view's checked flights are the same
on both (dev 80: 4 of 6 drawn, eval 20: 4 of 8, hidden for the same reasons).

### Timing on this Mac (the earlier start, 06:24 to 06:39, nothing else heavy running)

Session G's Rotterdam dev cuts at 540 to 560 s and 540 to 600 s, rewritten as the app then did, through
`scripts/run_clip.py` (seconds per stage; `data/scratch_m/timing.log`):

| Stage | 20 s, MPS | 60 s, MPS | 20 s, CPU only (`PADEL_DEVICE=cpu`) |
| --- | ---: | ---: | ---: |
| detect_shots | 7.6 | 19.2 | 7.7 |
| shot_features | 6.9 | 6.4 | 6.8 |
| prelabel_shots | 3.8 | 3.8 | 3.9 |
| fit_court | 7.8 | 16.3 | 6.7 |
| check_court_jumps | 3.7 | 2.5 | 3.5 |
| players_detect (RF-DETR) | 50.2 | 139.8 | 53.3 |
| ball_wasb | 16.4 | 56.7 | 70.2 |
| players_assign (tracking and pose, CPU) | 40.2 | 204.0 | 47.4 |
| ball_tracks, cameras | 0.9 | 1.5 | 1.0 |
| flights | 3.2 | 30.5 | 4.0 |
| contacts, rallies, identities, scouting | 3.1 | 4.4 | 3.3 |
| demo (the page's clips) | 3.9 | 10.8 | 4.8 |
| page_data | 0.7 | 1.1 | 0.7 |
| overlay_video (the burned-in download) | 2.9 | 8.3 | 3.6 |
| **total** | **151.6** | **505.4** | **216.9** |

On the CPU alone the 20 s run is 1.4 times slower: the ball detector 4.3 times, the player detector hardly at all
(RF-DETR gains little from MPS on this Mac). The overlay video takes 8.3 s for 60 s, so the download is offered.
The 20 s cut kept for item 4 is dev 80's (22.8 s: `data/app_test/dev80_src24402.mp4`); its run through the app in
local mode is go_live.py's reference (item 2).

## Item 2: the web app

**What it does** (`scripts/app.py`, the rules in `src/padel/app_rules.py`, the pages in `upload/`): the home page
with the plan's two lines, "Try a sample" (the 8 demo clips, each opening at once in the demo's viewer from the
exported site's precomputed data, `/samples/<clip>/`), "Your own clip" (an upload box: mp4, mov or mkv; hosted mode
60 s and 300 MB, local mode 10 minutes), the YouTube box with a start and an end in local mode (yt-dlp's download
sections, at most 10 minutes, with the rights note), and in hosted mode the plan's two lines instead. Each run has
its own page, `/run/<id>/`: the stage list, the time left (session H's estimate), the place in the queue, "Cancel
this run"; then the demo's viewer on the run's clips, with a banner: whose clip (escaped), the JSON event log
download, the video with the overlay burned in (per rally; 8.3 s for a 60 s clip on this Mac, so offered), and a
line on the whole-rally fit, which runs in the background and appears under "Flights" on a reload. Errors in plain
words: not a video, too long, too big, not mp4/mov/mkv, no court found, the run failed (with its stage), cancelled,
the queue full, too many runs this hour, the day's limit, the upload cut off, the app stopped during a run.

**Changed this start** (decisions.md, session M, item 2, this start): the queue, the rate limit and the new daily cap
read from the run folders (nothing in the server's memory, so Modal's web container can sleep); the rate limit keeps
a salted hash of the address; `GET /api/address` for go_live.py's check of the proxy's address; uploads checked in
a temporary folder (nothing kept from a refusal); **the rewrite made lossless** (the lossy one cost a 20 s clip its
court: LIMITATIONS.md, 2026-12-07); the rewrite deleted when its job ends; a CSS bug found by a still and fixed:
the YouTube form's `display: flex` beat its `hidden` attribute, so **hosted mode showed the YouTube box** (the
earlier start's check read the attribute, not the page; the browser check now asks whether the box is laid out).

**Tests:**
- Unit tests: `tests/test_app_rules.py` (the upload checks, the YouTube arguments and time range, the queue's order
  and its 5 places, the rate limit, the address key, the daily cap per UTC day, the clean-up) and `tests/test_app.py`
  (the routes through real requests: hosted mode's missing YouTube route, a 61 s upload refused with nothing kept,
  the queue's places, a fourth job refused, the daily cap refusing while the samples open, the address key never
  shown, the run page in each state, no path tricks, the failed stage, the time left, cancel stopping a parent and
  its child, the clean-up): 47 pass.
- **Local mode, a real run through the page in headless Chrome** (`data/scratch_m/item2_local.py`, app on 8010):
  the 22.8 s cut of dev 80 dropped on the home page, followed on its run page (court found; 18 stages; 230 s while
  two whole-rally fits ran beside it), then the results page: **no console error, every panel drew** (overlay
  130,556 px, side view 278,880, 3D view 387,610, 32 event rows, scouting 3,909 characters, the video playing and
  seeking to 40%), and the JSON event log downloads (26 kB, 1 rally log). This run is go_live.py's reference
  (`data/app_test/go_live_reference.json`).
- **Local mode, a cancel:** a second upload cancelled with the button 30 s in: "Cancelled." at 33 s, and `ps` shows
  nothing with the run's folder in its command line.
- **Hosted mode on this Mac** (`data/scratch_m/item2_hosted.py`, 8010): no YouTube box (laid out: none, after the
  fix) and its route 404; a 61 s upload refused in 0.1 s with no run folder and no process; three 3 s uploads from
  one address: running, waiting 1st, waiting 2nd; a fourth refused (429, "You have started 3 runs in the last
  hour"); the first ended with the no-court message (grey frames); with the cap at 0.01 minutes the home page says
  "The app has done its share of work for today. Please come back tomorrow, or open a sample.", an upload is
  refused with it (503), and sample shot 020 still opens with every panel drawn and no console error.
- **The YouTube box, once:** 1:00 to 1:20 of the match's video, through the box in local mode: refused in 3 s with
  "yt-dlp could not fetch the link: The uploader has not made this video available in your country". yt-dlp reached
  YouTube and read the video's details; the uploader allows it only in a list of countries (the United Arab
  Emirates and the United States among them), and this Mac's network is not in one today. **Nothing is missing on
  the Mac;** it works from a country on the list. Not worked around. The Kuwait video (already in SOURCES.md),
  tried once the same way, has the same country list. The arguments are unit-tested. yt-dlp also warns that it
  will drop Python 3.10 in a later version.

**Stills** (`demo/qa/m/`): `home_local.png`, `run_in_progress_local.png`, `results_local.png` (Chrome's screenshot
mode leaves the video black; `local_run/results.jpg` is the same page's video frame with its overlay, taken by the
page check), `home_hosted.png`, `run_waiting_hosted.png`, `home_hosted_closed.png`.

**Left as it is:** before the fit is ready, the side view's "Flights" switch shows its default "whole-rally fit"
(disabled) while the checked flights are drawn; the caption says which are drawn. Fixed in item 5 with the demo's
other change (it touches demo/app.js, so the regression check covers it).
