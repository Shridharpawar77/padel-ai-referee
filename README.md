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

It writes the same tables as [docs/results/eval.md](docs/results/eval.md):
the pipeline was frozen at commit `e89f7c5`, its rally logs were written at
that commit, and eval was scored once (the headline is at the top of
eval.md, with dev beside it). The scorer reads only committed files:
`results/rallies/`, `labels/`, `results/shots_classified_dev.json`,
`results/players_proxy.json` and `docs/results/speed.md`.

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
(15.5 minutes, 27,835 frames; 25,652 frames in the 50 candidate live shots)
on the M4 (`docs/results/speed.md`). Outputs go to `data/derived/` (gitignored).

| # | Command | What it does | Time on the M4 |
| --- | --- | --- | --- |
| 1 | `python scripts/detect_shots.py` | TransNetV2 (PyTorch port) plus a frame-difference spike rule: the cuts | 4.1 min |
| 2 | `python scripts/shot_features.py` | CLIP embedding and motion per shot | 39 s |
| 3 | `python scripts/prelabel_shots.py` | zero-shot shot pre-labels (live, replay, close-up, graphic) | 5 s |
| 4 | `python scripts/fit_court.py` then `python scripts/apply_court_verdicts.py` | the court homography every 10 frames, refitted per shot; the recorded visual verdicts | 3.6 min |
| 5 | `python scripts/check_court_jumps.py` | rejects court fits whose lines jump while the picture stays still | 39 s |
| 6 | `python scripts/run_players_detect.py` | RF-DETR Small + ByteTrack (MPS) | 37 min (11.7 fps) |
| 7 | `python scripts/run_ball.py --model wasb_tennis --shots live` | WASB ball heatmaps, top 3 peaks per frame (MPS) | 12 min (34.5 fps) |
| 8 | `python scripts/run_players_assign.py` | the 4-player court constraint, slots, RTMPose keypoints, foot points | 53 min (8.0 fps) |
| 9 | `python scripts/build_ball_tracks.py` | one ball per frame (Viterbi), still false points removed | 1 s |
| 10 | `python scripts/build_cameras.py --no-qa` | a pinhole camera from each homography sample | 2 s |
| 11 | `python scripts/fit_flights.py --workers 7` | 3D flights with drag, glass reflections removed, gaps filled | 4 to 6 min (7 processes) |
| 12 | `python scripts/detect_contacts.py` | contact candidates, types, far bounces, physical rules | 3 s |
| 13 | `python scripts/build_rallies.py` | one rally log per live shot: calls with confidence or abstain | 3 s |
| 14 | `python scripts/build_identities.py` then `python scripts/build_scouting.py` | team and player identities, scouting metrics | seconds |
| 15 | `python scripts/after_review.py` | needs the reviewed labels: trains the shot classifier and the learned contact and type steps on dev, calibrates, rewrites the logs, scores dev | about 1 min |
| 16 | `python scripts/build_demo.py` then `python scripts/render_demo_video.py` | the live page's data and the demo video | minutes |

**End to end: 115.6 minutes for the 15.5-minute video, 7.5 minutes per
minute of video, 4.0 fps**, dominated by pose (46%) and player detection
(32%); `docs/results/speed.md` has every stage's share and the three
changes that would speed it up most (history in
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
  REVIEW_HOURS hours in all. The final pass over the 20 rallies took about
  2 hours 50 minutes (8 to 10 minutes a rally) with a lead-up video: each
  proposed contact first plays the 1.5 s before it at half speed and stops on
  it. A first pass from three still pictures per contact took about 30
  minutes a rally, so the video cut the time per rally about threefold.
  Labels: `labels/shots_rotterdam.json` (91 shots),
  `labels/dev/rallies.json`, `labels/eval/rallies.json`,
  `labels/eval/ball_review.json` (100 random eval frames).
- **Size:** 14 eval and 5 dev rallies, all finished (one more eval rally was
  skipped as not a live point), with 97 eval bounces (52 floor, 36 glass,
  6 mesh, 3 net) and 20 dev bounces, 14 eval and 5 dev serves. The brief
  asked for roughly 15 to 30 rallies.
- **What the labels do not hold:** no missed contact was added in any rally,
  so every labelled contact is a pipeline proposal, confirmed or retyped.
  Recall is therefore recall among the pipeline's own proposals; true
  detection recall is unmeasured (the 100 random ball frames are the only
  check on it). Racket and body hits get precision only, as a lower bound.
  A contact typed "other" means "can't tell" and is left out of every score.
- **How consistent the labels are:** the first 6 finished rallies were
  labelled twice, once from still pictures and once with the lead-up video.
  The passes agree on 53% of contacts (Cohen's kappa 0.41) once a rule change
  between them is set aside (a ball in the air: "other" in the first pass,
  "not a contact" in the second), and on 92% of in/out calls
  ([docs/results/label_agreement.md](docs/results/label_agreement.md)). Every
  score uses the second pass.
- **Split:** `configs/splits.yaml` cuts the video into 2-minute blocks that
  alternate dev and eval, starting with dev; shots and rallies that straddle
  a block edge are used for neither. Nothing was trained, tuned or
  calibrated on eval.
- **Bias:** a reviewer shown a proposal tends to accept it, and one event
  proposed twice was sometimes confirmed twice (duplicate bounces and swings
  a few frames apart); the "out" answers follow the service line, not the
  court's lines ([docs/results/error_analysis.md](docs/results/error_analysis.md)).
  LIMITATIONS.md has the details.

## 6. Results in short

Eval, frozen pipeline, 14 rallies; 95% intervals bootstrap over rallies
([docs/results/eval.md](docs/results/eval.md)):

| Measure | Eval | Dev (in-sample) |
| --- | --- | --- |
| Bounces asserted (P(real) >= 0.5): precision | 72% [52, 92] (13/18) | 80% (4/5) |
| Bounce recall among the proposals, asserted / every candidate | 13% (13/97) / 58% (56/97) | 20% / 70% |
| Racket precision, a lower bound | 75% [57, 89] (18/24) | 78% (7/9) |
| In/out: abstain rate; right if every call answered | 100% (27/27); 63% [42, 83] | 100%; 83% (5/6) |
| All 35 calls at the 0.90 threshold | none made | none made |
| Serves found and paired with a label | 2 of 14 | 3 of 5 |
| Rally start error, median | 0 frames (n=14) | 0 (n=5) |
| Live-play shot classification | 97% [85, 99.5] (34 shots) | 100% (in-sample) |

**What we built:** at its frozen threshold the system defers every call to a
person (0% of calls made); answering every call by its leaning it is right on
63%. Neither the "95% on 40%" product nor the "80% on everything" one: a
contact proposer with an honest abstain. The reasons, from
[docs/results/error_analysis.md](docs/results/error_analysis.md): every
labelled bounce had a candidate, but the surface type is wrong on 46 of 97
(right on 88% where a 3D flight fit decides it, 51% where the image rules
do), and the in/out labels follow the service line, while a padel rally
ball is in anywhere on the enclosed floor.

**Another match, never tuned on:** the frozen pipeline ran unchanged on 3
minutes of the Kuwait 2026 men's final (`scripts/run_video.py`, 25 minutes
on the M4); two of its clips are on the live page. The court fit, camera,
players and flights carry over (6 of 8 live shots fit on every sample); the
contact typing fails the same way as on Rotterdam (bursts of false wall
contacts on the far half). No labels, so no score
([docs/final_report.md](docs/final_report.md), "The other match").

**Ball models** ([docs/results/ball_models.md](docs/results/ball_models.md)):
on 100 random eval frames, TrackNetV3's raw rank 1 is within 15 px of the
ball on 81% of the 78 frames with a ball, WASB's on 65%, the final track on
60% (with 2 false points on 21 frames with no ball), even though the truth
favours WASB. WASB was kept (chosen before any label, about 6 times faster).

**Scouting delivered** (per player, every metric flagged "indicative": the
identities rest on shirt colour and partners keeping their sides, and 58% of
samples are on the far, low-resolution half): positioning (heatmap, zone
shares, partner distance) and movement (distance per minute, sprints,
accelerations, lateral share). **Dropped, with the reason:** winners, errors
and points won by court end (they need a rally outcome, and the outcome call
always abstains), forced against unforced errors (a judgement call), and
shot types (no stroke classifier, and hitter attribution is not checked).

## Layout

```
configs/          one YAML per stage; every threshold has its reason beside it
labels/dev/       reviewed dev rallies (tuning and calibration)
labels/eval/      reviewed eval rallies (scored once, never tuned on)
src/padel/        shots/, court/, players/, ball/, events/, scouting/, evaluation/, viz/, review/, io/
scripts/          one entry point per stage, the scorers, the review and demo builders
tests/            pytest, synthetic data only
demo/             the static live page
results/          frozen rally logs and the small files the scorer needs (committed)
docs/             decisions log (docs/decisions.md), session reports, results
third_party/      TrackNetV3 and WASB-SBDT, pinned submodules
```

More: [LIMITATIONS.md](LIMITATIONS.md), [SOURCES.md](SOURCES.md),
[docs/results/](docs/results/), [docs/decisions.md](docs/decisions.md).
