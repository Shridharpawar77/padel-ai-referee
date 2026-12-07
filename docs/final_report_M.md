# Final report, session M (the AI referee as a web app)

Started **05:56:57 (+04), Mon 7 Dec 2026** (the runner's first try: 05:56:53). Item 3 starts by 11:27 at the latest;
nothing new but the report after 14:27; everything stopped at 15:27; M.done by 15:57. Folder
/Users/shridharpawar/Computer_vision_test, branch main, at 122eb3b. Free space at the start: 14 GiB. Fingerprint at
the start: 865 files checked, 0 changed or missing, 0 new. No other overnight session was running (two VS Code
Claude sessions from Wednesday are interactive IDE sessions; left alone; a `python -m http.server 8030` is yours,
left alone). Tree clean.

## Status

| Item | Started | State |
| --- | --- | --- |
| 0. Start checks | 05:57 | done |
| Baseline stills | 05:59 | done: `demo/qa/m/baseline/` (48 stills, no console error) |
| 1. One clip in, the demo's page out | 06:00 | **done** 06:30 (code and comparison; timings below finished later) |
| 2. The web app | | |
| 3. Ready to host | | |
| 4. README, the demo page and the checks | | |
| 5. Report and finish | | |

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
