# Padel AI referee and scouting: case study

Technical case study for a Technical AI Engineer role. Build a computer-vision system that watches padel broadcast footage and produces:

- **Track A, AI referee:** officiating calls, each with a calibrated confidence, an abstain option and visual evidence.
- **Track B, AI scouting:** per-player metrics, each flagged for how far it can be trusted.

Deadline: end of day 10 Dec 2026. Target: finish on 9 Dec.

The graders score judgement and honest measurement, not completeness. A convincing minimum with a clear gap analysis beats a sprawling demo that only works on one clip. If something does not work, show it not working.

## Deliverables

1. **Live page:** public, no login. Pick or upload a clip and see the overlay, the JSON event log and the scouting panel. Precomputed results are allowed if the page says so.
2. **This repo:** code; a README that takes a stranger from clone to running in under 10 minutes; the hand-labelled eval set and the script that scores against it; weights or a documented download step; LIMITATIONS.md.
3. **Deck:** a 10 to 15 slide PDF on the method, numbers and failure modes.

## Primary footage

Premier Padel Rotterdam 2026, women's final highlights (beIN SPORTS USA, 15:29): https://www.youtube.com/watch?v=MO6ZyevAtdU

It is a broadcast highlights package, with camera cuts, slow-motion replays, score and sponsor graphics, and crowd shots. Shot-boundary detection and a live-play filter must run before anything else.

## Pipeline, in order

1. **Shots:** TransNetV2 finds the cuts. Then classify each shot as live play, replay, graphic or crowd. Only live-play shots go further.
2. **Court:** a homography from the image to the 2D court model, fitted again for every shot. Never reuse one across a cut.
3. **Players:** RF-DETR (person class) with ByteTrack from `supervision`, plus a 4-player court constraint: side of the net, then a left or right slot. RTMPose gives the keypoints. The foot point is the midpoint of the ankles, or the box's bottom centre if pose fails.
4. **Ball:** TrackNetV3 + InpaintNet, with the background median computed per shot, fine-tuned on PadelTracker100 plus our own frames. WASB with its tennis weights is the baseline to beat.
5. **Events:** bounce candidates from the trajectory, then in/out, double bounce, serve legality and score. Every call carries a confidence and can abstain.
6. **Outputs:** a JSON event log per rally (timestamps, event types, court coordinates, confidences and the evidence frame), an overlay video and the scouting metrics.

The model choices and the reasons for them are in `docs/` ("Padel CV: model picks for ball and player tracking").

## Hard rules

- Do not use Ultralytics or any YOLO model. This is a project decision.
- Before using any model, dataset, video or substantial block of code, add it to SOURCES.md with its link and licence. Commercial sports-analytics APIs are not allowed.
- The held-out eval rallies in `labels/eval/` are never used for training, fine-tuning, threshold tuning or confidence calibration. Use `labels/dev/` for those.
- Never commit raw video, extracted frames or weights. Keep them under `data/` and `weights/` (both gitignored) and provide a download script.
- Commit small and often, with clear messages. Commit history is part of the grade.
- Any output that depends on an assumption, such as ball height from a single view, must say so in a code comment and in LIMITATIONS.md.
- Record every known failure in LIMITATIONS.md on the day it is found.
- Every line must be explainable in a code review, so prefer simple, readable code over clever code.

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

Still to check before use: TransNetV2, supervision, RTMPose and rtmlib.

## Layout

```
CLAUDE.md  README.md  SOURCES.md  LIMITATIONS.md
docs/             research notes and a decisions log for the deck
configs/          YAML configs per pipeline stage
labels/dev/       labelled rallies for tuning and calibration (committed)
labels/eval/      held-out labelled rallies (committed, never trained on)
src/padel/
  shots/          shot boundaries and the live-play classifier
  court/          court model, keypoints, homography
  players/        detection, tracking, court constraint, pose
  ball/           TrackNetV3 wrapper, trajectory clean-up, bounce candidates
  events/         rules: in/out, double bounce, serve, score
  scouting/       per-player metrics
  io/             video reading and the JSON event-log schema
scripts/          CLI entry points: download, run pipeline, score eval
third_party/      git submodules pinned to a commit (TrackNetV3, WASB-SBDT)
tests/            tests for pure logic: rules, homography maths, scoring
demo/             the static live page
data/  weights/   gitignored
```

## Conventions

- Python 3.10 and PyTorch. Use type hints. Keep modules small, and give each stage a CLI entry point in `scripts/`.
- Frame indices are 0-based at the source video's native fps. Store timestamps in seconds as well.
- Pixel coordinates are always in the original video resolution, never the model's input size.
- Fix random seeds. Record model names, versions and weight hashes in every output JSON.
- Code must run on CPU for short smoke tests (10 to 50 frames). Heavy runs go on a GPU, either Colab or Kaggle (still to be decided).
