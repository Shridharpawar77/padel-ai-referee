# Overnight report, session A (perception)

Night of 1 to 2 Dec 2026, 00:07 to 04:00 (UTC+4). Plan: `~/padel-overnight/overnight-A.md`.
Decisions with reasons: `docs/decisions.md`. Failures and assumptions: `LIMITATIONS.md`.

## Status

| Item | Status | Outputs | Minutes |
| --- | --- | --- | --- |
| 0. Housekeeping and shared foundations | done | `padel.io.video`, `padel.io.meta`, `configs/court.yaml`, `split_for_span`, pins | 10 |
| 1. Shot boundaries | done | `data/derived/shots.json` (91 shots), `shot_sheets/`, `frame_diffs.npy`, `shot_transition_probs.npy` | 20 |
| 2. Shot features, pre-labels, bake-off stretches | done | `shot_features.npz`, `shot_prelabels.json`, `bakeoff_stretches.json`, `data/qa/bakeoff_stretches.jpg` | 10 |
| 3a. Ball candidates on the 5 stretch shots | done | `data/derived/ball/{wasb_tennis,tracknetv3}/` | 10 + runs |
| 3b. Ball candidates on all live shots | done | same folders, 50 shots each | WASB 12, TrackNetV3 74 (runs) |
| 4. Court homography | done | `data/derived/court/` (50 shots), `summary.csv`, `data/qa/court_montage.jpg`, click frames | 15 + 3 run |
| 5. Players | done | `data/derived/players/` (50 shots), `summary.json`, QA clips | 20 + 37 + 54 (runs) |
| 6. Report and finish | done | this file | 25 |

No jobs are running. Every contract file for the 50 candidate live shots was checked against the format (frames inside the shot, rank 1 to 3, score >= 0.05, H 3x3, slots, 17 keypoints): no problems. Re-running `python scripts/run_perception_queue.py`
only redoes missing work.

## Numbers

- **Shots:** 91 (TransNetV2 plus a frame-difference spike rule; TransNetV2 alone
  gave 70). 50 in dev blocks, 34 in eval, 7 straddle a block edge. Shortest
  0.07 s, longest 37.3 s.
- **Candidate live shots** (pre-label live or p_live >= 0.3): 50 shots,
  25,652 frames (25 dev, 18 eval, 7 straddle). By eye, 46 are main-camera
  play; the other 4 are the intro, a 2-frame transition, a stats graphic and
  the trophy ceremony.
- **Bake-off stretches:** 5, chosen by rule before any ball model ran. Main s1
  (shot 12, frames 2365-2484, block 0), s2 (shot 25, 7499-7618, block 2), s3
  (shot 79, 23971-24090, block 6); backups s4 (shot 53, block 4) and s5 (shot 2,
  block 0). All 5 checked by eye as live main-camera play; none replaced.
- **Homography:** 46 of 50 candidate shots ok by eye; the same 46 have 2,446
  of 2,447 samples under 4 px (sample-level ok rate 99.96%). Median per-shot
  line error 0.36 px, worst 0.43 px. This error is a self-check against a
  line mask, not ground truth (LIMITATIONS.md): the true error needs the eval
  clicks. The court corners drift a median 29 px within a shot (up to 112 px),
  so refitting every 10 frames matters.
- **Ball FPS** (end to end per shot: decode, resize, median, model, peaks;
  batch 1; Apple M4, 16 GB, MPS after a 10-frame check against the CPU):
  - WASB (tennis): 44.4 fps on the stretch shots, 34.5 fps over all 50 live shots.
  - TrackNetV3 (TrackNet only): 5.0 fps on the stretch shots (partly measured
    while my court tests also used the CPU), 5.6 fps over all 50 live shots (the queue runner hit its 2-hour limit at 34 of 45 shots and was resumed; docs/decisions.md).
- **Players:** RF-DETR Small + ByteTrack at 11.65 fps (MPS); court filter,
  slots and RTMPose-m at 8.0 fps (CPU, ONNX Runtime). Of the 46 court-ok shots,
  35 keep exactly 4 tracks, 9 keep 5, 1 keeps 6, 1 keeps 9. Frame-weighted, 95.9%
  of frames have all 4 players. 34 slot-conflict frames in total, all in shot 50.
  Raw tracking had a median of 10.5 track ids per shot (players, umpire, ball
  kids, reflections) before the court filter.
- **ID switches seen in QA** (from the ids holding each slot, checked on
  6-frame sheets of each clip, not frame by frame): shot 2: 0; shot 20: 1 (far
  left #3 becomes #5) plus a 1-frame spurious id; shot 37: 1 (a player re-enters
  from outside the court with a new id); shot 50: every track restarts at a
  missed same-camera dissolve (frame 15171), and one far player briefly takes
  the wrong slot while alone on that side.
- **Tests:** 68 passing (`python -m pytest -q`).

## QA files to look at first

1. `data/qa/shots_overview.jpg`: every shot with its pre-label and p_live.
2. `data/qa/court_montage.jpg`, then `data/qa/court/shot_014.jpg`: projected court lines.
3. `data/qa/ball_s1_crops.jpg` and `ball_s3_crops.jpg`: 160 px crops around each
   model's rank-1 candidate (WASB green, TrackNetV3 red). Videos: `data/qa/ball_s1.mp4`, `ball_s3.mp4`.
4. `data/qa/players_shot_002.mp4` (a clean shot) and `players_court_shot_002.png`
   (foot points on the court plane for that rally).
5. `data/qa/players_shot_037.mp4` (player leaves through the side door) and
   `players_shot_050.mp4` (missed dissolve; tracks restart).
6. `data/qa/cuts_small_spikes.jpg`, `cuts_big_spikes.jpg`, `cuts_check2.jpg`,
   `cut_15171.jpg`: the frame pairs behind the cut-rule decision.

## Ball QA (item 3), what I saw, no metric

Looked at 160 px crops around each model's rank-1 candidate, every 10th frame
of stretches s1 and s3, and the two 720p videos. In s1 (rally in the far court)
the ball is clearly visible in about half the sampled frames, and there both
models' rank-1 lands on it: WASB with scores of 0.8 to 0.9, TrackNetV3 on the
same ball with only 0.1 to 0.7. Where the ball is blurred, near the net or
hidden, TrackNetV3's rank-1 tends to sit on the white net tape, and WASB's
(with low scores, 0.05 to 0.3) on a player's head or feet. s3 (play near the
camera, ball close to the players) is harder for both: fewer frames with an
obvious ball, lower scores, and more candidates on players, the net tape and
the crowd. Both agree on a probable lob against the crowd at frame 24071. The
interlacing comb (the ball as two stripes) is visible on fast balls; both
models still fire on it. My impression is that WASB's score separates ball
from non-ball better than TrackNetV3's, but that is an impression from about
24 frames, not a result: the hand labels decide.

## Failures, and what I tried

- **TransNetV2 missed cuts** (same-camera jump cuts between points; several
  cuts into close-ups scored 0.18 to 0.50). Added a frame-difference spike rule
  after checking 27 candidate frame pairs by eye; 16 of the 17 spike-only cuts I
  checked are real. Thresholds were set looking at frames from dev and eval
  blocks before any labels existed, so eval cut scores are not fully blind.
- **A same-camera dissolve is still missed** (shot 50, frame 15171); found from
  the player QA. Not fixed: re-cutting renumbers shots and invalidates tonight's
  per-shot outputs. Decide before labelling shots (Morning step 2). A
  track-restart check over all 50 candidate shots (`scripts/qa_track_restarts.py`)
  flags only this one frame, so it looks isolated (not exhaustive).
- **TensorFlow for TransNetV2:** a dry-run install was still resolving after 12
  minutes; used the PyTorch port with converted official weights instead (one try).
- **First court-fit design failed:** the convex hull of all bright-blue pixels
  caught ad boards and the floor outside the glass. Second design (the lit near
  half's 4 corners, a dev-frame reference, robust refinement) works on all 46
  main-camera shots. During development a wrong fit scored 2.0 px, so fits are
  chosen by a stricter cost and all shots were checked by eye.
- **supervision has no ByteTrack any more** (crash on the first run). Moved to
  Roboflow's `trackers`; 2.7.1 conflicted with rfdetr's pyDeprecate pin, so 2.6.1
  (same API, clean `pip check`), and the run was restarted so every shot uses it.
- **Players who leave the court through the side doors are dropped** by the
  play-area filter (shot 37). Not fixed tonight (LIMITATIONS.md has a proposal).
- **My mistake:** item 0 overwrote the earlier session's `src/padel/io/video.py`
  and dropped `cut_clip_lossless`, `frame_md5s` and `read_frames`. Found at 01:06
  and restored (commit 7c34596). No other file lost code.
- **A stalled TrackNetV3 job** (batch 16, from the previous session) was
  holding memory at start-up; killed.

## Decisions (details in docs/decisions.md)

- TransNetV2 through the transnetv2-pytorch port (official weights, converted), on CPU.
- A second cut rule (frame-difference spikes); each shot records `cut_rule`.
- Main camera = cosine >= 0.80 to the main CLIP cluster's centre (k-means split it in two).
- Ball runs process whole shots, so the stretch frames get the same context as the full run.
- TrackNetV3's median per shot, from resized frames (memory); no InpaintNet tonight.
- Court fit from the lit near half plus a dev-frame reference, not a Hough line-assignment search.
- Visual court verdicts override the computed ok flag (`configs/court_visual_verdicts.yaml`).
- ByteTrack from `trackers` 2.6.1; activation thresholds 0.5 (far players score 0.74-0.80).
- RTMPose gets RGB (its pipeline says `to_rgb`; rtmlib does not convert).
- 6 eval-split frames saved for clicking, to measure homography error.
- Per-shot files are zero-padded (`shot_002.csv`); the contract says `shot_<id>`.
  Session B's readers accept both.

## Things to know

- **Untracked files from the previous session** remain as they were:
  `scripts/run_ball_bakeoff.py`, `scripts/score_ball_bakeoff.py`,
  `docs/results/ball_bakeoff.md` (B's `bakeoff_report.py` overwrites the last),
  and `padel-overnight/` (a copy of the overnight files inside the repo).
- `configs/ball_bakeoff.yaml` (the old 3 hand-picked stretches) is marked
  superseded; label the stretches in `data/derived/bakeoff_stretches.json`.
- pip was added to the venv with `ensurepip` (it had none); new packages:
  open_clip_torch, scikit-learn, scenedetect, transnetv2-pytorch, ffmpeg-python,
  trackers 2.6.1 (with pyDeprecate 0.9.0). All pinned in requirements.txt.
- RTMPose weights: no licence is stated for them, and their training data
  includes research-only datasets; fine for this case study (SOURCES.md).
- After B merges, `src/padel/ball/scoring.py`'s docstring points at
  `padel.io.ball_labels`, which B's branch replaces with `padel.io.labels`.

## Morning: what I do first

1. Check the run finished and the tests pass:
   ```
   ls ~/padel-overnight/logs/
   cd ~/Computer_vision_test && ~/.venvs/padel-cv/bin/python -m pytest -q
   ```
2. **Decide on the shot cuts before labelling shots.** Look at
   `data/qa/shots_overview.jpg` and `data/qa/cut_15171.jpg`. If a missed
   dissolve like shot 50's is acceptable for now, keep `shots.json` as it is.
   Re-cutting later renumbers every shot.
3. Review and merge B (`git merge --no-edit overnight-b`), then follow B's
   steps: `label_shots.py`, `score_shots.py`, `train_shot_classifier.py`,
   `label_ball.py`, `bakeoff_report.py --threshold 0.5`.
4. Click court landmarks on the eval frames, to measure the homography's true error:
   ```
   ~/.venvs/padel-cv/bin/python scripts/label_court.py --purpose eval --frame 4492 7143 12618 18762 20221 26031
   ```
   Reference clicks on dev frames (`data/qa/court_ref_frames/`) are optional:
   the automatic fit did not need them.
5. Watch `data/qa/players_shot_037.mp4` and `players_shot_050.mp4`, and decide
   whether the side-door margin fix (LIMITATIONS.md) is worth doing before scouting.
6. Then label rallies (`label_rally.py`): 20 eval, 10 dev.
