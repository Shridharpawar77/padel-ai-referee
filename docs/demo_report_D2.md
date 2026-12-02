# Demo report, session D2 (changes to the demo)

Wednesday 2 Dec 2026, from 16:27 (UTC+4). Branch `demo-d`, worktree
`~/Computer_vision_test-D`. Brief: `docs/overnight-D2.md`; session D's ground
rules (`~/padel-overnight/overnight-D.md`) still hold. Session D's report is
`docs/demo_report.md`.

The demo shows what the pipeline outputs. **It makes no accuracy claims.**

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Event log easy to read | code done and committed (16:5x); final look checked after the rebuild | `src/padel/viz/{render,events_data}.py`, `demo/app.js` |
| 2 | Players and bounces on the minimap | code done and committed (16:5x); counts after the rebuild | `src/padel/viz/{overlay_data,render}.py`, `scripts/build_demo.py`, `demo/{app.js,index.html,style.css}` |
| 3 | Bounces on both halves | "before" counts taken (below) | |
| 4 | Wait for C4, then rebuild | waiting: C4 started 16:25; wait loop started 16:31 | |
| 5 | Report and finish | not started | this file |

## Bounces per half, before C4

From the committed `demo/data/shot_*/events.json` (built by session D from
C3's rally logs, written 13:22 local; this is what the current reel shows).
Near half: court y < 10 m; far half: y ≥ 10 m.

| Clip | Floor bounces | Near | Far | Far ones (source frame, court m) | C3 landing points near / far |
| --- | --- | --- | --- | --- | --- |
| shot 032 | 9 | 8 | 1 | 9262 (10.49, 10.27): outside the side wall, at the net | 3 / 0 |
| shot 080 | 10 | 5 | 5 | 24613, 24715, 24930, 24988, 24991 | 1 / 1 |
| shot 030 | 7 | 6 | 1 | 8676 (−0.27, 15.34): the side-wall contact typed floor | 1 / 0 |

So on shots 32 and 30 no real far-half floor bounce is on the minimap: each
one far "bounce" is a point outside the enclosure (session D's report).

## Decisions

- **Event panel spot: bottom edge at y 620 (720p), growing upwards to about
  y 474 with 4 lines; x 12 to 368.** I measured, on the three demo clips,
  how often player boxes and ball points fall inside a 368 × 146 px panel at
  the top, middle and bottom of the brief's x 12–380, y 440–620 area:
  | Panel y | Frames with a player box inside | Ball points inside |
  | --- | --- | --- |
  | 440–586 | 357 of 2,172 | 20 of 1,250 |
  | 452–598 | 347 | 14 |
  | 466–612 | 337 | 12 |
  | 474–620 | 332 | 11 |
  The lowest covers least. The overlaps are mostly the panel's right edge
  touching the near-left player's box when she stands deep. With fewer lines
  the panel is shorter and covers only the lowest part; with no live line it
  is not drawn.
- **"Uncalibrated" moves from every line into the panel's header**
  ("Event log · leanings uncalibrated"). At about 20 px (Hershey scale 0.6:
  16 px capitals and 4 px descenders) the old line "Bounce · abstained
  (leaning IN 1.00, uncalibrated)" is too wide for the panel. The lines now
  read "Bounce · abstained, leans IN 1.00". The page's table still says
  "uncalibrated" on every call, and the top strip and legend say it too.
  Once a rally log is calibrated, the header drops it.
- **"Rally start · no serve seen (starts mid-point)" is now "Rally start ·
  no serve seen"**, to keep it to one short line.
- **Marker colours by kind**: bounce pink, hit yellow (the ball's colour),
  wall cyan, serve violet, point white, anything else (net, body, other
  contact, rally start) grey. The bounce marker is not green, red or grey,
  so it is not read as an in/out call; the in/out leaning is in the words.
  The ring on the contact uses the same colour.
- **The ring on a contact stays 1 s** (as before) while its line stays 2.5 s:
  a ring left on the court for 2.5 s after the ball has gone would point at
  nothing.
- **No fade on the panel lines.** Lines simply leave after 2.5 s (or when a
  fifth line pushes them out). Session D's page faded badges but the video
  did not; now neither does.
- **The minimap's player rules are decided once, at build time,** in
  `padel.viz.overlay_data.minimap_status`, and stored per player
  (`"minimap": "shown"` or the reason it is hidden). The page and the video
  then cannot disagree, and the build counts how often each rule fired
  (`minimap_counts` in `overlay.json`).
- **"Court sample not ok"** means: the court sample nearest the frame (ok or
  not; samples are every 10 frames) is flagged not ok. The build now reads
  every sample's flag from the court file, not only the ok ones. The player
  boxes on the video stay: they come from the image, not the court fit.
- **The 2-per-half rule**: a half that holds more than 2 shown players keeps
  those whose slot is on that half (near_left and near_right on the near
  half) and hides the others there. If only one slot belongs, only one is
  kept: a player whose slot says the other half is the likely error.
- **"The last 4 bounces, or those from the last 6 s"** is read as both: at
  most the 4 newest, and none older than 6 s. Each marker is fully opaque
  for 3 s and then fades out over the next 3 s. The same window applies to
  C3's landing rings. Bounces are drawn on top of the players, so a bounce at
  a player's feet stays visible.
- **Cross size**: 6 px across at 720p (the player dot is 12 px), 8 px on the
  page's minimap (the dot is 16 px).
- **Minimap 1.4 × larger**: 11.2 px/m on the video (124 × 236 px box at
  x 1148–1272, y 96–332: right edge 8 px from the frame's, top below the
  channel logo)
  and 20 px/m on the page (220 × 420 canvas; the side column grows from 230
  to 240 px). On the video it still covers only the right glass and the
  crowd; its short legend below it covers a line judge's legs at times.
- **The minimap legend has a second line, "○ landing (3D fit)"**, since the
  rings are on the minimap too and nothing else explains them.
- **New stills go to `demo/qa/d2/`**; session D's stay in `demo/qa/`.
- **Before C4 finishes, I checked the drawing on preview stills** made by a
  scratch script (`/tmp`, not committed) that rebuilds the rows and player
  statuses in memory from the committed rally logs. `demo/data/` is not
  rebuilt until C4 is done.
