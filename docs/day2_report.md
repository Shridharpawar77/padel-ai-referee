# Day 2 report, session C2 (events pipeline and the review page)

Wednesday 2 Dec 2026, from 08:55 (UTC+4). Plan: `~/padel-overnight/overnight-C2.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C2").
Failures and assumptions: `LIMITATIONS.md`.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Small fixes from last night | done | CLAUDE.md edits, `ball/scoring.py` docstring |
| 1 | Ball tracks from the candidates | done | `data/derived/events/ball_tracks/wasb_tennis/` (46 shots), `data/qa/events/ball_track_*` |
| 2 | Camera model and the court's walls | not started | |
| 3 | Contacts: detection, type and surface | not started | |
| 4 | Rally logs and calls | not started | |
| 5 | The review page for Thursday | not started | |
| 6 | Player identity for scouting | not started | |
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
