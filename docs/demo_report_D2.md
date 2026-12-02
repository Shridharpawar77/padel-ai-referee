# Demo report, session D2 (changes to the demo)

Wednesday 2 Dec 2026, 16:27 to about 17:40 (UTC+4). Branch `demo-d`, worktree
`~/Computer_vision_test-D`. Brief: `docs/overnight-D2.md`; session D's ground
rules (`~/padel-overnight/overnight-D.md`) still hold. Session D's report is
`docs/demo_report.md`.

The demo shows what the pipeline outputs. **It makes no accuracy claims.**

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Event log easy to read | done | `src/padel/viz/{render,events_data}.py`, `demo/app.js` |
| 2 | Players and bounces on the minimap | done; the hiding rules fired 0 times on the three clips | `src/padel/viz/{overlay_data,render}.py`, `scripts/build_demo.py`, `demo/{app.js,index.html,style.css}` |
| 3 | Bounces on both halves | done: far bounces appear on shot 80 only (6); shots 32 and 30 have none in their logs | counts below |
| 4 | Wait for C4, then rebuild | done: `C4.done` appeared 17:16; rebuilt and re-rendered 17:17–17:18; 9 stills in `demo/qa/d2/` | `demo/data/` (rebuilt), the reel and rendered clips |
| 5 | Report and finish | done | this file |

Tests: 334 passing, 3 skipped (`PYTHONPATH=src ~/.venvs/padel-cv/bin/python
-m pytest -q --ignore=tests/test_wasb_windows.py`; that file needs the WASB
submodule, which this worktree does not have). The page's JS ran in node on
the rebuilt data (`tests/js/demo_page.js`); it has still not been opened in
a real browser.

Commits: `c9c4db3` (event panel and minimap), `4189f9b` (first still at the
first far bounce), `1b8f7bd` (rebuild from C4's outputs), and this report.

## How to watch it

**The reel** (3 rallies, about 76 s, 21.6 MB):
```
open ~/Computer_vision_test-D/demo/media/demo_reel.mp4
```
The rendered clips one by one: `demo/media/rendered/shot_032.mp4`,
`shot_080.mp4`, `shot_030.mp4`.

**The page:** `cd ~/Computer_vision_test-D/demo && ~/.venvs/padel-cv/bin/python
-m http.server 8000`, then http://localhost:8000 in Chrome.

## What changed

On the page and in the video alike (the video in `src/padel/viz/render.py`,
the page in `demo/app.js` with the same constants, scaled 1.5×):

**1. The event log** is now a panel on the left, just above the sponsor
boards (720p: x 12–368, bottom edge y 620; about y 474–620 with 4 lines):
- dark, 60% opaque backing; text about 20 px (Hershey scale 0.6 in the
  video, 30 px on the page's 1920-px canvas);
- up to 4 lines, newest on top, each kept 2.5 s (75 frames);
- a coloured dot before each line by kind: bounce pink, hit yellow, wall
  cyan, serve violet, point white, other grey;
- a header, "Event log · leanings uncalibrated", so the lines can be short:
  "Bounce · abstained, leans IN 1.00", "Hit · team_A_right", "Wall · glass",
  "Serve · abstained, leans FAULT 0.98", "Rally start · no serve seen";
- the ring on each contact stays (1 s), now in the kind's colour.

**2. The minimap:**
- 1.4× larger: 11.2 px/m in the video (box x 1148–1272, y 96–332), 20 px/m
  on the page (220 × 420 canvas);
- players: filled dots in team colours, drawn only when the build marked
  them "shown" (hidden where the frame's court sample is flagged not ok, or
  as the third player on a half; see below);
- floor bounces: small crosses (6 px across in the video, against a 12 px
  player dot), green in, red out, grey abstained; C3's fitted landing points:
  small rings; only the last 4 bounces of the last 6 s, each fading out over
  its last 3 s;
- a short legend under it: "● players  ✕ bounces" and "○ landing (3D fit)".

**Data** (`demo/README.md` has the formats): each player in `overlay.json`
has a `minimap` status, and `overlay.json` has `minimap_counts`; each row in
`events.json` has a `kind`, and its `badge` is the short line.

## The stills to look at

In `demo/qa/d2/` (not committed; gitignored). Three per clip by a fixed rule
(the first far-half bounce, else the first bounce; the middle; the last
racket hit), all checked by eye:

| Still | What to look at |
| --- | --- |
| `shot_080_0211.jpg` | a far-half bounce cross on the minimap (24613, but see the mistakes below), the ring on the ball, 4 panel lines |
| `shot_080_0341.jpg` | far crosses at the far baseline (24715) and three near ones; 4 lines with bounce, wall and hit markers |
| `shot_080_0539.jpg` | far crosses at 24930 and a faded one at 24798 (C4's new far bounce) |
| `shot_032_0091.jpg` | no far bounce on shot 32, so the first bounce (9250, near, with a landing ring); "Rally start · no serve seen" |
| `shot_032_0426.jpg` | the bounce of clip 294 (4.4 s earlier) half faded, cross and landing ring, beside four clear player dots |
| `shot_032_0700.jpg` | the last hit; the event panel with hits and walls |
| `shot_030_0314.jpg` | the first bounce (8805): pink ring on the ball, cross under team_A_left's dot |
| `shot_030_0319.jpg` | the middle of shot 30 |
| `shot_030_0447.jpg` | four near crosses: 8805, and three near the net (the run 8882–8895 listed below) |

Extra checks, also in `demo/qa/d2/`:
- `look_shot_080_far_bounce_24798.jpg`: the minimap at clips 392–398; C4's
  new far bounce appears at clip 396 on the far baseline;
- `look_shot_030_0600_lines.jpg`: shot 30 at 9091, after C4's court-jump
  fix: the drawn court lines now lie on the painted lines (session D saw them
  about 55 px off here);
- `look_shot_080_0209_0226.jpg`, `look_shot_030_0389_0406.jpg`: raw-frame
  strips of two runs of floor contacts (see the mistakes below).

## The minimap's hiding rules: how often they fired

From `minimap_counts` in each `overlay.json` (after the rebuild):

| Clip | Frames with players | Court sample not ok | Frames with 3 on a half | Players hidden by the 2-per-half rule |
| --- | --- | --- | --- | --- |
| shot 032 | 852 | 0 | 0 | 0 |
| shot 080 | 682 | 0 | 0 | 0 |
| shot 030 | 638 | 0 | 0 | 0 |

So the "more than 2 players on one half" that the minimap seemed to show
was the bounce markers looking like player dots, not players: no frame of
the three clips puts 3 foot points on one half. No court sample of these
shots is flagged not ok, either before or after C4. C4's court-jump fix
on shot 30 (9071–9121) keeps those samples `ok: true` with the last
consistent homography (from 9061) and records the jump; the rule leaves
those players shown, which is right: the earlier homography fits these
frames (the camera did not move; the lines now match the picture).

## Bounces per half, after C4

From the rebuilt `demo/data/shot_*/events.json` (C4's rally logs, written
17:14:55–56 local).

| Clip | Floor bounces before → after | Near before → after | Far before → after | Far ones after (source frame, court m) |
| --- | --- | --- | --- | --- |
| shot 032 | 9 → 8 | 8 → 8 | 1 → **0** | none |
| shot 080 | 10 → 10 | 5 → 4 | 5 → **6** | 24613 (8.92, 15.33), 24715 (8.91, 19.73), **24798 (5.56, 20.05), new**, 24930 (5.75, 17.42), 24988 (2.69, 14.19), 24991 (2.80, 13.93) |
| shot 030 | 7 → 7 | 6 → 7 | 1 → **0** | none |

What changed, by event:
- **Shot 32:** 9262, the "bounce" at x 10.49 m outside the side wall, is
  gone (C4 retyped it as a wall contact). 9249 became 9250. 9862's point
  moved from (7.24, 1.47) to (7.20, 1.09) m. The serve at 9227 is gone: the
  rally now starts at 9216 with "no serve seen" (C4's report: removing still
  false points cost shot 32 its serve).
- **Shot 80:** a new far bounce at 24798, at the far back-wall base, leaning
  OUT 0.52 (C4's rally-structure search; C4 saw the drive land deep there).
  The serve is now found: team_B_right at 24430, after her self-bounce, which
  is before the rally's start and so no longer a bounce on the minimap.
- **Shot 30:** 8676, the side-wall contact typed floor at x −0.27 m, is gone.
  A new near floor contact at 8895 (4.99, 8.65) m.

**So far-side bounces do appear, but only on shot 80.** Shots 32 and 30
have none in their rally logs, so the minimap shows none: the drawing is
not the gap. C4's report explains shot 32: in its far windows the far
player took the ball in the air (lobs smashed), and elsewhere the ball
tracker has no detection at the bounce. The far half's bounce count is
still mainly a tracking gap.

## Pipeline mistakes seen on these clips (after C4)

Seen by eye on dev shots while checking the overlays. These are examples
for the next pipeline round, not a measurement. Frames are source frames,
with the clip frame in brackets.

| Shot | Frames | What the overlay shows | Likely stage |
| --- | --- | --- | --- |
| 80 | 24613, 24617, 24622, 24626 (clip 211–224) | Four floor contacts in 13 frames, marching from y 15.3 m to 0.6 m along x ≈ 8.4–8.9 m. The strip (`look_shot_080_0209_0226.jpg`) shows one flight: the far player's shot crossing the net and coming down through the near half. 24613 is the ball in the air just after the far hit, so this run, and one of shot 80's six far "bounces", is probably not a bounce. At most one of the four is real. | contact type (floor typed along a flight) |
| 30 | 8882, 8886, 8895 (clip 391–404) | Three near floor contacts in 13 frames at y 7.97, 6.87, 8.65 m. The strip (`look_shot_030_0389_0406.jpg`) shows the ball crossing the net, coming down, and team_A_left hitting it at about 8895: at most one bounce. 8895 is new after C4. | contact type |
| 30 | 9016, 9024, 9032 (clip 525–541) | Three near floor contacts in 16 frames (y 3.66, 1.11, 2.16 m). | contact type |
| 80 | 24988, 24991 (clip 586–589) | Two far floor contacts 3 frames apart, 0.3 m apart: one bounce counted twice. | contact candidates |
| 80, 30 | serve 24430, serve 8570 | Both found serves lean FAULT (0.98 and 0.99). The serve's p is the product of its checks: "lands in box" is 0.5 (the serve's bounce was not seen) and "server behind line" leans NO (0.86 and 0.96). So a serve whose bounce is unseen leans FAULT whatever happened. Shown as pipeline output; the viewer sees "Serve · abstained, leans FAULT 0.98". | serve calls (how the checks combine), server foot point |
| 32 | 9216 | The rally starts with "no serve seen": C4's still-point filter removed the false point that C3's serve was found through (C4's report says so). The real serve is by team_A_right on the far side. | ball track near the far floor |
| 32 | 9585 (clip 426) and others | "Hit · team_A_right" twice within 2.5 s: one swing counted as two hits (C4: far hits over-counted). | contact candidates |

Session D's mistakes that C4 fixed, as seen in the rebuilt demo: shot 30's
court lines after 9071 (fixed), the floor bounces outside the side walls on
shots 30 and 32 (retyped), shot 80's serve (found), the airborne contacts'
far-off court points (none left: non-floor contacts now carry only the
flight's 3D point, on a wall plane, for example (9.17, 20.0, 1.02) m at
24710; the page's table prints it as it is). Not re-checked: the static
track points on shot 32 at 9875–9884 and the net-tape point at 9736.

## Outputs the final build uses

Every file and its modification time is in each JSON's `meta.inputs`.

| What | File (under the main folder's `data/derived/`) | Written (local) |
| --- | --- | --- |
| Court samples | `court/shot_NNN.json` (shot 30 rewritten by C4) | 30: 16:51; 32 and 80: 1 Dec |
| Players | `players/shot_NNN.jsonl` (shot 30 re-run by C4) | 30: 16:55; 32 and 80: 2 Dec, night |
| Ball track, flights, landing points | `events/flight_tracks/wasb_tennis/`, `events/flights/` (C4's re-run of C3's stage) | 17:11–17:14 |
| Camera | `events/camera/shot_NNN.json` | 17:10 |
| Rally logs | `events/rallies/shot_NNN.json` (C4) | 17:14 |
| Player names, scouting | `events/identities.json`, `events/scouting.json` (C2; not re-run by C4) | 09:44, 09:45 |

The scouting panel is therefore still C2's match-wide one from this morning.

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
- **Before C4 finished, I checked the drawing on preview stills** made by a
  scratch script (`/tmp`, not committed) that rebuilt the rows and player
  statuses in memory from the committed rally logs. `demo/data/` was not
  rebuilt until `C4.done` existed.
- **Waiting for C4** with a background `until [ -f .../C4.done ]; do sleep
  60; done`, as session D waited for C3. C4 finished after 51 minutes, so
  one 2-hour wait was enough. Before rebuilding I checked C4's report (every
  item done), that every C4 output for the three shots was written before
  `C4.done`, and that `main` had not changed `src/padel/io/event_log.py` or
  the data loaders (this worktree's older copy rejects unknown fields).
- **Pipeline mistakes are reported, not hidden.** The runs of floor contacts
  a few frames apart put up to 4 crosses near each other on the minimap.
  The demo shows what the logs say; filtering them in the demo would be
  tuning the pipeline in the wrong place.
- **The near/far split for counting is y < 10 m / y ≥ 10 m**, the same
  split the minimap rule uses (`padel.viz.overlay_data.court_half`).

## Suggested lines for LIMITATIONS.md (dated 2026-12-02, session D2)

- On the demo clips, floor contacts come in runs a few frames apart along a
  single flight (shot 80: 24613–24626, four in 13 frames from far to near;
  shot 30: 8882–8895 and 9016–9032). At most one per run is a bounce, so
  the minimap and the in/out calls show more bounces than happened, and one
  of shot 80's far bounces (24613) is a ball in the air.
- After C4, far-half floor bounces appear on only one of the three demo
  clips (shot 80: 6; shots 32 and 30: 0). Far bounces are still mostly
  missing, as C4's report says (tracking at the far floor).
- A serve's leaning multiplies its checks' probabilities, including 0.5 for
  an unseen serve bounce, so serves lean FAULT (0.98 and 0.99 on the two
  found serves) whatever happened. It abstains, but the leaning is
  misleading.
- The demo page has still only been run in node with a fake DOM, never in a
  real browser.

## Files this session changes (for the merge)

Changed: `src/padel/viz/{events_data,overlay_data,render}.py`,
`scripts/build_demo.py`, `scripts/render_demo_video.py`,
`demo/{app.js,index.html,style.css,README.md}`, `demo/data/` (rebuilt),
`tests/test_viz_data.py`, `tests/test_viz_render.py`, `tests/js/demo_page.js`.
New: `docs/demo_report_D2.md`. Not touched: CLAUDE.md, LIMITATIONS.md,
SOURCES.md, docs/decisions.md, configs/, and everything under `src/padel/`
outside `src/padel/viz/`. Not committed (gitignored): `demo/media/` and
`demo/qa/` (including `demo/qa/d2/`).
