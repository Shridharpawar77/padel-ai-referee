# Padel AI referee and scouting

A computer-vision pipeline that watches padel broadcast footage (Premier
Padel Rotterdam 2026, women's final highlights) and produces officiating
calls that carry a confidence and can abstain, plus per-player scouting
metrics flagged for how far each can be trusted.

- **Live page:** LIVE_PAGE_URL (precomputed results played back over the clips)
- **Deck:** DECK_URL
- **What does not work, and why:** [LIMITATIONS.md](LIMITATIONS.md)

## 1. Set up (about 10 minutes)

You need macOS or Linux, Python 3.10, `ffmpeg` and `ffprobe` on the PATH,
and `node` (yt-dlp needs it to download from YouTube). Everything was run on
an Apple M4 (16 GB); a CPU is enough for the tests and the scorer.

```bash
git clone https://github.com/Shridharpawar77/padel-ai-referee.git
cd padel-ai-referee
git submodule update --init            # third_party/TrackNetV3 and third_party/WASB-SBDT, pinned
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt     # also installs src/padel in editable mode
```

`requirements.txt` pins every version that was used (uv resolved them;
`uv pip install -r requirements.txt` works too).

**Download the video and the weights in one step**, each checked:

```bash
.venv/bin/python scripts/download.py            # fetch what is missing, then check everything
.venv/bin/python scripts/download.py --check    # check only, no network
```

| What | Where | Check |
| --- | --- | --- |
| Rotterdam video, https://www.youtube.com/watch?v=MO6ZyevAtdU | `data/raw/MO6ZyevAtdU.mp4` | yt-dlp format `270+140-7` (1080p H.264 and the original AAC audio); **27,835 frames at 30000/1001 fps**, 1920x1080. Every frame number in the labels depends on this exact file. Our file's SHA-256 is `fc0f271f81ca33aee7f40e456c71e4450649906c354b1dee453a3ce522efb539`; YouTube may re-mux it differently, so only the frame count and rate must match. |
| WASB, tennis weights | `weights/wasb/wasb_tennis_best.pth.tar` | `9d391239ab10c733f8e5bfadf16ab72838e7a8ebc88e8ae2038501c03d42b4bb` |
| TrackNetV3 (compared, not in the pipeline) | `weights/tracknetv3/TrackNet_best.pt`, `InpaintNet_best.pt` | `df867641…b1a`, `5749b66b…688c` |
| RF-DETR Small (COCO) | `weights/rfdetr/rf-detr-small.pth` | `d81979a9213a2109345158ce9232668df4c1ae52e9b8db3f2ec0a8cbad959b33` |
| RTMPose-m (body7, ONNX) | `weights/rtmpose/20230831/rtmpose_onnx/…/end2end.onnx` | `5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c` |
| CLIP ViT-B-32 (LAION-2B), shot features | `weights/open_clip/` (Hugging Face cache) | `ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6` |
| TransNetV2 (PyTorch port), shot cuts | inside the `transnetv2-pytorch` wheel | `a313d0b3bebfa9a71914b375bfdf918a30b5c3b1e6be51972d35dd8078b442de` |

The full hashes, links and licences are in `scripts/download.py` and
[SOURCES.md](SOURCES.md). The video and the weights are never committed.

## 2. Reproduce the numbers in a minute

The frozen rally logs are committed in `results/rallies/`, so scoring needs
neither the video nor the weights:

```bash
.venv/bin/python scripts/score_eval.py --split eval --rallies results/rallies --out /tmp/eval.json --write-md
```

It writes the same tables as [docs/results/eval.md](docs/results/eval.md)
(EVAL_RESULTS: session E fills this in after the freeze, with the freeze
commit).

## 3. Run the tests

```bash
.venv/bin/python -m pytest -q
```

About 400 tests, 10 to 15 s on the M4, all on synthetic data (rules, court
and camera maths, tracking, contacts, flights, the scorers, the review page,
the demo page's JavaScript through node). The check of the demo videos
skips itself until `scripts/build_demo.py` has cut them.

## 4. Run the whole pipeline

From the repo root, in this order. Times are for the whole Rotterdam video
on the M4 (`docs/results/speed.md`); "not timed" stages are timed by session
E. Outputs go to `data/derived/` (gitignored).

| # | Command | What it does | Time on the M4 |
| --- | --- | --- | --- |
| 1 | `python scripts/detect_shots.py` | TransNetV2 (PyTorch port) plus a frame-difference spike rule: the cuts | not timed |
| 2 | `python scripts/shot_features.py` | CLIP embedding and motion per shot | not timed |
| 3 | `python scripts/prelabel_shots.py` | zero-shot shot pre-labels (live, replay, close-up, graphic) | not timed |
| 4 | `python scripts/fit_court.py` then `python scripts/apply_court_verdicts.py` | the court homography every 10 frames, refitted per shot; the recorded visual verdicts | about 3 min (session A) |
| 5 | `python scripts/check_court_jumps.py` | rejects court fits whose lines jump while the picture stays still | about 25 s |
| 6 | `python scripts/run_players_detect.py` | RF-DETR Small + ByteTrack (MPS) | 37 min (11.7 fps) |
| 7 | `python scripts/run_ball.py --model wasb_tennis --shots live` | WASB ball heatmaps, top 3 peaks per frame (MPS) | 12 min (34.5 fps) |
| 8 | `python scripts/run_players_assign.py` | the 4-player court constraint, slots, RTMPose keypoints, foot points | 53 min (8.0 fps) |
| 9 | `python scripts/build_ball_tracks.py` | one ball per frame (Viterbi), still false points removed | 1 s |
| 10 | `python scripts/build_cameras.py --no-qa` | a pinhole camera from each homography sample | 2 s |
| 11 | `python scripts/fit_flights.py --workers 7` | 3D flights with drag, glass reflections removed, gaps filled | 4 to 6 min (7 processes) |
| 12 | `python scripts/detect_contacts.py` | contact candidates, types, far bounces, physical rules | 3 s |
| 13 | `python scripts/build_rallies.py` | one rally log per live shot: calls with confidence or abstain | 3 s |
| 14 | `python scripts/build_identities.py` then `python scripts/build_scouting.py` | team and player identities, scouting metrics | seconds |
| 15 | `python scripts/after_review.py` | needs the reviewed labels: trains the shot classifier and the learned contact and type steps on dev, calibrates, rewrites the logs, scores dev | minutes |
| 16 | `python scripts/build_demo.py` then `python scripts/render_demo_video.py` | the live page's data and the demo video | minutes |

End to end over the timed stages: about 4 fps, dominated by pose and player
detection (`docs/results/speed.md`; history in
`docs/results/speed_history.md`).

**Your own clip:** `python scripts/run_video.py --video path/to/clip.mp4
--data data/runs/my_clip --prefix my_` runs the frozen pipeline on any video
into its own data folder, timing every stage, and ends with demo data for
its clips in `data/runs/my_clip/demo/`. The video must decode to as many
frames as its container says (`scripts/download.py --kuwait` shows how to
make sure).

## 5. How the labelled set was made

- **Model-assisted:** the pipeline proposed every shot class, contact, serve
  and rally boundary, and I confirmed or corrected each item one key press at
  a time on a browser review page (`scripts/review_server.py`), in about
  REVIEW_HOURS hours. Labels: `labels/shots_rotterdam.json`,
  `labels/dev/rallies.json`, `labels/eval/rallies.json`.
- **Size:** EVAL_RALLIES eval and DEV_RALLIES dev rallies (session E fills
  in the counts the label files hold; unfinished rallies are left out and
  counted).
- **What was added by hand:** missed bounces (floor, glass, mesh, net) were
  added; missed racket and body hits mostly were not. So hits get precision
  only, as a lower bound, and no recall.
- **Split:** `configs/splits.yaml` cuts the video into 2-minute blocks that
  alternate dev and eval, starting with dev; shots and rallies that straddle
  a block edge are used for neither. Nothing was trained, tuned or
  calibrated on eval.
- **Bias:** a reviewer shown a proposal tends to accept it, and misses are
  found only as far as the reviewer looked for them, so precision is
  probably flattered and recall depends on how hard misses were searched
  for. LIMITATIONS.md has the details.

## 6. Results in short

EVAL_RESULTS (session E): bounce detection by surface, in/out, serve
legality, rally start and end, live-play shots, each with its abstain rate
and a 95% interval over rallies; the ball model comparison
(`docs/results/ball_models.md`); the scouting metrics delivered and those
dropped, with the reason.

## Layout

```
configs/          one YAML per stage; every threshold has its reason beside it
labels/dev/       reviewed dev rallies (tuning and calibration)
labels/eval/      reviewed eval rallies (scored once, never tuned on)
src/padel/        shots/, court/, players/, ball/, events/, scouting/, evaluation/, viz/, review/, io/
scripts/          one entry point per stage, the scorers, the review and demo builders
tests/            pytest, synthetic data only
demo/             the static live page
results/          frozen rally logs and the small files the scorer needs
docs/             decisions log (docs/decisions.md), session reports, results
third_party/      TrackNetV3 and WASB-SBDT, pinned submodules
```

More: [LIMITATIONS.md](LIMITATIONS.md), [SOURCES.md](SOURCES.md),
[docs/results/](docs/results/), [docs/decisions.md](docs/decisions.md).
