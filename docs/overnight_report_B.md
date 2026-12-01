# Overnight report, session B (labelling tools, rules, scoring, demo)

Branch `overnight-b`, worktree `~/Computer_vision_test-B`. Started 2026-12-02 00:12 (UTC+4).

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 1 | Label formats and guide | done | `labels/SCHEMA.md`, `labels/GUIDE.md`, `src/padel/io/labels.py`, `tests/test_labels.py` |
| 2 | Ball scoring and bake-off report | done (synthetic data only) | `scripts/eval_ball.py`, `scripts/bakeoff_report.py`, `src/padel/evaluation/` |
| 3 | `label_ball.py` | done (window loop untested) | `scripts/label_ball.py`, `src/padel/labelling/` |
| 4 | Shot labelling, boundary scoring, shot classifier | done (classifier on synthetic data; tool smoke-tested on A's real shots.json) | `scripts/label_shots.py`, `scripts/score_shots.py`, `scripts/train_shot_classifier.py` |
| 5 | `label_rally.py` | done (window loop untested) | `scripts/label_rally.py`, `src/padel/labelling/rally.py` |
| 6 | `label_court.py` | not started | |
| 7 | Rules engine | not started | |
| 8 | Event log and eval scorer | not started | |
| 9 | Scouting metrics | not started | |
| 10 | Demo page scaffold | not started | |
| 11 | Report and finish | not started | |

## Decisions

- **Rally `end_frame` is exclusive,** like every other `end_frame` in the data
  contract: pressing `e` on the frame of the point-ending contact stores that
  frame + 1.
- **`missed_cuts` is a count, not a flag.** One shot can hide more than one
  missed cut; a boolean would undercount misses and overstate boundary recall.
- **Unfinished rallies are saved** with `end_frame`, `point_won_by` and
  `end_reason` set to null, so autosave never loses contacts. The scorer skips
  them and says how many it skipped.
- **A contact may have no pixel position** when it certainly happened but the
  ball is hidden. Dropping it would make bounce recall look better than it is.
- **Contacts are only labelled inside `[start_frame, end_frame)`.** The
  server's pre-serve bounce comes before the serve hit, so it is judged by the
  `bounce_behind_line` check, not stored as a contact.
- **`in_out` means inside the 10 m × 20 m court.** Whether a serve lands in the
  service box is its own check (`lands_in_box`), so one field never means two
  things.
- **End reasons** were made specific enough for the scouting outcomes
  (winner or error by the last hitter): `double_bounce`, `mesh_dead` and
  `out_of_court` are the hitter's winners; `wall_first` and `net` are the
  hitter's errors; `double_fault` is the server's error.
