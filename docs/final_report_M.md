# Final report, session M (the AI referee as a web app)

> **A licence question to decide before you deploy.** The pose weights (RTMPose-m body7, OpenMMLab) state no
> licence of their own, and four of their seven training sets have research-only terms (SOURCES.md), so **no
> licence clearly lets a public server use them.** The other four weights files (RF-DETR Small, OpenCLIP, WASB,
> TransNetV2) are Apache-2.0 or MIT and do. Ways to solve it: docs/GO_LIVE.md, at its top.

**In short:** the app is built, tested on this Mac and ready to deploy with one command. Local mode
(`scripts/app.py`, port 8003) and hosted mode run from the same code; a real upload ran through the page to a results
page that draws every panel; hosted mode's limits (60 s, the queue, 3 jobs an hour per address, 2 hours a day, the
24-hour clean-up) were checked through real requests; `deploy/modal_app.py` (L4) imports with the real Modal client
and its job and fit bodies ran on a clip in a folder laid out like the image; `scripts/go_live.py` passed every check
in a dry run against hosted mode on this Mac. Given the demo's own pixels the app reproduces the demo exactly (dev 80:
49 of 49 events at the same frame; eval 20: 59 of 59; the same calls and serve blocks). The demo page is unchanged
(48 stills, 0 differences). Not tested: anything on Modal itself, the Docker image (no Docker here), a CUDA GPU, the
YouTube box's download (the match video is not available in this Mac's country today). Two server bugs were found
and fixed on the way (every stage called git; the weights' download did not make its folder), and one page bug
(hosted mode showed the YouTube box). Your steps: "Left for me" at the end, then docs/GO_LIVE.md.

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
| 1. One clip in, the demo's page out | 06:00 | **done** 06:30, committed cd91193; timings finished 06:39; compared again with the demo's own pixels 06:54 to 07:17 (below) |
| 2. The web app | 06:10 (earlier start), 06:55 | **done** 07:23, committed cfafef4 (tests and stills below) |
| 3. Ready to host | 06:27 (earlier start), 07:00 | **done** 07:54, committed 8e198cb; the real Modal client's checks 08:05, 2f615dc |
| 4. go_live.py | 07:13 | **done** 07:58, committed c56918a |
| 5. README, the demo page and the checks | 07:22 | **done** 08:00, committed 5a77f56 |
| 6. Report and finish | 08:08 | **done** (this report; M.done written after its commit) |

At the end (08:12): fingerprint 865 checked, 0 changed or missing, 0 new; nothing this session started is still running (the background fits its test runs started were stopped); free space 18 GiB (22 at this start: the weights fetched again into data/scratch_m/build_step and the test runs).

Pauses: none. `~/padel-overnight/logs/M.runs.log` shows the earlier start (try 1, 05:56:53 to 06:40:35, exit 0, the plan before your update) and this start (try 1, 06:41:24), which ran without a stop.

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

## Item 3: ready to host

**Licences first** (also at the top of this report and of docs/GO_LIVE.md):

| Weights file (what loads it) | Size | Source | Licence | A public server may use it? |
| --- | ---: | --- | --- | --- |
| RTMPose-m body7 `end2end.onnx` (pose) | 54 MB | download.openmmlab.com | none stated for the weights; MMPose's code Apache-2.0; 4 of 7 training sets research-only | **unclear** |
| RF-DETR Small `rf-detr-small.pth` (players) | 386 MB | repo.roboflow.com | Apache-2.0 | yes |
| OpenCLIP ViT-B/32 LAION-2B (shot types) | 605 MB | Hugging Face, laion | MIT | yes |
| WASB tennis `wasb_tennis_best.pth.tar` (ball) | 6 MB | Google Drive (WASB-SBDT's model zoo) | MIT (the repository's) | yes |
| TransNetV2 (camera cuts) | 31 MB | inside transnetv2-pytorch 1.0.5 (PyPI) | MIT | yes |

`scripts/download.py --app` fetches the first four from their sources into `weights/` and checks each SHA-256
(TransNetV2's comes with its package); `--app --check` passes on this Mac. TrackNetV3's weights are not fetched for
the app (only the ball bake-off used them).

**What was built:**
- `requirements-app.txt`: the 91 packages the app's 25 top-level packages pull in, pinned to the venv's versions
  (transitive ones too), torch 2.14.1 from PyPI (CUDA 13 inside its Linux wheel; Modal's GPU hosts have driver
  610.57, CUDA 13.3), `onnxruntime` (CPU), not onnxruntime-gpu: PyPI's 1.23.2 GPU build is for CUDA 12, beside
  torch's CUDA 13, untestable here; pose stays on the CPU as on the Mac (decisions.md). opencv-python and
  opencv-contrib-python as in the venv (three packages require them; headless would be overruled), so the image
  installs libGL.
- **Device:** `padel.device.accelerator()` (CUDA, else MPS, else the CPU; `PADEL_DEVICE=cpu` forces the CPU), with
  `tests/test_device.py` (item 1's commit); the detectors still check the accelerator against the CPU on 10 frames.
- **One Dockerfile** for every host: python:3.10.19-slim-trixie, ffmpeg and libGL, the pinned packages, the weights
  fetched at build time, the repo less `.dockerignore`'s list, `HF_HUB_OFFLINE=1`, hosted mode on $PORT (7860). No
  EXPOSE, HEALTHCHECK, LABEL, VOLUME or `${VAR:-default}`; no USER (Modal ignores it; a Space's user 1000 gets a
  writable data/). **Docker is not on this Mac (`which docker`: not found), so the image was never built.**
- **`deploy/modal_app.py`**, app `padel-ai-referee`: the image from the Dockerfile (plus one layer with the commit),
  `web` (1 core, 2 GiB, one container, asleep after 5 idle minutes, serves hosted mode with Modal's hooks), `gpu_job`
  (`GPU = "L4"`, 8 cores, 16 GiB, one container, 30 minutes), `cpu_fit` (4 cores, 8 GiB, no GPU), `clean_up`
  (hourly). The web container spawns the GPU call when it accepts an upload and polls the call when a page asks;
  the Volume `padel-ai-referee-runs` holds the runs, committed after every write and reloaded before reads; each
  file has one writer (the call's id in call.json, apart from the job's state.json); videos are streamed from a
  copy on the web container's disk; the 8 samples come from the image's dist/site/. The bodies are plain Python
  in `deploy/modal_jobs.py`. Decisions: docs/decisions.md, session M, item 3.
- **Found and fixed on the way:** every stage's meta block called `git rev-parse HEAD`, and the image has neither
  git nor .git, so the first stage on Modal would have failed; it now takes the commit from `PADEL_CODE_COMMIT`
  where git is missing (set by modal_app.py at deploy), unchanged on the Mac. `.dockerignore`'s `dist/*.html`
  could also drop `dist/site/index.html` under a matcher whose `*` crosses folders (Python's fnmatch does; Docker's
  does not; Modal's is not documented): now `dist/probe*`.

**Checked on this Mac:**
- `tests/test_modal_app.py` (9): modal_app.py imports in a bare Python (`-I -S`, no site-packages) with a stand-in
  `modal` (only stdlib and `modal` at its top level); the app's name, the image from the repo's Dockerfile and
  context, the ignore list, the commit layer, the L4, the 30-minute limit, one GPU container, one web container that
  sleeps, the fit and the page without a GPU, the hourly clean-up, the Volume on every function; every path it uses
  exists; the Dockerfile has none of the instructions Modal refuses; a queued job is spawned with its call kept in
  call.json; a call that ended badly marks its job failed; a cancel stops the call's container; videos are streamed
  from a copy; the commit fallback without git.
- **The job's body as a plain Python function in a folder laid out like the image** (`data/scratch_m/image_like.py`:
  795 files copied by `.dockerignore`'s rules, only the app's weights, no .git, `HF_HUB_OFFLINE=1`,
  `TRANSFORMERS_OFFLINE=1` and an empty Hugging Face cache; `padel` imported from the copy): `modal_jobs.job_body`
  on the 22.8 s cut of dev 80, made queued as the web container makes it: **done in 229 s** (the lossless rewrite,
  all 18 stages, the court found at 0.21 px, one clip), with the commit recorded as "unknown" (no variable set
  there). Then `modal_jobs.fit_body` the same way: run_fit.py stopped at its 15-minute limit with 3 of 4 chains, its block written into the clip's overlay.json (`side_view_v2`), returned after 930 s; then `clean_up_body`: nothing ended 24 hours ago, nothing deleted.
- **The weights fetched fresh from their sources** (`scripts/download.py --app` alone in an empty folder, as the Dockerfile's build step runs it): all four downloaded and their SHA-256 match, in about 6 minutes. **It first failed:** the Google Drive download did not make `weights/wasb/` on a machine without it, so the image's build would have stopped there; fixed (the folder is made first).
- **With the real Modal client** (after the commit, 08:05: modal 1.6.4 installed by pip with `--target` into `data/scratch_m/modal_pkgs/`, not into any venv; `data/scratch_m/real_modal_import.py`): deploy/modal_app.py imports as `modal deploy` would import it, every decorator and argument accepted, the app named padel-ai-referee with its four functions registered; no token used, nothing sent to Modal. In the client's source: `FunctionCall.get(timeout=0)` raises Python's own TimeoutError while a call runs (what `check_call` catches), a call over its time limit raises Modal's FunctionTimeoutError (so the job is marked failed), `cancel(terminate_containers=...)` exists; the client's requirements (click ~8.1, protobuf <8, typing_extensions ~4.6) fit the image's pins. It warns that Python 3.10 is end-of-life for Modal and its 1.7.0 will drop it (docs/GO_LIVE.md, step 1).
- **Modal's own pattern matcher** (from that client) on `.dockerignore`'s list, as modal_app.py passes it: dist/site/, demo/ (less media and QA), src/, scripts/, deploy/, third_party/, configs/ and upload/ go into the build context; data/, weights/, logs/, the old site copies, the probe pages, demo/media, demo/qa, .git and caches stay out (`data/scratch_m/modal_ignore_check.py`: 23 paths, none wrong).
- pip's dry run for Linux x86_64 and Python 3.10, wheels only: all 91 pins resolve (pip evaluates the platform
  markers on the Mac, so torch's Linux-only CUDA packages were not part of it).

**Not tested:** anything on Modal (no account); the Docker image (no Docker here); a CUDA GPU; fetching the weights
on a fresh machine (Google Drive can refuse gdown for a while); which address Modal's proxy passes (go_live.py
checks it live); Modal's error when a Volume reload meets an open file (the app then answers from the view it has).

## Item 4: go_live.py

`scripts/go_live.py <link> [--dry-run]`, run with `~/.venvs/padel-cv/bin/python` after deploying (docs/GO_LIVE.md,
step 3). **Its checks**, in order, the first failure stopping them: the link answers as the app in hosted mode; no
YouTube box (`/api/config`, the route answers 404, and in Chrome the form is not laid out while the hosted line is);
at least two samples; whether the rate limit's address follows a header the client sets (a warning only); a 61 s
upload refused before anything runs; then in headless Chrome through the app's own pages: the home page and two
samples with no console error and every panel drawn (the overlay, the side view, the 3D view, the video's picture,
the event rows, the scouting panel); the 22.8 s cut of dev 80 uploaded through the home page, followed to its
results up to 30 minutes (each stage printed as it goes), every panel drawn; the JSON event log downloads; its log
events against this Mac's run of the same cut (`data/app_test/go_live_reference.json`): at least 90% within 2 frames
(the brief allows small GPU differences), with the calls compared on the matched events. Then each stage's time
beside the Mac's, the job's cost at Modal's prices for what deploy/modal_app.py asks (L4, 8 cores, 16 GiB:
$0.000346 a second), the fit's (4 cores, 8 GiB: at most $0.063 per clip), and a 60 s clip's time and cost (the
Mac's 60 s run over its run of this cut, 2.2 times). **Only if every check passes and it is not a dry run:**
LIVE_APP_URL in demo/app.js and the README's "Live app:" line become the link, dist/site/ is exported again
beside the old one (kept as `dist/site_before_live_<n>`), the new site is checked in Chrome (no console error,
every panel, "Try it on your own clip" links to the app, which answers), swapped in, and demo/app.js and README.md
are committed by path with a plain message. The report goes to docs/go_live_report.md (a dry run's to
data/go_live/report_dry_run.md, gitignored); the last line is "Live: <link>" or "Not live yet: <the check that
failed>", and the exit code is 1 when not live.

**Its dry run against the hosted mode on this Mac** (`data/scratch_m/item4_dry_run.py`, port 8010, 250 s): every
check ran and passed. The address check warned, as it should here, that without a proxy every visitor counts as
one address. The run: 220 s from the upload to its end; 55 of the reference's 55 log events matched within 2 frames
(all 55 in the live run). Two wrong links stopped at once with a plain message: `http://127.0.0.1:8019` ("Not live
yet: the link does not answer as the app (URLError: ... Connection refused)") and `not-a-link` ("... is not a web
link (it should start with https://)"). `git status --porcelain` was the same before and after the three dry runs.
Fixed after it: the calls count (it counted matched events without calls as "the same"), the order of the report's
lines, the exit code. **Run again after the fixes** (07:54, nothing else running, against the quiet reference; `data/scratch_m/item4_dry_run_2.log`): every check passed again; 55 of 55 log events within 2 frames, **the calls the same on 9 of 9** matched events with calls; the stage times 212 s against the reference's 211 s (no stage more than 0.4 s apart); the cost lines as on Modal's prices: this job (214 s) would be $0.074 on the L4 container, a 60 s clip about 9 minutes and $0.18 (the Mac's 60 s run is 2.4 times its run of this cut; on the L4 go_live.py measures it instead); the wrong links exited with code 1. Its git check showed one change, docs/DEPLOY.md, which I edited myself while it ran; the first dry run's showed none.

**The reference** is now that dry run's run (hosted mode, nothing else running: 211 s of stages), copied to
`data/app_test/go_live_reference_run/`; item 2's local-mode run of the same cut had the same 55 events but ran
beside two fits (231 s). 

## Item 5: README, the demo page and the checks

- **README:** "Start here" has a "Live app:" line with the placeholder LIVE_APP_URL (go_live.py fills it); section 5,
  "Try it on your own video", is the app: the command that starts it on a Mac, what it does, its time on the M4,
  its limits, the YouTube box and its rights note, the two modes, and pointers to docs/GO_LIVE.md and
  docs/DEPLOY.md.
- **The demo page:** `const LIVE_APP_URL = "";` in demo/app.js, and an empty hidden line at the top of the intro
  (`<p id="live-app" hidden>` in demo/index.html) that shows "Try it on your own clip", linking to the app, only
  once the constant is set. Also in demo/app.js: a clip without the fit the Flights switch asks for (an upload
  whose whole-rally fit still runs) sets the switch to "checked flights", the flights it draws (every demo clip has
  both fits, so the demo never meets it). The node test of the page runs it both ways (`tests/test_demo_page.py`:
  the line hidden while the link is empty, shown with the link once set).
- **Re-exported and checked:** `scripts/export_site.py --out dist/site_m` (37 files, 92.0 MB); **the regression
  check: 48 stills of the 8 clips (the video with its overlay, the side view, the 3D view, the texts), every switch at
  today's value, against `demo/qa/m/baseline/` (taken before item 1): 0 differences, no console error**
  (`demo/qa/m/after_m/`); in Chrome: no console error, every panel draws, no "Try it on your own clip" line. Then
  swapped in: dist/site/ is the new export, the previous one `dist/site_before_m`. **Nothing visible changed on
  the demo page.**
- **The whole test suite: 633 pass** (569 at session L's end; 64 new: the app, its rules, Modal's file with a
  stand-in, go_live.py's pure parts, the demo page with the link set). **The fingerprint: 865 files checked, 0
  changed or missing, 0 new** (after every item).

## Left for me, in order

1. **Decide the pose weights' licence question** (top of this report and of docs/GO_LIVE.md). You said you won't
   deploy until it's solved.
2. **docs/GO_LIVE.md's steps,** one command at a time: (1) a Modal account and `modal setup` in ~/.venvs/modal;
   (2) `cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy deploy/modal_app.py` (the first build takes
   10 to 20 minutes; the link is printed beside `web`); (3) `~/.venvs/padel-cv/bin/python scripts/go_live.py
   <link>` (it checks the live app for up to 30 minutes, then puts the link on the demo page and commits);
   (4) upload dist/site/ to Cloudflare Pages again; (5) after a change, deploy again; (6) when the review is over,
   `~/.venvs/modal/bin/modal app stop padel-ai-referee`.
3. **Read go_live.py's warnings,** in docs/go_live_report.md: above all the address check (Modal's documentation
   does not say which header carries a visitor's address; if go_live.py warns, the 3-jobs-an-hour limit is either
   shared by everyone or can be dodged; the daily cap still holds the bill). And its stage times beside the Mac's.
4. **Keep what go_live.py needs** (all gitignored): `data/app_test/dev80_src24402.mp4` (the 22.8 s cut it uploads),
   `data/app_test/go_live_reference.json` and `data/app_test/go_live_reference_run/` (this Mac's run it compares
   with), and dist/site/ (the samples go into the image from it).
5. **Know before sharing the link:** on a short clip the court fit often finds no court even from the broadcast
   camera (LIMITATIONS.md, 2026-12-07; a later version could try more frames per shot); on Modal a web request times
   out at 150 s, so a large upload on a slow connection can fail (about 16 Mbit/s up for 300 MB, 1 to 8 Mbit/s for
   a typical 60 s clip); the YouTube box works only from a country where the video is allowed (both match videos
   were refused here today).
6. **Python 3.10 is ageing:** Modal warns it will drop it in its client 1.7.0 and yt-dlp warns the same; both still
   work. Pose could run on the L4 once an onnxruntime-gpu built for CUDA 13 is the venv's version (decisions.md).
7. **Everything from sessions J, K3 and L's lists still stands** (make the repository public and push `main`,
   never `backup-before-rewrite`; fill LIVE_PAGE_URL and DECK_URL; upload dist/site/; the deck; L's item 1a
   questions on the serve).
8. **Local copies to delete once you are happy:** `dist/site_before_m` (the site before item 5), `data/scratch_m/`
   (scripts, logs, the lossless test cuts, `image_app/` (hard links to the weights, so little real space),
   `modal_pkgs/` and `modal_venv/`, `build_step/` with a second copy of the weights, 1.1 GB), `data/app_test/`
   except item 4's three, `demo/qa/m/` (stills; `baseline/` and `after_m/` are the regression check's). The
   earlier lists (L's, K3's) still stand.
