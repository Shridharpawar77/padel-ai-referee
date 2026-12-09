# Padel AI referee and scouting: case study

Technical case study for a Technical AI Engineer role. Build a computer-vision system that watches padel broadcast footage and produces:

- **Track A, AI referee:** officiating calls, each with a calibrated confidence, an abstain option and visual evidence.
- **Track B, AI scouting:** per-player metrics, each flagged for how far it can be trusted.

Deadline: end of day 10 Dec 2026. Target: submit on Saturday 5 Dec.

The graders score judgement and honest measurement, not completeness. A convincing minimum with a clear gap analysis beats a sprawling demo that only works on one clip. If something does not work, show it not working.

## Deliverables

1. **Live page:** public, no login. Pick or upload a clip and see the overlay, the JSON event log and the scouting panel. Precomputed results are allowed if the page says so.
2. **This repo:** code; a README that takes a stranger from clone to running in under 10 minutes; the hand-labelled eval set and the script that scores against it; weights or a documented download step; LIMITATIONS.md.
3. **Deck:** a 10 to 15 slide PDF on the method, numbers and failure modes.

## Primary footage

Premier Padel Rotterdam 2026, women's final highlights (beIN SPORTS USA, 15:29): https://www.youtube.com/watch?v=MO6ZyevAtdU

It is a broadcast highlights package, with camera cuts, slow-motion replays, score and sponsor graphics, and crowd shots. Shot-boundary detection and a live-play filter must run before anything else.

## Pipeline, in order

1. **Shots:** TransNetV2 (the transnetv2-pytorch port with converted official weights) plus a frame-difference spike rule finds the cuts. Then classify each shot as live play, replay, graphic or crowd. Only live-play shots go further.
2. **Court:** a homography from the image to the 2D court model, fitted again for every shot. Never reuse one across a cut.
3. **Players:** RF-DETR (person class) with ByteTrack from Roboflow's `trackers` package (2.6.1; `supervision` no longer ships ByteTrack), plus a 4-player court constraint: side of the net, then a left or right slot. RTMPose gives the keypoints. The foot point is the midpoint of the ankles, or the box's bottom centre if pose fails.
4. **Ball:** WASB with its tennis weights, chosen without a labelled bake-off (about 6 times faster than TrackNetV3 on this Mac, and cleaner in QA), and compared with TrackNetV3 on the reviewed eval ball frames after the freeze. A Viterbi pass picks one candidate per frame, and a 3D flight fit with drag fills gaps, rejects glass reflections and refines contacts.
5. **Events:** bounce candidates from the trajectory, then in/out, double bounce, serve legality and score. Every call carries a confidence and can abstain.
6. **Outputs:** a JSON event log per rally (timestamps, event types, court coordinates, confidences and the evidence frame), an overlay video and the scouting metrics.

The model choices and the reasons for them are in `docs/` ("Padel CV: model picks for ball and player tracking").

## Hard rules

- Do not use Ultralytics or any YOLO model. This is a project decision.
- Before using any model, dataset, video or substantial block of code, add it to SOURCES.md with its link and licence. Commercial sports-analytics APIs are not allowed.
- The held-out eval rallies in `docs/labels/eval/` are never used for training, fine-tuning, threshold tuning or confidence calibration. Use `docs/labels/dev/` for those.
- Never commit raw video, extracted frames or weights. Keep them under `data/` and `weights/` (both gitignored) and provide a download script.
- Commit small and often, with clear messages. Commit history is part of the grade.
- Any output that depends on an assumption, such as ball height from a single view, must say so in a code comment and in LIMITATIONS.md.
- Record every known failure in LIMITATIONS.md on the day it is found.
- Every line must be explainable in a code review, so prefer simple, readable code over clever code.
- The pipeline is frozen at the commit named in docs/results/eval.md. Nothing that changes its output on the Rotterdam video changes after it.

## Code style

Reviewers will pick any line and ask why, so readability beats cleverness.

- Write the simplest code that works for this project. Don't add speculative options, plugin systems, abstract base classes or factories.
- Prefer plain functions. Use a class only when it holds real state, such as a tracker.
- Keep functions short (about 40 lines at most), each doing one job, with names that say what they do.
- Give every public function a short docstring: what it does, plus inputs and outputs with units (pixels, metres, seconds, frames).
- Comment the why, not the what. That matters most for thresholds and padel rules: name the rule a check implements.
- Don't add try/except unless there is a specific error to recover from. Let other errors surface.
- Every threshold is a named constant, in `src/configs/` or at the top of its module. No magic numbers in the logic.
- Don't add a dependency for something a few lines of NumPy or OpenCV can do.
- Keep each change small: one module or feature at a time. Explain the plan in plain words before writing code.

## Court model

- Standard court: 20 m × 10 m, with the net across the middle.
- Court coordinates are in metres: x runs across the width (0 to 10) and y along the length (0 to 20). The net is at y = 10, and the origin is the near-left corner as seen from the main broadcast camera.
- Service lines are 6.95 m from the net. The centre service line splits each service area into two boxes.
- Walls are glass (ball stays live) or metal mesh (ball is dead). The surface of a wall contact depends on where on the wall it happens, not on a floor position.

## Licences already checked

- TrackNetV3: MIT
- WASB-SBDT: MIT
- TOTNet: MIT
- RF-DETR: Apache-2.0, for the code and the Nano to Large weights only (XL and 2XL use a different licence)
- PadelTracker100: CC BY 4.0
- RacketVision data: MIT, per its Hugging Face card
- TransNetV2: MIT
- supervision: MIT
- trackers (Roboflow): Apache-2.0
- rtmlib: Apache-2.0
- RTMPose: Apache-2.0 for the code. Check the licence of the specific weights file before use.

## Footage rights

The client who set the assignment supplied the Rotterdam clip, so it may be shown on the live page with overlays. Say on the page that it was supplied for this assignment. Any other footage still needs its own entry in SOURCES.md.

## PadelTracker100 notes

- Don't train on it for now. Its frames come from edited videos that the authors never published, and the YouTube sources are private (see docs/data_audit_padeltracker100.md). Most of its ball labels came from a detector, not from people, so it isn't ground truth either.
- It becomes usable only if the authors send the two edited videos. If they do:
  - drop the repeated frames left by its 25-to-30 fps conversion;
  - convert its flipped y-axis (`y_ours = 20 - y_theirs`, check x too) in one loader with a test;
  - remember that the men's pose file has left and right swapped.

## Dev/eval split

`src/configs/splits.yaml` cuts source time into 2-minute blocks that alternate between dev and eval, starting with dev at 0 s. So 0–120 s is dev, 120–240 s is eval, and so on. Every label of every kind follows this split. Shots and rallies that straddle a block edge are used for neither split.

## Git authorship

- Every commit and push is authored by the repo owner only. Never add "Co-Authored-By", "Generated with Claude Code" or any other AI attribution to commit messages, PR descriptions or code comments.

## Layout

Two folders at the root since session W: `src/` holds everything that runs, `docs/` everything to read or check.
`src/padel/paths.py` names every folder below; use it instead of building paths from a file's own place.

```
CLAUDE.md  README.md  SOURCES.md  LIMITATIONS.md  (and the tool configs: pyproject.toml, requirements*, Dockerfile)
src/
  padel/          the pipeline package
    shots/        shot boundaries and the live-play classifier
    court/        court model, keypoints, homography
    players/      detection, tracking, court constraint, pose
    ball/         TrackNetV3 wrapper, trajectory clean-up, bounce candidates
    events/       rules: in/out, double bounce, serve, score
    scouting/     per-player metrics
    io/           video reading and the JSON event-log schema
    paths.py      the repo's folders
  scripts/        CLI entry points: download, run pipeline, score eval
  configs/        YAML configs per pipeline stage
  demo/           the static live page
  upload/         the web app's own pages
  review/         the labelling review page
  deploy/         the app on Modal
  tests/          tests for pure logic: rules, homography maths, scoring
  third_party/    git submodules pinned to a commit (TrackNetV3, WASB-SBDT)
docs/             research notes, a decisions log for the deck, session reports, results
  labels/dev/     labelled rallies for tuning and calibration (committed)
  labels/eval/    held-out labelled rallies (committed, never trained on)
  outputs/        frozen rally logs: v1_0/ (the frozen pipeline), v1_1/, v1_3/, v1_4/
data/  weights/  dist/  logs/   gitignored, made on each computer
```

## Conventions

- Python 3.10 and PyTorch. Use type hints. Keep modules small, and give each stage a CLI entry point in `src/scripts/`.
- Frame indices are 0-based at the source video's native fps. Store timestamps in seconds as well.
- Pixel coordinates are always in the original video resolution, never the model's input size.
- Fix random seeds. Record model names, versions and weight hashes in every output JSON.
- Code must run on CPU for short smoke tests (10 to 50 frames). Inference runs locally on the Mac (Apple M4, MPS). Training, if needed, runs on Colab.
- Per-shot files are named with a zero-padded shot id, for example shot_002.csv.
