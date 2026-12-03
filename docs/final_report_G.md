# Final report, session G (Thursday 3 Dec 2026, night: one clean ball, a side view that obeys physics, a local app)

Brief: `~/padel-overnight/overnight-G.md`. Decisions with reasons:
`docs/decisions.md`, section "2026-12-04, session G". New failures:
`LIMITATIONS.md`, entries dated "2026-12-04 (session G)".

**Display only. Frozen pipeline: commit `e89f7c5`** (unchanged). Started
22:53 (UTC+4); F.done was there, the tree was clean.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Start checks, fingerprint | done: main, right folder; F.done present; tree clean; 865 scored files fingerprinted | `~/padel-overnight/logs/G.scored.sha256` |
| 1 | One clean ball | done (`77b8715`, `7938739`): gates as given; ring under 40% of frames on 7 of 8 clips (reported, not loosened); a ring bug found in QA and fixed; videos at native 1080p, reel in 3 files | `src/padel/viz/ball_pieces.py`, `src/padel/viz/render.py`, `scripts/qa_clean_ball.py` |
| 2 | Side view that obeys physics | done (`be39b2d`): 17 of 54 flights drawn, 37 hidden by check, 10 inferred arcs | `src/padel/viz/side_view.py`, `src/padel/viz/side_figure.py` |
| 3 | Local app | done (`2ca14b2`, `0baa38d`, `772ccc5`): drop a file or a link, progress by stage, the run's referee page; 60 s Rotterdam clip 10.2 min, Kuwait window 20.0 min; two short-video crashes fixed with proof that Rotterdam is unchanged | `scripts/app.py`, `upload/`, README section 5 |
| 4 | Figures, site, words | done (`5d060e8`, `39a6a17`): two figures redrawn; site 36 files, 90.4 MB, each fetched once; the page loads in headless Chrome; README and LIMITATIONS say what is hidden and that the scores are unchanged; Version 2 | `docs/figures/`, `dist/site/` |
| 5 | Report and finish | done: fingerprint unchanged (865 of 865) | this file |
| 6 | Camera check (optional) | done (`7660a32`): tape within 1.5 px on all 6 stills, under the 3 px limit | `scripts/camera_check.py`, `demo/qa/g/camera/` |

Finished at 00:32 (UTC+4), about 1 hour 40 minutes after the start. Tests: 482
pass (`~/.venvs/padel-cv/bin/python -m pytest -q`). `demo/qa/` is gitignored
(as E's and F's stills were), so every still named below is on this Mac
only.

## Read this first

1. **The clean ball is sparse.** The ring is on screen for 14 to 43% of
   each clip's frames (7 of 8 clips under the 40% you asked me to flag). I
   kept your gates as given. The "raw detections" switch shows everything,
   and the still `demo/qa/g/shot_067_before_after_0285.jpg` shows the cost:
   a real ball hidden because the log missed a contact.
2. **The side view now hides 37 of 54 fitted flights.** That's the honest
   reading of the one-camera fits, not a bug in the checks; but 12 of them
   fail only "starts away from a contact" (C3's own cuts that the rally log
   dropped). If you'd rather show those, it's one line in
   `padel.viz.side_view.failed_checks`.
3. **Two front-stage pipeline files changed** (`scripts/shot_features.py`
   with `padel.shots.prelabel`, and `scripts/fit_court.py`) so a 60 s clip
   runs. Neither can change a Rotterdam output: the first was re-run on the
   whole video and matches exactly, and the second only skips an empty list.
   The scored fingerprint is unchanged.

## 1. One clean ball

**What changed on the page and the videos.** The ball track of each clip is
cut into pieces (at gaps over 6 frames, at the clip's ends, at every logged
contact; two pieces that one quadratic fits within 5 px are joined again).
A piece is drawn only if it passes the brief's gates, unchanged: 8 detected
frames, 60% detected, its fitted curve within 5 px RMS, more than 12 px of
movement, no start on a player's head or feet unless it carries on a drawn
piece. The page draws one fading trail along the fitted curve (0.35 s, 6 to
1 px), one ring where a detection is within 8 px of the curve (dimmed through
up to 3 missing frames, then faded, never past the curve), and a floor ellipse
at each floor bounce for 1 s. A **"raw detections"** switch brings back the
old overlay. The videos are drawn on the source's 1080p frames, anti-aliased,
at the lowest CRF that fits 25 MB: CRF 23 (shots 20, 18), 19 (67), 18 to 20
(dev clips); the Kuwait clips do not fit at 23 and use 23 and 25 (marked in
`data/demo_rendered/encoding.json`). The reel is one file per eval clip,
`demo/media/demo_reel_{1,2,3}.mp4` (one 1080p reel would be about 60 MB).

**Before against after** (each clip is one live-play shot, so "live frames" =
the clip's frames; a ring "appearance" is a run of frames with a ring inside
the rally; hits are the rally log's racket hits, a rough count of flights):

| Clip | Hits in the rally | Ring appearances, before / after | Frames with a ring, before / after (full strength) | Pieces drawn |
| --- | --- | --- | --- | --- |
| eval 20 | 8 | 20 / 10 | 67% / **14%** (11%) | 11 of 66 |
| eval 18 | 17 | 18 / 14 | 70% / **37%** (33%) | 22 of 64 |
| eval 67 | 6 | 19 / 11 | 69% / **28%** (24%) | 13 of 48 |
| Kuwait 3 | 19 | 13 / 11 | 79% / **32%** (28%) | 19 of 83 |
| Kuwait 15 | 21 | 9 / 12 | 88% / 43% (38%) | 20 of 73 |
| dev 32 | 11 | 15 / 7 | 58% / **21%** (19%) | 9 of 43 |
| dev 80 | 9 | 16 / 12 | 68% / **36%** (32%) | 13 of 48 |
| dev 30 | 4 | 11 / 7 | 43% / **16%** (14%) | 7 of 29 |

**What hiding costs, in one still** (`demo/qa/g/shot_067_before_after_0285.jpg`,
before on top): at eval shot 67, frame 285, the old overlay has the real
ball just past the net; the clean view shows only the bounce's floor
ellipse. Its piece (frames 285 to 332, 42 detected) fails "off its fitted
curve" at 74 px RMS, because the rally log has no contact inside it, so one
quadratic has to span a turn. A missed contact therefore hides a whole
stretch of real ball; version 2 should split pieces where the path bends,
not only at logged contacts.

**Under 40% (bold): 7 of the 8 clips.** As the brief asked, I did not loosen
the gates to raise it. The ring now comes up about once per hit or fewer
(before, one to two and a half times per hit, because the old ring flickered
off and on at every gap). The pieces it loses are mostly short (the rally
log's contact candidates cut the track every 15 frames or so) or 5 to 10 px
off their curve (fast balls, where WASB's point leads the ball). Look at
eval shot 20 (`demo/qa/g/shot_020_before_after_*.jpg`): the clean view is
empty for long stretches of a rally where the raw view had a ring.

**How often the ring sits on something that is not the ball** (my eye on
crops around the ring at every k-th ring frame, eval clips only, after the
gates were fixed; on / off / unclear):

| Clip | Before | After | Seconds per minute off the ball, before / after |
| --- | --- | --- | --- |
| eval 20 | 32 / 6 / 2 of 40 | 32 / 3 / 4 of 39 | 6.1 (8.1) / 0.6 (1.5) |
| eval 18 | 31 / 5 / 4 of 40 | 31 / 3 / 6 of 40 | 5.2 (9.4) / 1.7 (5.0) |
| eval 67 | 30 / 3 / 5 of 38 | 29 / 2 / 5 of 36 | 3.3 (8.7) / 0.9 (3.2) |

In brackets: counting every unclear crop as off. Every "off" after the
change is a dimmed frame (no detection on the curve). The unclear ones are
mostly a lob high in front of the crowd, where a yellow streak may well be
the ball. Crop sheets: `demo/qa/g/shot_0{20,18,67}_ring_{before,after}.jpg`
(a "dim" tag marks a dimmed ring); stills of the rendered frames, before on
top and after below: `demo/qa/g/shot_0{20,18,67}_before_after_*.jpg`.

**A bug found while measuring (item 1):** the first version held the fading ring
still at a piece's end while the ball flew on (and once past the clip's
last frame). Seen on the eval crop sheet, confirmed on dev clip 80, fixed
(the ring now lives only on the curve's frames); every number above is
after the fix.

## 2. A side view that obeys physics

Still two-dimensional (court length across, height up), now with the net
(0.92 m post, 0.88 m tape), the service lines at 3.05 and 16.95 m, and both
back walls (glass to 3 m, mesh to 4 m). Every flight E's view drew is checked
as fitted (nothing refitted): it clears the tape plus the ball's radius
unless the next contact is the net; it stays inside the walls, above the
floor (5 cm slack) and under the wall tops, unless a player is outside the
court; it starts within 2 frames of a logged contact or the clip's start;
at most 45 m/s; under the fit's own 12 m ceiling. Passing flights are a
crisp 2 px line with F's speed and height labels; "show uncertainty" adds a
dashed outline 0.4 m each way along the camera's line of sight; "show
rejected flights (n)" shows the others in grey with the check they failed.
Dashed arcs labelled "inferred, no detections" join two consecutive
asserted contacts (P(real) >= 0.5) where no flight was drawn, under gravity
and drag, and are drawn only if they pass the same checks. The caption says
all of this and gives the clip's counts.

| Clip | Fitted flights | Drawn | Hidden (by check; a flight can fail two) | Inferred drawn / rejected |
| --- | --- | --- | --- | --- |
| eval 20 | 8 | 2 | 6: starts away from a contact 5, under the net 2, behind the near wall 2, outside a side wall 1 | 0 / 0 |
| eval 18 | 8 | 3 | 5: away from a contact 3, behind the near wall 4 | 1 / 1 (higher than 12 m) |
| eval 67 | 6 | 1 | 5: away from a contact 4, behind the far wall 1, behind the near wall 1 | 2 / 0 |
| Kuwait 3 | 6 | 2 | 4: away from a contact 2, behind the near wall 2, behind the far wall 1 | 3 / 0 |
| Kuwait 15 | 6 | 2 | 4: behind the far wall 2, under the net 1, away from a contact 1, behind the near wall 1 | 0 / 0 |
| dev 32 | 11 | 5 | 6: away from a contact 3, behind the near wall 2, behind the far wall 1, over the wall top 1 | 1 / 0 |
| dev 80 | 6 | 1 | 5: away from a contact 3, behind the far wall 2 | 2 / 0 |
| dev 30 | 3 | 1 | 2: away from a contact 2, under the net 1, outside a side wall 1 | 1 / 0 |
| **All** | **54** | **17** | **37** (12 only for starting away from a contact) | **10 / 1** |

Stills, whole clip, before (E's band, every flight) and after:
`demo/qa/g/side_shot_0{20,18,67}_{before,after}.png`. The before stills
show what the brief described: flights starting behind the near glass at 2
to 4 m, and arcs that cross the net plane below the tape.

**Two choices worth a look:** inferred arcs join only asserted contacts
(with every logged candidate, shot 18 had 14 dashed arcs, some looping 6 m
high between far-half candidates a few cm apart); and "starts away from a
contact" hides 12 flights that pass every other check: C3 cut its segments
at its own candidates, which the rally log later dropped. Both are in
decisions.md; the second is the brief's check as written.

## 3. A local app: drop a video in, get the referee's page

`~/.venvs/padel-cv/bin/python scripts/app.py`, then http://localhost:8003.
Drop a file (or pick one) or paste a link; the page shows each stage with
the time so far and an estimate of the time left, then opens the referee
page for that video's clips (`/runs/<name>/`: the demo page as it is, with
a banner saying whose video it is and that nothing is scored). Every run
goes to `data/uploads/<name>/` (gitignored with the rest of `data/`).

**Checked before anything runs (ffprobe):** at most 10 minutes; 29.97, 30,
59.94 or 60 fps (the pipeline counts in frames at 29.97 fps); 16:9. The
video is rewritten at a constant 29.97 fps, 1080p, so its frame count is
what it decodes. A link's length is read from yt-dlp's metadata before it
downloads. **When the court fit passes its own check on fewer than half the
live shots, the page says it cannot calibrate this camera view** and opens
nothing.

**What it took to make a 60 s clip run** (both fixes change nothing on
Rotterdam; decisions.md has the proof): the shot features needed at least 8
shots to cluster (E1's known failure; a 60 s clip has 5), so a short video
now takes the shot most like the wide-view prompt as the main camera; and
the court fit crashed saving labelling frames for an eval block the clip
never reaches.

**The two tests, through the app's own upload route, nothing else running:**

| Video | Length | Upload to page | Per minute of video | Calibrated | Clips on its page |
| --- | --- | --- | --- | --- | --- |
| Rotterdam dev clip, 540 to 600 s (cut with ffmpeg; the dev window with the most pre-labelled live play) | 60 s | **614 s (10.2 min)** | 10.2 min | 4 of 4 live shots | 3 |
| Kuwait window, the raw yt-dlp section download (the file whose edit list hid 69 frames) | 180 s | **1,198 s (20.0 min)** | 6.7 min | 6 of 8 live shots | 3 |

- The rewrite gave the Kuwait window exactly 5,395 frames, the frame-clean
  count E1 had to make by hand, and the app's run chose the same three
  clips at the same frames as E's run (3, 15, 9). E's run took 1,513 s
  while other work shared the Mac; this one had it to itself.
- Pose and player detection are two thirds of the time on both. A short
  clip pays each stage's model loading, hence 10 minutes per minute.
- The time-left estimate (Kuwait's per-stage pace, rescaled as stages
  finish) ran out early on the 60 s clip: it read 0 s left for the last
  minute of pose.
- **The link route** was tried once with the full Kuwait highlights (9.97
  minutes, so accepted): yt-dlp fetched 227 MB in about a minute and the
  rewrite began; I stopped the app there to keep the Mac free for the timed
  runs (that run shows as "interrupted"). There is no cancel button. A
  link's length is now read before downloading.
- **Not tried:** a camera view the court fit cannot calibrate (no such
  footage here); the message is tested on a synthetic court summary.
- Stills: `demo/qa/g/app_drop_page.png` (the drop page with the runs
  listed), `demo/qa/g/app_page_rotterdam_dev_60s.png` and
  `demo/qa/g/app_page_kuwait_window.png` (the finished pages, from headless
  Chrome: the page, its data and every canvas draw; the video box stays
  empty in headless Chrome).

## 4. Figures, the site and the words

- **Figures** (`docs/figures/`, README updated): `demo_still_eval_shot_018.jpg`
  is now a 1080p frame with the clean ball (one ring on the ball at the net,
  a short trail, no dots); `side_view_eval_shot_018.png` draws only the 3 of 8
  flights that pass the checks, numbered with their speed and height, and
  the one inferred arc. No other figure changed.
- **Site** (`dist/site/`, `scripts/export_site.py --serve-check`): 36 files,
  90.4 MB, largest 13.2 MB; served with `http.server` and every file fetched
  once. The overlay files grew by 0.4 MB in all (the clean-ball and
  side-view blocks); nothing new is fetched.
- **The page in a real browser, for the first time:** headless Chrome loads
  the exported site and the app's run page with no error; the overlay
  canvas, the side view with its switches and caption, the legend and the
  event table all draw (`demo/qa/g/site_page_chrome.png`,
  `demo/qa/g/app_page_rotterdam_dev_60s.png`). Headless Chrome did not load
  the video itself (the box stays empty), so **watching a clip still needs one
  look in a normal Chrome window**.
- **Words:** README (the app's section; what the page and videos draw and
  that the scores are unchanged; the side view's hidden flights with counts;
  Version 2) and LIMITATIONS.md (the same statement at the top, the
  session G failures, a Version 2 section).

## 5. Fingerprint and finish

**Fingerprint:** the sha256 of every file under `results/`, `labels/`,
`configs/` and `data/derived/events/` was written before any change
(`~/padel-overnight/logs/G.scored.sha256`, 865 files) and checked after
every item and at the end: **865 checked, 0 changed or missing, 0 new**
(`~/.venvs/padel-cv/bin/python ~/padel-overnight/g_fingerprint.py check`
from the repo root). No item had to be undone. `score_eval.py` was never
run, and no number in `docs/results/` changed.

**Left on this Mac, not committed:** `data/demo_rendered_before_g/` and
`data/demo_data_before_g/` (F's renders and page data, for the before/after
QA), `data/scratch_g/` (the shot-features proof), `data/uploads/` (the two
timed app runs; my three scratch runs were deleted), `data/app_test/` (the
60 s cut), `demo/qa/g/` (every QA still). The rendered clips are in
`data/demo_rendered/` (their CRFs in `encoding.json`).

**Before you submit (carried over from F, updated):**
1. Open the page in a normal Chrome window once
   (`cd ~/Computer_vision_test/dist/site && python3 -m http.server 8000`):
   headless Chrome drew everything except the video itself. Tick "raw
   detections" and "show rejected flights" to see what is hidden.
2. Watch the reel: `open ~/Computer_vision_test/demo/media/demo_reel_1.mp4`
   (then `_2`, `_3`). It is now three files at 1080p; the old single
   `demo_reel.mp4` is gone (F's copy is in `data/demo_rendered_before_g/`).
3. Fill `LIVE_PAGE_URL`, `DECK_URL` and `REVIEW_HOURS` in README.md; push
   (`git push origin main`; nothing was pushed tonight); upload `dist/site/`.
4. Try the app once yourself: `~/.venvs/padel-cv/bin/python scripts/app.py`,
   then http://localhost:8003. The two timed runs are listed there.

## 6. The camera check (optional)

`scripts/camera_check.py` projects the net tape (0.92 m at the posts, 0.88 m
at the centre) and the glass tops through the camera the 3D fit uses, onto
the middle frame of dev shots 30, 32, 80 and Kuwait shots 3, 15, 9, and finds
the real tape as the brightest row within 12 px of its projection (median
over about 160 columns each, posts and hidden stretches left out).

| Setup | Shot | Focal length | Tape offset (real minus projected) | Height at the net |
| --- | --- | --- | --- | --- |
| Rotterdam | 30 | 2,703 px | -1.0 px | about 1.1 cm |
| Rotterdam | 32 | 2,708 px | -1.1 px | about 1.2 cm |
| Rotterdam | 80 | 2,743 px | -1.4 px | about 1.5 cm |
| Kuwait | 3 | 2,761 px | +0.4 px | about 0.4 cm |
| Kuwait | 15 | 2,778 px | +0.4 px | about 0.4 cm |
| Kuwait | 9 | 2,829 px | -1.1 px | about 1.2 cm |

All under the brief's 3 px, so LIMITATIONS.md gets no height-bias entry; by
eye the projected tape lies on the white tape and the glass tops on the
glass edges (`demo/qa/g/camera/`). **So the camera is not what sinks
flights under the net:** depth along its line of sight is. That is the
first thing version 2 has to solve.

## What I would do first in version 2

1. **Solve each rally as one physics problem**, anchored at its asserted
   contacts, with the net tape and the walls as hard limits: the side view's
   checks show most single-flight fits slide along the camera's line of
   sight (behind the glass, under the net) while still fitting the pixels.
   The camera check says the camera is good enough to do this with.
2. **Track the ball by whole flight pieces**, with a mirror test for glass
   reflections, instead of one point per frame: today's per-frame track
   leaves 60% or more of each clip without a confirmed piece.
3. **Put TrackNetV3 back in, or fine-tune WASB on our own padel frames**,
   where most missed bounces are lost (F's funnel).
4. **Label a few rallies of another match** to score version 2; the
   Rotterdam eval rallies have been looked at too often now.
5. **A hosted upload page** on a pay-per-use GPU, uploads only (YouTube
   blocks cloud servers and its terms forbid downloading).
