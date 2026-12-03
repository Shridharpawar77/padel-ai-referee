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
| 1 | One clean ball | code and page data committed (`77b8715`); QA in progress | `src/padel/viz/ball_pieces.py`, `src/padel/viz/render.py` |
| 2 | Side view that obeys physics | in progress | `src/padel/viz/side_view.py` |
| 3 | Local app | not started | |
| 4 | Figures, site, words | not started | |
| 5 | Report and finish | not started | this file |
| 6 | Camera check (optional) | not started | |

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

**A bug found while measuring:** the first version held the fading ring
still at a piece's end while the ball flew on (and once past the clip's
last frame). Seen on the eval crop sheet, confirmed on dev clip 80, fixed
(the ring now lives only on the curve's frames); every number above is
after the fix.
