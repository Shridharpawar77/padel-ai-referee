# Day 2 report, session C2 (events pipeline and the review page)

Wednesday 2 Dec 2026, from 08:55 (UTC+4). Plan: `~/padel-overnight/overnight-C2.md`.
Decisions with reasons: `docs/decisions.md` (section "2026-12-02, session C2").
Failures and assumptions: `LIMITATIONS.md` (entries dated 2026-12-02).

No labels existed today, so **nothing below is an accuracy number**. Every
"what I saw" is my own look at dev shots, for development only.

## Status

| # | Item | Status | Main outputs |
| --- | --- | --- | --- |
| 0 | Small fixes from last night | done | CLAUDE.md edits, `ball/scoring.py` docstring |
| 1 | Ball tracks from the candidates | done | `data/derived/events/ball_tracks/wasb_tennis/` (46 shots), `data/qa/events/ball_track_*` |
| 2 | Camera model and the court's walls | done | `data/derived/events/camera/` (46 shots), `camera_summary.csv`, `data/qa/events/camera_montage.jpg` |
| 3 | Contacts: detection, type and surface | done | `data/derived/events/contacts/` (46 shots, 1,473 candidates), `data/qa/events/contacts_shot_*` |
| 4 | Rally logs and calls | done | `data/derived/events/rallies/` (46 logs), `scripts/after_review.py` (tested end to end), `docs/results/speed.md` |
| 5 | The review page for Thursday | done; logic tested in node with a fake DOM, **not yet opened in Chrome** | `review/`, `scripts/review_server.py`, `scripts/build_review.py`, `data/review/` |
| 6 | Player identity for scouting | done | `data/derived/events/identities.json`, `scouting.json`, `data/qa/events/identities_montage.jpg` |
| 7 | Report and finish | done | this file |

Tests: 298 passing (`~/.venvs/padel-cv/bin/python -m pytest -q`), 56 of them
new today, including an end-to-end run of `after_review.py` on a synthetic
clip and a key-by-key run of the review page in node.

The new pipeline, in order (each a script, each reads the one before):

```
scripts/build_ball_tracks.py   top-3 peaks -> one ball track per shot (Viterbi)
scripts/build_cameras.py       homography -> pinhole camera per court sample, wall QA
scripts/detect_contacts.py     track -> contact candidates, features, rule types, p
scripts/build_rallies.py       contacts -> one validated rally log per live shot
scripts/build_identities.py    torso colour -> team_A/B, side -> left/right
scripts/build_scouting.py      B's metrics per named player
scripts/speed_report.py        docs/results/speed.md
scripts/build_review.py        plan, proposals and media for the review page
scripts/review_server.py       the review page (http://localhost:8001)
scripts/after_review.py        dev-only training and calibration, new logs, dev scores
```

## What I saw on dev shots (in words, no accuracy)

**Ball tracks** (dev shots 30, 32, 80; `ball_track_disagree_shot_*.jpg`):
where the track and the raw rank 1 disagree, rank 1 usually sits on a
racket, a head or a logo (scores 0.18 to 0.51) and the track is on a ball,
which is the point of the Viterbi. The track loses the ball around racket
hits, where it is blurred or hidden, and the straight-line gap filling then
cuts the corner of the true path. Lowering the "no ball" bar from 0.2 to
0.15 (chosen on dev by two unlabelled proxies, decisions.md) halved the
strong rank-1 peaks the track left out.

**Camera** (`camera/shot_012.jpg`, `camera_montage.jpg`): on shot 12 at full
resolution the projected net top sits on the white net tape, the near back
glass top on its dark top rail (501 against 505 px), the far glass top
within about 4 px and the corner edges on the posts, so the focal length
(about 2,730 px) is right there. All 46 main-camera shots agree on the
camera: f 2,700 to 2,760 px, at about (4.9, -17.5, 8.2) m: centred, 17.5 m
behind the near baseline, 8.2 m up. The closed form alone was 25 px off the
homography; a least-squares refinement brought it to 4 to 5 px.

**Contacts** (`contacts_shot_030_0.jpg`, `contacts_shot_032_*.jpg`,
`contacts_shot_080_*.jpg`): the candidates find most visible direction
changes; the types are rough. I changed five rules from these sheets (each
reason is beside its constant): an upward-kick test for bounces of balls
moving away from the camera, a tighter wrist reach, a box test for far
players only, a minimum speed for the speed-jump test, and a gravity bound.
About a third of candidates end up "other".

**Rally logs**: every live shot is one rally. Before calibration every call
abstains (43 serves and their checks, 251 in/out calls, every outcome),
each keeping its leaning in `p` and the evidence. That is by design: a
contact's p is 0.5 until the learned step is trained on reviewed dev
rallies, and a call is no more certain than its event.

**Identity**: torso colours form two clean clusters (dark kit, L* about 49;
white kit, L* about 165) and every shot's pairs split dark/white in the
montage. About 600 s of tracked live play per named player.

## Speed (Apple M4, 16 GB; `docs/results/speed.md`)

| Stage | Device | FPS |
| --- | --- | --- |
| Players: RF-DETR Small + ByteTrack | MPS | 11.7 |
| Players: court filter, slots, RTMPose-m | CPU (ONNX Runtime) | 8.0 |
| Ball: WASB (tennis weights) | MPS | 34.5 |
| Ball track (new) | CPU | about 83,000 |
| Camera from homography (new) | CPU | about 14,000 |
| Contacts (new) | CPU | about 10,000 |
| Rally logs and calls (new) | CPU | about 8,500 |
| Shots, court fit | | not timed by session A |

End to end over the timed stages: **4.2 fps** (240 ms per frame), dominated
by pose and player detection; today's stages add about 0.4 ms per frame.

## QA files to look at first

1. `data/qa/events/camera/shot_012.jpg`, then `camera_montage.jpg`: the
   projected net top, glass (cyan) and mesh (magenta). The real test of the
   camera.
2. `data/qa/events/contacts_shot_032_0.jpg` and `contacts_shot_080_0.jpg`:
   crops before, at and after each contact candidate, with the type guess.
3. `data/qa/events/contacts_shot_030.mp4`: contacts marked on the video.
4. `data/qa/events/ball_track_shot_080.mp4` (green detected, yellow rings
   interpolated, red cross rank 1) and `ball_track_disagree_shot_080.jpg`.
5. `data/qa/events/identities_montage.jpg`: one crop per named player per shot.
6. `data/derived/events/rallies/shot_030.json`: what a rally log looks like now.

## Failure types seen (dev shots, by eye)

| Failure | Example (dev) | Effect |
| --- | --- | --- |
| Two balls in view; the track follows one | shot 30, frames 8728-8730 | contacts of the other ball missed or confused |
| Ball lost at the racket; interpolation cuts the corner | shot 32, frames 9228, 9295, 9805 | hits found 2-3 frames off, or not at all |
| A real ball seen strongly in one frame is dropped | shot 80, frame 24879 (score 0.57) | short gaps in the track |
| Camera wrong when the view changes inside a shot | shot 30 from frame 9071; shot 25 frame 7669 | net top 20-30 px low; 33 of 2,446 samples flagged and skipped |
| Floor bounce called racket beside a standing player (fixed by the tighter reach) | shot 30, frames 8554, 8807 | |
| Far racket hits called "other" (wrists at hip height in a smash; fixed by the far box test) | shot 32, frames 9538, 9582 | |
| Balls off the side glass beside a waiting player called racket (fixed: box test far only) | shot 80, frames 24641, 24646 | |
| Spurious candidates on a slow ball near the far glass (fixed: speed floor) | shot 80, frames 24735-24744 | |
| Side-glass contact with no x reversal in the image typed "other" | shot 32, frame 9658 | wall contacts missed |
| Near back glass and floor indistinguishable from this camera | any near-half bounce within 6 m of the near wall | floor calls there carry a note |
| Rules ended rallies after 2 contacts on a noisy contact (fixed: overruled when play goes on) | shot 2 (first version: 483-490) | |
| Serve rule fires on back-court groundstrokes | 43 of 46 shots get a "serve" | wrong serve proposals; the review's S key fixes them |

## Decisions (details and reasons in `docs/decisions.md`)

- Ball model `wasb_tennis`, chosen without labels (speed and session A's
  impression); `configs/ball.yaml`.
- One ball step limit per shot from the near-baseline scale (35 m/s, +25%).
- Camera: closed form then least squares; a fixed camera position was tried
  and dropped; samples off by more than 15% in f are skipped for 3D answers.
- Walls follow FIP Variant 1 (the FIP PDF's text extracted with pypdf from a
  scratch folder).
- Contact types by rules; a learned P(real contact) step trained only by
  `after_review.py` on dev; 0.5 until then.
- Calls are conditioned on their event (confidence times the event's p); a
  point ending followed by another racket hit is overruled.
- Rally logs in `data/derived/events/rallies/`; `score_eval.py` now reads there.
- Review plan by a seeded rule from the shot list only; crops at plus and
  minus 2 frames; a rally enters the labels once its start is confirmed;
  `--dry-run` for trying the page; `build_review.py` refuses to rebuild
  proposals once answers exist.
- Teams by pair colour; every scouting metric capped at "indicative".

## Thursday: how to run the review, step by step

1. **Check the repo** (from `~/Computer_vision_test`):
   ```
   git log --oneline | head -3
   ~/.venvs/padel-cv/bin/python -m pytest -q
   ```
2. **Rebuild the proposals and media** (re-runs the events stages, re-cuts
   no clip that exists; 44 s on Wednesday):
   ```
   ~/.venvs/padel-cv/bin/python scripts/build_review.py
   ```
   It refuses to run once `data/review/answers.json` exists (the review has
   started); `--force` only to start over.
3. **Start the page** and open **http://localhost:8001** in Chrome:
   ```
   ~/.venvs/padel-cv/bin/python scripts/review_server.py
   ```
4. **Part 1, shots (about 5 minutes):** `Y` if the pre-label is right, else
   `L` live, `R` replay, `C` close-up, `G` graphic, `O` other; `X` adds a
   missed cut, `M` marks a false cut, arrows go back and forth.
5. **Part 2, rallies (about 45 minutes)**, click the "Part 2" tab. Per rally:
   - **Contacts:** `Y` guess right, or the right type (`F G M R P N O`), or `X`
     not a contact; floor contacts then ask `I` in, `U` unclear, `K` out.
     `Backspace` undoes, `Z` skips a rally that is not a live point.
   - **Misses:** the clip plays at half speed (`Space`), arrows step one
     frame (`Shift` for 10). Pause on a missed contact, `A`, click the ball,
     then its type. `Enter` when none are left.
   - **Serve:** the page goes to the proposed hit; move it with the arrows if
     needed, click the ball if the yellow ring is not on it, then answer the
     four checks with `Y`, `N` or `U` (nothing is pre-filled). `S` if no serve
     is visible (then confirm the first live frame with `Enter`).
   - **End:** put the frame on the contact that ends the point (`C` toggles
     "cut away before the end"), `Enter`.
   - **Winner:** `N` near, `F` far, `U` unclear; **reason:** `1`-`8` or `U`.
6. **Part 3 (optional, about 5 minutes):** `Y` ring on the ball, `N` not on
   it, `V` visible elsewhere (then click it), `H` no ball visible.
7. Stop the server (`Ctrl+C`; every answer is already saved). Commit the labels:
   ```
   git add labels/shots_rotterdam.json labels/dev/rallies.json labels/eval/rallies.json labels/eval/ball_review.json
   git commit -m "Add the reviewed shot and rally labels (model-assisted)"
   ```
8. **Fit on dev and score dev:**
   ```
   ~/.venvs/padel-cv/bin/python scripts/after_review.py
   ```
   It trains the shot classifier on dev shots, fits `configs/calibration.yaml`
   on dev rallies, rewrites every rally log, and writes
   `docs/results/eval_dev.md`. It never opens `labels/eval/`.
9. **Freeze, then score eval once:** commit the code and calibration, then
   ```
   ~/.venvs/padel-cv/bin/python scripts/score_eval.py --split eval --write-md
   ```

### Manual check list (in Chrome before Thursday, about 10 minutes)

Run the page with `--dry-run` so nothing lands in `labels/`:
`~/.venvs/padel-cv/bin/python scripts/review_server.py --dry-run`

1. Part 1: the three thumbnails load; `Y` moves to the next shot and the top
   right says "saved"; reload the page: it resumes at the next unanswered shot.
2. Part 2: the crops load with a yellow ring; `F` asks for `I`/`U`/`K`.
3. The clip plays at half speed with `Space`; the arrows change the frame
   readout by exactly 1 and the picture changes.
4. Frame accuracy: note a contact's frame in the contacts step (it is in the
   caption), then in the misses step move to that frame with the arrows and
   compare the picture with its middle crop, opened in a second tab at
   http://localhost:8001/media/crops/shot_NNN/cXXX_1.jpg: the same moment.
5. `A`, then click the ball: the ring lands where you clicked (Retina scaling).
6. Serve, end, winner and reason; after the reason the next rally loads.
7. Stop the server in the middle of a rally and start it again: the page
   resumes at the same step.
8. Part 3: the green ring is drawn where the tracked ball is.
9. If anything fails, the red banner shows the problem; `data/review/` keeps
   every answer.

## What Thursday should fix first

1. **Open the page in Chrome first** (the check list above). It has never
   run in a real browser: seeking, the frame readout and click positions are
   tested only in node with a fake DOM.
2. **After the review, run `after_review.py` before anything else**, and
   read the dev contact recall and precision in `docs/results/eval_dev.md`:
   contacts feed every call.
3. **Ball loss at the hit** is the failure I expect to cost the most (hits
   found off by frames or not at all). The added misses will show how often.
4. **The serve rule** (fires on back-court groundstrokes): with reviewed
   serves, a better rule (or a learned one on dev) can use the pre-serve
   bounce and the server's stillness.
5. **Run the ball bake-off** when its labels exist; the model choice is
   unmeasured.
6. README.md is still empty (deliverable 2).
