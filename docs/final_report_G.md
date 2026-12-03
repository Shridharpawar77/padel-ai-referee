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
