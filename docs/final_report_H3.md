# Final report, session H3 (Friday 4 Dec 2026, morning: the ball visible again, on its path, with the right tags)

Brief: `~/padel-overnight/overnight-H3.md`. Decisions with reasons:
`docs/decisions.md`, section "2026-12-04, session H3". New failures:
`LIMITATIONS.md`, entry dated "2026-12-04 (session H3)".

**Display only. Frozen pipeline: commit `e89f7c5`** (unchanged). Started
08:04 (UTC+4, the Mac's clock) on `main` in the right folder; the tree was
clean; G's fingerprint at the start: 865 checked, 0 changed or missing, 0 new.

## Status

| # | Item | Started | Status |
| --- | --- | --- | --- |
| 0 | Start checks | 08:04 | done: right folder, `main`, clean tree, fingerprint unchanged |
| 1 | The ball visible again | 08:05 | done (`73a6946`): "track" mode on; ring on 49 to 76% of frames; eval off-ball 0.8, 0.9, 1.7 s/min |
| 2 | Only the tags that matter | 08:16 | done (`42d0efd`): typed contacts only, one per burst, "all contacts" switch |
| 3 | Page and videos | 08:18 | done (`6e04f64`, `3fbe0b4`, `bbdbbbb`, this commit): site re-exported, served on 8010 and swapped in; 8 clips and 3 reels re-rendered, moov-first, under 25 MB, swapped in at 08:26; one figure; README, LIMITATIONS |
| 4 | Report and finish | 08:26 | done: this file; fingerprint unchanged (865 of 865); `H3.done` written |

Tests: 503 pass (`~/.venvs/padel-cv/bin/python -m pytest -q`). `demo/qa/` is
gitignored, so every sheet and still named below is on this Mac only.

## Read this first

1. **The ball is back on screen, with fewer false circles than before G.**
   The ring is on 49 to 58% of the frames of the six Rotterdam clips and 68
   to 76% of the two Kuwait clips (H: 18 to 44%; every detection, before G:
   43 to 88%). By eye it sits off the ball 0.8, 0.9 and 1.7 s per minute on
   eval 20, 18 and 67, against 6.1, 5.2 and 3.3 before G.
2. **Two targets missed, both said plainly.** The 60% ring share is missed
   on all six Rotterdam clips: the track's own detections cover only 37 to
   64% of their frames, and the one way to go further (carrying the ring
   past a run's end) put it off the ball in about 56 of 66 dev crops, so I
   turned that off. Eval 67's off-ball time (1.7 s per minute) misses half
   of before G (1.65) by one crop of 38. Every eval clip is below the
   overlay before G, so the switch stays on "track", as the brief's rule
   says.
3. **The ring comes and goes more often than before G** (eval 18: 29
   appearances for 17 racket hits; before G 18). A run ends at a gap of more
   than 3 frames or where the prediction breaks (a bounce, a hit), and a
   new one shows after 4 detections. It reads as the ball being lost and
   found, not as flicker on one frame, but it is more on/off than the raw
   overlay was.
4. **One disclosure on eval clips:** the first QA run's eval 20 sheet is
   where I first saw that dimmed rings were often off the ball. I made the
   change (no ring past a run's end) only after checking it on dev crop
   sheets (dev 32 and 80), and I judged the eval sheets again afterwards.
   Nothing else was changed after looking at an eval clip.
5. **One mistake caught before committing:** my first test file overwrote
   the existing `tests/test_ball_track.py` (the pipeline's ball-track
   tests). I wrote it back from `HEAD`; the new tests are in
   `tests/test_viz_ball_track.py`.

## What H left, and what I built on

H's report: all five of its items done (`758e77a` to `abd7a2c`), H2 built
nothing (`91aa100`). The tree was clean, with no uncommitted changes to
explain. I built on H's `ball_clean` block format (the page, the renderer
and the QA script all read it), its render script (`--rendered` beside the
old folder, the faststart encoder, the CRF search) and its site export
(`--out` beside the old site). H's open items are under "Left for tonight".

## 1. The ball visible again, on its path

**What changed.** `src/padel/viz/ball_track.py`, switch `BALL_MODE =
"track"` (`"strict"` calls G and H's `ball_pieces.clean_ball` unchanged;
a test checks that). It writes the same `ball_clean` block, so the page
and the video draw it with the same code:

- **Runs:** a detection joins the run when it lies within the larger of
  25 px and 0.6 times the ball's speed (px per frame) of where the run's
  last two detections put it, with at most 3 missing frames between. A
  detection that misses is dropped when the run picks up again within 3
  frames (84 such jumps dropped over the 8 clips); otherwise a new run
  starts there.
- **Shown:** a run of at least 4 detections, ring from its first frame;
  hidden when it moves less than 12 px per 15 frames, or never leaves a
  player's head or feet (unless it carries on a shown run).
- **The ring:** full on each detection, half strength in a gap of up to 3
  frames inside a run, on the smoothed path; nothing past a run's end.
- **The trail:** the run's detections smoothed by a local quadratic (±3
  frames), cut at logged contacts and at turns over 45 degrees, drawn back
  1 s by age, 3 px fading to 1 px. Neighbouring parts share the detection
  at the cut, so a bounce reads as a sharp V. G's floor ellipses are kept.
- **Changed from the brief's starting values, on dev clips 30, 32, 80:**
  the base tolerance 15 to 25 px (15 px broke one flight into hidden runs
  of 2 and 3; WASB's point jitters 5 to 10 px a frame), and no ring past a
  run's end (3 dimmed frames then a fade in the brief). Reasons and numbers
  in `docs/decisions.md`.

**Three columns, every demo clip** (G's script, extended:
`scripts/qa_clean_ball.py --middle`; ring share of the clip's frames, full
strength in brackets; ring appearances in the rally against its racket
hits):

| Clip | Before G | H | H3 | Appearances, before G / H / H3 | Racket hits |
| --- | --- | --- | --- | --- | --- |
| eval 20 | 67% (67%) | 22% (18%) | 51% (49%) | 20 / 13 / 25 | 8 |
| eval 18 | 70% (70%) | 40% (35%) | 57% (56%) | 18 / 14 / 29 | 17 |
| eval 67 | 69% (69%) | 29% (25%) | 54% (52%) | 19 / 11 / 22 | 6 |
| Kuwait 3 | 79% (79%) | 32% (28%) | 68% (65%) | 13 / 11 / 24 | 19 |
| Kuwait 15 | 88% (88%) | 44% (39%) | 76% (74%) | 9 / 12 / 18 | 21 |
| dev 32 | 58% (58%) | 27% (24%) | 49% (46%) | 15 / 8 / 20 | 11 |
| dev 80 | 68% (68%) | 39% (35%) | 58% (57%) | 16 / 13 / 23 | 9 |
| dev 30 | 43% (43%) | 18% (16%) | 30% (29%) | 11 / 8 / 13 | 4 |

**Off-ball time, eval clips** (G's method: every k-th ring frame cropped
from the source, judged by my eye on / off / unclear; seconds per minute =
off share x ring share x 60; in brackets, unclear counted as off):

| Clip | H3: on / off / unclear | s/min off, before G | H | H3 | Target (half of before G) |
| --- | --- | --- | --- | --- | --- |
| eval 20 | 34 / 1 / 3 of 38 | 6.1 (8.1) | 1.1 (2.3) | **0.8 (3.2)** | 3.05: met |
| eval 18 | 35 / 1 / 3 of 39 | 5.2 (9.4) | 1.8 (4.8) | **0.9 (3.5)** | 2.6: met |
| eval 67 | 34 / 2 / 2 of 38 | 3.3 (8.7) | 1.4 (2.8) | **1.7 (3.4)** | 1.65: missed by one crop |

The "off" crops: a dimmed ring on the score graphic (eval 20, frame 446),
a ring on a player's chest with no ball (eval 18, 187), a dimmed ring
under the ball and an empty ring at the net (eval 67, 575 and 627). The
unclear ones are mostly the ball over the crowd. Sheets:
`demo/qa/h3/shot_0{20,18,67}_ring_after.jpg`; the dev sheets behind the
"no ring past the end" decision: `demo/qa/h3/shot_0{30,32,80}_ring_dim_{gap,end}.jpg`.

**Stills, before G (top), H (middle), H3 (bottom, drawn from the page
data):** `demo/qa/h3/shot_067_before_after_0285.jpg` and `_0292.jpg` (H
shows nothing there; H3 shows the trail from the hit and the ring; at 285,
the logged bounce, the bounce detection was dropped as a jump, so the ring
is a dimmed point about 38 px short of the ball for that one frame; at 292
it is on the ball),
`demo/qa/h3/shot_020_before_after_0{200,215,230}.jpg` (a lob: H shows
nothing, H3 the rising trail to the top edge).

## 2. Only the tags that matter

`src/padel/viz/tags.py`, switch `TAGS = "typed"` (`"all"` tags every row).
It writes a `tag` on each row of `events.json` ("shown", "untyped",
"merged"); the page's event panel, contact rings and event list, and the
video's event panel, show only "shown" rows. The page's new **"all
contacts"** switch shows every row again; the line under the event list
says how many are hidden and that the scores count every contact. Typed:
floor, glass, mesh, net, racket, and body contacts (a decision: they are
typed and end the point). A burst is one family's contacts each within 5
frames of the one before; its most probable keeps the tag. Serves and the
point call keep their tags and calls; every clip's "Point · abstained,
leans …" tag shows at its rally-end frame.

| Clip | Tags shown | Untyped hidden | Merged into a burst |
| --- | --- | --- | --- |
| eval 20 | 29 | 28 | 0 |
| eval 18 | 45 | 25 | 1 |
| eval 67 | 36 | 14 | 1 |
| Kuwait 3 | 60 | 40 | 5 |
| Kuwait 15 | 61 | 28 | 7 |
| dev 32 | 26 | 13 | 2 |
| dev 80 | 27 | 20 | 0 |
| dev 30 | 16 | 9 | 0 |

Untyped contacts were 177 of the 477 contact rows. Bursts merge little on
Rotterdam (0 to 2 per clip): the far-fence repeats are mostly more than 5
frames apart. The rally-end tag cannot name its rule (double bounce, mesh
after a bounce): the rally log's reason is "play continues after frame N,
which the rules read as point-ending" (LIMITATIONS.md).

## 3. The page and the videos

- **Site first** (the page draws the ball and the tags itself from the data
  files): `scripts/export_site.py --out dist/site_h3 --serve-check --port
  8010` gave 36 files, 90.7 MB, largest 13.2 MB (every file under 25 MB,
  the folder under 100 MB); served with `http.server` on 8010 and all 37
  URLs fetched once, matching the files byte for byte. Swapped in as
  `dist/site/`; H's site kept as `dist/site_before_h3/`. Port 8010 was
  free before and after; I did not touch 8001, 8002, 8003 or 8020.
- **Videos:** all 8 demo clips and the 3 eval reels re-rendered with H's
  script and encoder (`-movflags +faststart` is in `padel.viz.render.encode`)
  into `data/demo_rendered_h3/`, then swapped in only when every file had
  passed: each under 25 MB and moov before mdat. G's CRF rule gave the same
  CRF as H on every file (18 to 23; Kuwait 3 at 25, outside the brief's
  range as before, to stay under 25 MB):

  | File | CRF | MB |
  | --- | --- | --- |
  | eval 20 / reel 1 | 23 / 23 | 24.2 / 24.2 |
  | eval 18 / reel 2 | 23 / 23 | 23.0 / 23.0 |
  | eval 67 / reel 3 | 19 / 19 | 23.9 / 24.0 |
  | Kuwait 3, Kuwait 15 | 25, 23 | 23.0, 23.5 |
  | dev 32, 80, 30 | 20, 18, 18 | 23.2, 23.7, 21.7 |

  H's renders are kept in `data/demo_rendered_before_h3/` (H's served
  reels in its `served_reels/`). `scripts/check_faststart.py` on
  `dist/site`, `demo/media` and `data/demo_rendered`: every MP4 moov-first.
- **Figures:** `docs/figures/demo_still_eval_shot_018.jpg` redrawn from the
  H3 render (ring on the ball at the net, thin trail, typed tags); the
  side-view figure is unchanged because the side view did not change.
- **Words:** README and LIMITATIONS now describe the "track" ball (the ball
  where its track is consistent; isolated, static and jumping detections
  hidden; the raw switch shows everything) and the typed tags with their
  switch. The video's strip, title cards and legend say "ball: where its
  track is consistent".

## Left for tonight

From this session:

- **The 60% ring share on Rotterdam** needs more detections, not looser
  rules: the track's detections cover only 37 to 64% of those clips'
  frames. Version 2's whole-flight tracking (or a ball model fine-tuned on
  padel) is the real fix.
- **The ring comes and goes more often than before G.** Next step: bridge
  two runs across a gap of 4 to 6 frames when the second starts where the
  first predicts (a dimmed ring and trail through the gap). Not tried.
- **Eval 67's off-ball time** misses half of before G by one crop; the
  by-eye measure cannot resolve that. A few labelled ball positions on the
  eval clips' ring frames would make it a real number (H's item too).
- **A bounce detection can be dropped as a jump** (eval 67, frame 285: the
  detection at the logged floor bounce is 51 px off the straight-line
  prediction, so the ring that frame is a dimmed point 38 px from the
  ball). Found on an eval still, so not changed tonight; try on the dev
  clips: never drop a detection at a logged contact.
- **The prediction uses two points**, so WASB's jitter sets the 25 px base
  tolerance; a three-point (quadratic) prediction would allow a tighter one.
- **Body contacts are shown as typed tags** (6 rows). If you would rather
  hide them, remove `"player"` from `padel.viz.tags.FAMILY`.
- **The rally-end tag cannot name its rule** (double bounce, mesh after a
  bounce): the rally log does not record which rule ended the point. That
  is a pipeline change, so it waits until after the freeze.
- **Not checked in a real browser this session.** The node page test runs
  `app.js` on every clip's real data (tags filtered and "all contacts"
  ticked), and the site was served on 8010 with every file fetched once,
  but I did not open it in Chrome.
- Local copies to delete once you are happy: `data/demo_data_before_h3/`,
  `dist/site_before_h3/`, `data/demo_rendered_before_h3/` (H's renders and
  served reels), `demo/qa/h3/*_dim_*.jpg` (scratch sheets), and the render
  log `data/render_demo_H3.log`.

H's unfinished items (from `docs/final_report_H.md`):

- **Shot 67 from frame 285** was still hidden in G and H's drawing; the
  "track" drawing now shows it (stills above), but "strict" still hides it.
- **Bend cuts rarely fire** (3 in 8 clips) in the "strict" drawing.
- **The README does not mention the app's cancel button**; one sentence in
  its "Try it on your own video" section would do.
- **The by-eye off-ball measure is too coarse** (see above).
- H's local copies: `data/demo_data_before_h/`, `data/demo_rendered_before_h/`,
  `data/demo_rendered_h/`, `dist/site_before_h/`, the two cancelled test
  runs in `data/uploads/`, and `data/app_test/rotterdam_dev_540-560s.mp4`.

## Fingerprint

`~/.venvs/padel-cv/bin/python ~/padel-overnight/g_fingerprint.py check`
from the repo root, after each item and at the end (08:26): **checked 865
files: 0 changed or missing, 0 new.** No item touched a scored file, so
nothing was undone. Nothing under `results/`, `labels/`, `configs/` or
`data/derived/events/` was written, `score_eval.py` was not run, and no
number in `docs/results/` changed. Only display code and the demo's data
files changed (`ball_clean` in `overlay.json`, a `tag` field and
`tag_counts` in `events.json`).

Tests: 503 pass (`~/.venvs/padel-cv/bin/python -m pytest -q`).
