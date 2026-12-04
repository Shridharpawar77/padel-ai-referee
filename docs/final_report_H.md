# Final report, session H (Friday 4 Dec 2026, morning: more of the real ball, flights picked up mid-air, videos that start at once)

Brief: `~/padel-overnight/overnight-H.md`. Decisions with reasons:
`docs/decisions.md`, section "2026-12-04, session H". New failures:
`LIMITATIONS.md`, entries dated "2026-12-04 (session H)".

**Display only. Frozen pipeline: commit `e89f7c5`** (unchanged). Started
06:01 (UTC+4, the Mac's clock) on `main` in the right folder; the tree was
clean; G's fingerprint at the start: 865 checked, 0 changed or missing, 0 new.

## Status

| # | Item | Started | Status |
| --- | --- | --- | --- |
| 0 | Start checks | 06:01 | done: right folder, `main`, clean tree, fingerprint unchanged |
| 1 | More of the real ball | 06:02 | done (`758e77a`, gap fix `045aaf7`): bend cuts and the speed-scaled RMS limit on; kept by the brief's test (G's headline measure); 6 of 8 clips still under 40% |
| 2 | Side view: flights picked up mid-air | 06:11 | done (`e7e24c2`): 29 of 54 flights drawn (G: 17), 12 with a hollow start, 25 hidden, 10 inferred arcs |
| 3 | Videos, figures, site | 06:10 (render), 06:17 (rest) | done (`e5357e5`, `b15e9ab`, `045aaf7`): every served MP4 and reel already moov-first; clips and reels re-rendered under 25 MB; one figure redrawn; site 36 files, 90.4 MB, served and fetched on 8010 |
| 4 | App: cancel, time left | 06:13 | done (`440efa2`): cancel stops the whole process group; "finishing this stage" instead of 0 s; real cancel test clean |
| 5 | Report and finish | 06:24 | done at 06:29: this file; fingerprint unchanged (865 of 865) |

Tests: 489 pass (`~/.venvs/padel-cv/bin/python -m pytest -q`). `demo/qa/` is
gitignored, so every still named below is on this Mac only.

## Read this first

1. **The ring is on screen more, but bend cuts rarely fire.** Ring share
   rose on 7 of 8 clips (eval shot 20: 14% to 22%; dev 32: 21% to 27%), and
   the ring's off-ball time stayed within the brief's 0.5 s per minute of G
   on all three eval clips by G's headline measure. But the brief's bend cut
   fired only 3 times in 8 clips: most of the gain comes from the optional
   speed-scaled RMS limit (5 px rising to 10 px for fast balls), chosen on
   the dev clips. **Eval shot 67 from frame 285, the example that motivated
   this session, is still hidden**: the cut at frame 300 is found, but the 9
   detections before it are 10 to 13 px off any quadratic. 6 of 8 clips are
   still under 40%; no other gate was loosened.
2. **Counting unclear crops as off** (G's brackets), shot 20's off-ball
   time rose by more than 0.5 s per minute (1.5 to 2.3). The headline
   measure, which the brief's test follows, passed. With about three "off"
   crops per sheet, this by-eye measure cannot really resolve half a second.
3. **A flaw in my first bend cut was found in QA and fixed:** after a gap,
   the first part's curve (and a dimmed ring) ran on into the unseen turn.
   Fixed, re-judged and re-rendered; every number below is after the fix.

## 1. More of the real ball, still one ring

**What changed.** `padel.viz.ball_pieces.split_at_bends` (switch
`SPLIT_AT_BENDS`, on) runs after G's cuts and rejoin and before the gates.
A piece that one quadratic in image x and y cannot fit is cut at the
detection with the lowest combined RMS of two quadratics (each side at
least 8 detected frames), only where the two sides' fitted velocities
differ by at least 20 degrees or 30% in speed, and only if each side then
fits (directly or after its own bend cuts). The first part ends at its last
detection; the cut is stored as a contact, so the trail starts fresh there
and meets the next one when the gap is short; no floor ellipse. **The
speed-scaled limit** (`SPEED_SCALED_RMS`, on): the curve gate allows the
larger of 5 px and a quarter of the piece's median speed in px per frame,
at most 10 px. Chosen on dev clips 30, 32, 80: crop sheets of only the ring
frames it adds there (53 crops) were about 45 on the ball, 8 unclear, none
clearly elsewhere. With both switches off, the overlay equals G's exactly
(checked on all 8 clips).

**F, G and H for every demo clip** (each clip is one live-play shot; hits
are the rally log's racket hits; an appearance is a run of frames with a
ring inside the rally):

| Clip | Hits | Frames with a ring, F / G / H (full strength) | Ring appearances, F / G / H | Pieces drawn, G / H (bend cuts) |
| --- | --- | --- | --- | --- |
| eval 20 | 8 | 67% / 14% (11%) / **22% (18%)** | 20 / 10 / 13 | 11 of 66 / 18 of 68 (2) |
| eval 18 | 17 | 70% / 37% (33%) / 40% (35%) | 18 / 14 / 14 | 22 of 64 / 26 of 65 (1) |
| eval 67 | 6 | 69% / 28% (24%) / **29% (25%)** | 19 / 11 / 11 | 13 of 48 / 14 of 48 (0) |
| Kuwait 3 | 19 | 79% / 32% (28%) / **32% (28%)** | 13 / 11 / 11 | 19 of 83 / 19 of 83 (0) |
| Kuwait 15 | 21 | 88% / 43% (38%) / 44% (39%) | 9 / 12 / 12 | 20 of 73 / 21 of 73 (0) |
| dev 32 | 11 | 58% / 21% (19%) / **27% (24%)** | 15 / 7 / 8 | 9 of 43 / 12 of 43 (0) |
| dev 80 | 9 | 68% / 36% (32%) / **39% (35%)** | 16 / 12 / 13 | 13 of 48 / 14 of 48 (0) |
| dev 30 | 4 | 43% / 16% (14%) / **18% (16%)** | 11 / 7 / 8 | 7 of 29 / 8 of 29 (0) |

F has no pieces (it ringed every track point). **Bold: still under 40%, 6
of 8 clips.** Kuwait 3 gained nothing. The ring still comes up about once
per hit or fewer.

**Off-ball time, eval clips** (G's method: every k-th ring frame cropped
from the source, judged by my eye on / off / unclear; seconds per minute =
off share x ring share x 60; in brackets, unclear counted as off):

| Clip | G: on / off / unclear | H: on / off / unclear | s/min off, G | s/min off, H | H minus G |
| --- | --- | --- | --- | --- | --- |
| eval 20 | 32 / 3 / 4 of 39 | 30 / 3 / 3 of 36 | 0.6 (1.5) | 1.1 (2.3) | +0.5 (+0.8) |
| eval 18 | 31 / 3 / 6 of 40 | 32 / 3 / 5 of 40 | 1.7 (5.0) | 1.8 (4.8) | +0.1 (-0.2) |
| eval 67 | 29 / 2 / 5 of 36 | 31 / 3 / 3 of 37 | 0.9 (3.2) | 1.4 (2.8) | +0.5 (-0.4) |

Shot 20: +0.49 before rounding (0.63 to 1.13); shot 67: +0.47 (0.92 to
1.39). **Kept**: within 0.5 s per minute on each eval clip by G's headline
measure. The off share per crop barely moved; the seconds grow mostly
because the ring is on screen more. Every "off" crop is a dimmed ring
(no detection on the curve that frame). A direct look at only the frames
H adds on eval shot 20 (`demo/qa/h/shot_020_ring_added.jpg`, 34 crops):
about 2 off or unclear.

**Stills** (`demo/qa/h/`, G on top, H below):
- `shot_067_before_after_0285.jpg`, `_0300.jpg`: still empty in both (the
  piece stays hidden, see "Read this first").
- `shot_020_before_after_0406.jpg`, `_0424.jpg`, `_0090.jpg`: the stretch
  from frame 403 to 430 (the ball by the far right player after a missed
  bounce) now has a ring and trail where G showed nothing; frame 90 is the
  gap before the first bend cut.
- `shot_020_bend_0097.jpg`, `_0426.jpg`: crops just after the two bend
  cuts (the trail starts fresh at the cut; at 97 the first trail now stops
  at its last detection, frame 89, instead of running across the star logo
  into the unseen turn).
- Crop sheets: `shot_0{20,18,67}_ring_after.jpg` (H; G's are in
  `demo/qa/g/`), `shot_0{30,32,80,20,18,67}_ring_added.jpg` (only the ring
  frames H adds).

## 2. The side view draws flights the tracker picked up mid-air

`padel.viz.side_view`, switch `SHOW_MIDAIR_STARTS` (on): "starts away from
a contact" no longer hides a flight by itself; each flight's record carries
`midair_start`, and a flight that fails only that check is drawn like the
others with a small hollow circle at its first point. The page's text and
the figure's legend say "hollow circle: the tracker picks the ball up here,
not at a logged contact"; the caption counts them. Every other check still
hides. Inferred arcs were recomputed with the new set of drawn flights.

| Clip | Fitted | Drawn, G / H | H drawn with a hollow start | Hidden, G / H (H by check; a flight can fail two) | Inferred drawn / rejected, G / H |
| --- | --- | --- | --- | --- | --- |
| eval 20 | 8 | 2 / 4 | 2 | 6 / 4: under the net 2, starts behind the near wall 2, starts outside a side wall 1 | 0/0 / 0/0 |
| eval 18 | 8 | 3 / 4 | 1 | 5 / 4: starts behind the near wall 4 | 1/1 / 1/0 |
| eval 67 | 6 | 1 / 4 | 3 | 5 / 2: goes behind the far wall 1, starts behind the near wall 1 | 2/0 / 2/0 |
| Kuwait 3 | 6 | 2 / 3 | 1 | 4 / 3: starts behind the near wall 2, behind the far wall 1 | 3/0 / 3/0 |
| Kuwait 15 | 6 | 2 / 2 | 0 | 4 / 4: starts behind the far wall 2, under the net 1, starts behind the near wall 1 | 0/0 / 0/0 |
| dev 32 | 11 | 5 / 7 | 2 | 6 / 4: goes behind the near wall 1, over the wall top 1, starts behind the far wall 1, behind the near wall 1 | 1/0 / 1/0 |
| dev 80 | 6 | 1 / 4 | 3 | 5 / 2: goes behind the far wall 2 | 2/0 / 2/0 |
| dev 30 | 3 | 1 / 1 | 0 | 2 / 2: outside a side wall 1, under the net 1 | 1/0 / 1/0 |
| **All** | **54** | **17 / 29** | **12** | **37 / 25** | **10/1 / 10/0** |

The 12 hollow starts are exactly the 12 flights G found failing only this
check. Shot 18's one rejected arc (a 12.5 m lob) is no longer tried,
because a drawn flight now lies between its two contacts. Stills:
`demo/qa/h/side_shot_0{20,18,67}_h.png` (on shot 67, one hollow start sits
just after a floor bounce at 5.4 m, two at the net).

## 3. Videos, figures and the site

- **Faststart:** both encoders already passed `-movflags +faststart`.
  `scripts/check_faststart.py` (reads the top-level MP4 boxes) found moov
  before mdat in all 8 MP4s the site serves, all rendered clips and all
  three reels, G's and H's. Nothing needed remuxing.
- **Renders:** made beside G's (`data/demo_rendered_h/`), then copied over
  `data/demo_rendered/` and `demo/media/demo_reel_{1,2,3}.mp4`. Same CRFs as
  G (shot 20 and 18 at 23, 67 at 19, dev 18 to 20, Kuwait 23 and 25);
  largest file 24.1 MB (`demo_reel_1.mp4`). G's renders are kept in
  `data/demo_rendered_before_h/`.
- **Figures:** `docs/figures/side_view_eval_shot_018.png` redrawn (4 of 8
  flights, one hollow start; `docs/figures/README.md` updated). The demo
  still is pixel-identical between G's and H's renders, so it was not
  changed.
- **Site:** `dist/site/`, 36 files, 90.4 MB, largest 13.2 MB, every MP4
  moov-first; served with `http.server` on port 8010 and every file fetched
  once (37 URLs); exported beside the old site and then swapped (G's copy:
  `dist/site_before_h/`). Headless Chrome loads the page with the new
  caption and the hollow-circle legend (`demo/qa/h/site_page_chrome.png`).
- **Words:** README and LIMITATIONS changed only where items 1 and 2 did
  (the ring's share, the bend cuts and the fast-ball limit, the side view's
  counts and the hollow circle); two new LIMITATIONS entries for session H.

## 4. The app: a cancel button and an honest time left

- **Cancel:** every command a run waits on starts its own process group;
  "Cancel this run" marks the run "cancelled", sends SIGTERM to the group,
  then SIGKILL to whatever is left after 5 s, and keeps the folder.
- **Time left:** under a second left while a stage still runs now reads
  "finishing this stage", not "0 s".
- **Tests:** a unit test for the estimate; a unit test that cancels a shell
  and the child it started (both gone); and one real run through the app
  on port 8003: a 20 s cut of the 60 s clip (`data/app_test/rotterdam_dev_540-560s.mp4`),
  cancelled 40 s after the upload while `run_players_detect.py` was
  running. Before: `run_video.py` and that stage, one process group. 8 s
  after: `ps` showed none of the run's processes; state "cancelled"; the
  folder kept. **The first try found a bug**: on macOS, SIGKILL to a group
  whose processes have stopped but are not yet reaped raises
  PermissionError, which crashed the cancel request (the processes were
  already gone). Fixed and tested again. Both test runs are in
  `data/uploads/rotterdam_dev_540_560s_*` (cancelled).

## 5. Fingerprint and finish

**Fingerprint** (`~/.venvs/padel-cv/bin/python ~/padel-overnight/g_fingerprint.py check`,
after every item and at the end, last at 06:28): **865 checked, 0 changed or missing, 0 new**. No item had to be
undone; `score_eval.py` was never run; no number in `docs/results/` changed.

## Left for tonight

- **Shot 67 from frame 285 is still hidden.** The next step is a robust fit
  per side (drop the one or two worst detections before judging a side),
  which the brief's rule does not allow today.
- **Bend cuts fire 3 times in 8 clips**: most long hidden pieces have one
  side that no quadratic fits even after a cut. Version 2's whole-flight
  tracking is the real fix.
- **The README does not mention the app's cancel button** (the brief
  limited README changes to items 1 and 2); one sentence in its "Try it on
  your own video" section would do.
- **The by-eye off-ball measure is too coarse** for 0.5 s per minute
  differences; a few labelled ball positions on the eval clips' ring frames
  would make it a real number.
- Local copies to delete once you are happy: `data/demo_data_before_h/`,
  `data/demo_rendered_before_h/`, `data/demo_rendered_h/`,
  `dist/site_before_h/`, the two cancelled test runs in `data/uploads/`,
  and `data/app_test/rotterdam_dev_540-560s.mp4`.
