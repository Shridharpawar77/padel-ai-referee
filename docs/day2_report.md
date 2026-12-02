# Day 2 report, session C2 (events pipeline and the review page)

Wednesday 2 Dec 2026, from 08:55 (UTC+4). Plan: `~/padel-overnight/overnight-C2.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C2").
Failures and assumptions: `LIMITATIONS.md`.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Small fixes from last night | done | CLAUDE.md edits, `ball/scoring.py` docstring |
| 1 | Ball tracks from the candidates | done | `data/derived/events/ball_tracks/wasb_tennis/` (46 shots), `data/qa/events/ball_track_*` |
| 2 | Camera model and the court's walls | done | `data/derived/events/camera/` (46 shots), `camera_summary.csv`, `data/qa/events/camera_montage.jpg` |
| 3 | Contacts: detection, type and surface | done | `data/derived/events/contacts/` (46 shots, 1,473 candidates), `data/qa/events/contacts_shot_*` |
| 4 | Rally logs and calls | done | `data/derived/events/rallies/` (46 logs), `scripts/after_review.py` (tested end to end), `docs/results/speed.md` |
| 5 | The review page for Thursday | done; logic tested in node with a fake DOM, not yet opened in Chrome | `review/`, `scripts/review_server.py`, `scripts/build_review.py`, `data/review/` |
| 6 | Player identity for scouting | done | `data/derived/events/identities.json`, `scouting.json`, `data/qa/events/identities_montage.jpg` |
| 7 | Report and finish | not started | |

## Notes as I go (folded into the sections below at the end)

### Item 1, ball tracks: what I saw on dev shots 30, 32 and 80 (no metric)

- Where the track and the raw rank 1 disagree ("moved"), rank 1 usually sits
  on a racket, a head or a logo (scores 0.18 to 0.51) and the track is on a
  ball: the Viterbi does what it should there.
- Shot 30, frames 8728-8730: two balls in view (one lying by a player's feet,
  rank 1 at 0.75-0.80; one moving near the net). The track follows the moving
  one. Nothing in the tracker knows which ball is in play.
- Interpolated points across a racket hit sit off the ball (9228, 9295, 9805):
  a straight line cuts the corner of the true path.
- After lowering NO_BALL_SCORE from 0.2 to 0.15, 5 strong rank-1 frames are
  still left out on these three shots (8719; 24480, 24831, 24879, 24909): a
  real ball seen strongly in one frame between weak ones.

### Item 2, camera: what I saw

- Shot 12 at full resolution: the projected net top sits on the white net
  tape, the near back glass top (z = 3 m) on its dark top rail (501 vs 505
  px), the far glass top within about 4 px, corner edges on the posts. So
  the focal length (about 2,730 px) is right there.
- All 46 main-camera shots agree: f median 2,700 to 2,760 px, camera at
  about (4.9, -17.5, 8.2) m, i.e. centred, 17.5 m behind the near baseline and
  8.2 m up. Montage: net top on the tape in every tile.
- Fails where the view changes inside a shot (dev shot 30 from frame 9071;
  shot 25 frame 7669): the floor still fits but f drops to 1,800-2,150 px and
  the net top projects 20-30 px below the tape. Fixing the camera position
  made it worse. 33 of 2,446 samples flagged not ok (f more than 15% off the
  shot median, or floor reprojection over 10 px).
- The 1 m mesh above the back glass is barely visible on this broadcast; the
  side-fence doors are not modelled.

### Item 3, contacts: what I saw on dev shots 30, 32 and 80 (no metric)

Rule changes made from these sheets, each recorded beside its constant:
- Floor bounces of a ball moving away from the camera show no down-to-up
  flip in the image (the ball already moves up the image): added the
  "upward kick" test (image vy drops by 2 px/frame or more). Shot 30.
- A wrist reach of 0.45 box heights called floor bounces beside a standing
  player "racket" (shot 30, frames 8554, 8807): now 0.35, and never for a
  ball at the player's feet.
- Far players' wrist keypoints are unreliable (a smashing player's "wrists"
  at hip height, shot 32, frames 9538, 9582), so far racket hits came out as
  "other": added a box test for far players only (within half a box height,
  upper half). Restricted to far players because, for near players, it called
  balls off the side glass "racket" (shot 80, 24641, 24646).
- Slow balls near the far glass doubled their image speed by noise (shot 80,
  24735-24744): the speed-jump test now needs 6 px/frame on the faster side.
- Gravity alone turns a slow lob's image path by 40 degrees over the window:
  a small downward velocity change (under 3 px/frame) is no longer a contact.

What still looks wrong (by eye):
- Many "other" candidates are real contacts that no rule claims: side-glass
  contacts with no x reversal in the image (shot 32, 9658), hits where the
  player is outside the crop of the box test, lobs leaving the frame.
- Rally-to-rally gaps: the ball is often lost right at the hit (item 1), so
  the hit becomes a candidate 2-3 frames off, or none.
- Near back glass versus floor: by position alone they cannot be told apart
  on this camera (both give an upward kick); floor calls within 6 m of the
  near back wall carry the note "could be the near back glass".
- Probability: every candidate has p = 0.5 until the learned step is trained
  on Thursday's reviewed dev rallies (scripts/after_review.py).

### Item 4, rally logs: what I saw (no metric)

- First version: the rules ended most rallies after 2 contacts (a noisy
  contact read as point-ending), which would have cut every later contact
  out of the log and the review. Now an ending is overruled when a racket
  contact follows it; the outcome abstains and keeps the rules' leaning.
- First version: serve checks made confident "fault" calls (below_waist
  "no" at p 0.0) on serves whose own detection is a coin flip. Now every
  call's confidence is multiplied by its event's p. Before the review every
  call abstains (43 serves, 251 in/out calls, every outcome), with the
  leaning kept in p and in the evidence.
- A "serve" is found in 43 of 46 shots: the rule (first racket contact by a
  player behind their service line) also fires on back-court groundstrokes
  when a shot joins a rally under way.
- Speed (Apple M4): the events stages add about 0.4 ms per frame; end to end
  over the timed stages is 4.2 fps, dominated by pose (8 fps, CPU) and
  player detection (11.7 fps, MPS). Table: docs/results/speed.md.

### Item 5, review page: what was checked (and what was not)

- `scripts/build_review.py` ran end to end: plan (44 pool shots: 20 eval,
  24 dev; 38 of them have pipeline output), proposals, 273 thumbnails, 44
  clips at 720p, contact crops, 100 Part 3 frames. ffprobe's frame times
  match the page's mapping (frame = round(mediaTime x 30000/1001) + clip
  start) on all 44 clips, within a quarter frame.
- The server was started in dry-run mode on the real data: page, script,
  state (437 KB), byte-range video requests (206), a refused `../` path, and
  one answer saved to a temporary folder (nothing written under labels/).
- The page's logic ran in node against a fake DOM (tests/js/review_flow.js):
  a whole review by key presses, checking every answer posted. What that
  cannot check: layout, real video seeking and requestVideoFrameCallback
  timing in Chrome, clicks landing on the right pixel. Those are the manual
  checks below.

### Item 6, identity and scouting: what I saw (no metric)

- Torso colours fall into two clean clusters across the 46 live shots: a dark
  kit (CIELAB L* about 49, team_A) and a white kit (L* about 165, team_B),
  with a median scatter of 10. In the montage every shot's near and far
  pairs split dark/white as expected; the naming confidence (uncalibrated)
  is about 1.0 everywhere.
- Partners are named by side (team_X_left / _right, from the player's own
  view); whether partners really keep their sides was not checked.
- Each named player has about 600 s of tracked live play inside the rally
  spans; distance covered 78 to 94 m/min. Every metric is capped at
  "indicative" (identity unchecked); outcome counts are empty because every
  rally outcome abstains before the review.
