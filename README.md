# Padel AI referee and scouting

A computer-vision system that watches padel broadcast footage (the Premier Padel Rotterdam 2026 women's final
highlights) and produces **officiating calls** (in or out, double bounce, the serve, who won the point), each with a
confidence calibrated on the dev rallies, no call below 0.90 and the frame it rests on, and **per-player scouting
metrics**, each flagged for how far it can be trusted. It finds the live play among the broadcast's cuts and replays,
fits the court for every shot, tracks the four players and the ball, logs every bounce and hit, and makes the calls.
Measured on hand-labelled rallies it never tuned on, it is a contact proposer with an honest abstain, not
yet a referee: the numbers are below, and what fails is in [LIMITATIONS.md](docs/LIMITATIONS.md). Not an official referee.

Limitations: [docs/LIMITATIONS.md](docs/LIMITATIONS.md) · Sources and licences: [docs/SOURCES.md](docs/SOURCES.md)

## Start here

- **Live page:** https://padel-ai-referee.shridharpawar77.workers.dev (the demo: 8 rallies with the overlay, the event log and the scouting; precomputed, no login)
- **Live app:** not hosted for this review; it runs locally with src/scripts/app.py (run the AI referee on your own clip or a YouTube link, up to 60 s; [section 5](#5-try-it-on-your-own-video))
- **Deck (PDF):** [docs/deck.pdf](docs/deck.pdf)

**Score the frozen rally logs yourself** (no video and no weights needed; a few seconds; it prints the eval table):

```bash
.venv/bin/python src/scripts/score_eval.py --split eval --rallies docs/outputs/v1_0/rallies --out /tmp/eval.json
```

| Eval: 14 held-out rallies, the frozen pipeline (commit `e89f7c5`) | Result | Where it comes from |
| --- | --- | --- |
| Bounces it asserts (P(real) at least 0.5): precision, recall | 72% [52, 92] (13/18), 7% [3, 11] (13/191) | [eval.md](docs/results/eval.md) |
| Every logged bounce candidate: precision, recall | 37% [30, 46] (64/174), 34% [27, 39] (64/191) | [eval.md](docs/results/eval.md) |
| Calls made at the 0.90 threshold (it abstains below) | 0 of 8; answered by their leaning, 5 of 8 right | [eval.md](docs/results/eval.md) |
| Who won the point, version 1.1 (a fix after the freeze, not a clean held-out test) | none called at 0.90; leans right on 6 of 12, no call on 5 | [eval_v1_1.md](docs/results/eval_v1_1.md) |
| Who won the point, version 1.3 (padel's rules on the contacts that are real; session S, beside 1.1, which stays the default; not a clean held-out test: the eval endings were looked at by eye first) | none called at 0.90 (it cannot reach 0.90 on these contacts); leans right on 6 of 12, wrong on 1, no call on 5, as 1.1 (1.0: leans right on 4, wrong on 8) | [eval_v1_3.md](docs/results/eval_v1_3.md), [point_calls_v1_3.md](docs/point_calls_v1_3.md) |
| Version 1.4: TrackNetV3 fills the gaps in WASB's ball track (session U; dev only, not the default, not on the page or in the app) | no eval score: it stopped on dev, where the bounce tags would gain 5 right and 8 false | [dev_v1_4.md](docs/results/dev_v1_4.md) |
| The serve | 3 of the 6 logged serves on the demo clips are a later shot or the return, and the review labels share the mistake on both eval clips: the eval serve figures are softer than they look | [LIMITATIONS.md](docs/LIMITATIONS.md), 2026-12-06 and 2026-12-08 |

95% intervals bootstrap over rallies. 94 bounces the pipeline missed were added to the labels on a second look, so
recall counts them ([section 6](#6-how-the-labelled-set-was-made)). The page's tags show version 1.1's calls; every
other number is the frozen pipeline's. More in [section 7](#7-results-in-short).

| The brief asked for | Where it is |
| --- | --- |
| A live page, no login | **Live page** above (precomputed results, as the page says) |
| The code | `src/padel/` (the pipeline), `src/scripts/` (one entry point per stage), `src/demo/` (the page), `src/upload/` and `src/scripts/app.py` (the app) |
| A README from clone to running in under 10 minutes | sections 1 to 5 below |
| The hand-labelled eval set | `docs/labels/eval/` (14 rallies from alternate 2-minute blocks, never tuned on); dev in `docs/labels/dev/` (5); how they were made: [section 6](#6-how-the-labelled-set-was-made), about 4 hours of labelling |
| The script that scores against it | `src/scripts/score_eval.py` (the command above; [section 2](#2-reproduce-the-numbers-in-a-minute)) |
| Weights, or a download step | `src/scripts/download.py` ([section 1](#1-set-up-about-10-minutes)); no weights in git |
| LIMITATIONS.md | [docs/LIMITATIONS.md](docs/LIMITATIONS.md): every known failure and assumption, dated |
| The deck | [docs/deck.pdf](docs/deck.pdf) |
| Sources and licences | [docs/SOURCES.md](docs/SOURCES.md) and [Credits](#credits) below |

## 1. Set up (about 10 minutes)

You need macOS or Linux, Python 3.10, `ffmpeg` and `ffprobe` on the PATH,
and `node` (yt-dlp needs it to download from YouTube). Everything was run on
an Apple M4 (16 GB); a CPU is enough for the tests and the scorer.

```bash
git clone https://github.com/Shridharpawar77/padel-ai-referee.git
cd padel-ai-referee
git submodule update --init            # src/third_party/TrackNetV3 and src/third_party/WASB-SBDT, pinned
python3.10 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt     # also installs src/padel in editable mode
```

`requirements.txt` pins every version that was used (uv resolved them;
`uv pip install -r requirements.txt` works too).

**Download the video and the weights in one step**, each checked:

```bash
.venv/bin/python src/scripts/download.py            # fetch what is missing, then check everything
.venv/bin/python src/scripts/download.py --check    # check only, no network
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

The full hashes, links and licences are in `src/scripts/download.py` and
[SOURCES.md](docs/SOURCES.md). The video and the weights are never committed.
`--app` fetches only the weights the app loads; `--skip-video` everything
but the video. The video comes from YouTube with yt-dlp, and YouTube does not
offer it in every country (refused from India on 7 Dec; LIMITATIONS.md): the
scorer, the tests and the app's samples need no video.

## 2. Reproduce the numbers in a minute

The frozen rally logs are committed in `docs/outputs/v1_0/rallies/`, so scoring needs
neither the video nor the weights:

```bash
.venv/bin/python src/scripts/score_eval.py --split eval --rallies docs/outputs/v1_0/rallies --out /tmp/eval.json --write-md
```

It writes the same tables as [docs/results/eval.md](docs/results/eval.md):
the pipeline was frozen at commit `e89f7c5`, its rally logs were written at
that commit, and eval was scored on them twice: once on the first labels
([eval_first_labels.md](docs/results/eval_first_labels.md)) and once more
after the missed bounces were added on a second look, with the pipeline
unchanged (the headline is at the top of eval.md, with dev and the first
labels beside it). The scorer reads only committed files:
`docs/outputs/v1_0/rallies/`, `docs/labels/`, `docs/outputs/v1_0/shots_classified_dev.json`,
`docs/outputs/v1_0/players_proxy.json` and `docs/results/speed.md`.

## 3. Run the tests

```bash
.venv/bin/python -m pytest -q
```

About 750 tests, about a minute on the M4, all on synthetic data (rules,
court and camera maths, tracking, contacts, flights, the scorers, the review
page, the demo page's JavaScript through node, the clean ball, the side
view's physics checks, the app's checks and its court fallback). The check of
the demo videos skips itself until `src/scripts/build_demo.py` has cut them.

## 4. Run the whole pipeline

From the repo root, in this order. Times are for the whole Rotterdam video
(15.5 minutes, 27,835 frames; 25,652 frames in the 50 candidate live shots)
on the M4 (`docs/results/speed.md`). Outputs go to `data/derived/` (gitignored).

| # | Command | What it does | Time on the M4 |
| --- | --- | --- | --- |
| 1 | `python src/scripts/detect_shots.py` | TransNetV2 (PyTorch port) plus a frame-difference spike rule: the cuts | 4.1 min |
| 2 | `python src/scripts/shot_features.py` | CLIP embedding and motion per shot | 39 s |
| 3 | `python src/scripts/prelabel_shots.py` | zero-shot shot pre-labels (live, replay, close-up, graphic) | 5 s |
| 4 | `python src/scripts/fit_court.py` then `python src/scripts/apply_court_verdicts.py` | the court homography every 10 frames, refitted per shot; the recorded visual verdicts | 3.6 min |
| 5 | `python src/scripts/check_court_jumps.py` | rejects court fits whose lines jump while the picture stays still | 39 s |
| 6 | `python src/scripts/run_players_detect.py` | RF-DETR Small + ByteTrack (MPS) | 37 min (11.7 fps) |
| 7 | `python src/scripts/run_ball.py --model wasb_tennis --shots live` | WASB ball heatmaps, top 3 peaks per frame (MPS) | 12 min (34.5 fps) |
| 8 | `python src/scripts/run_players_assign.py` | the 4-player court constraint, slots, RTMPose keypoints, foot points | 53 min (8.0 fps) |
| 9 | `python src/scripts/build_ball_tracks.py` | one ball per frame (Viterbi), still false points removed | 1 s |
| 10 | `python src/scripts/build_cameras.py --no-qa` | a pinhole camera from each homography sample | 2 s |
| 11 | `python src/scripts/fit_flights.py --workers 7` | 3D flights with drag, glass reflections removed, gaps filled | 4 to 6 min (7 processes) |
| 12 | `python src/scripts/detect_contacts.py` | contact candidates, types, far bounces, physical rules | 3 s |
| 13 | `python src/scripts/build_rallies.py` | one rally log per live shot: calls with confidence or abstain | 3 s |
| 14 | `python src/scripts/build_identities.py` then `python src/scripts/build_scouting.py` | team and player identities, scouting metrics | seconds |
| 15 | `python src/scripts/after_review.py` | needs the reviewed labels: trains the shot classifier and the learned contact and type steps on dev, calibrates, rewrites the logs, scores dev | about 1 min |
| 16 | `python src/scripts/build_demo.py` then `python src/scripts/render_demo_video.py` | the live page's data and the demo video | minutes |

**End to end: 115.6 minutes for the 15.5-minute video, 7.5 minutes per
minute of video, 4.0 fps**, dominated by pose (46%) and player detection
(32%); `docs/results/speed.md` has every stage's share and the three
changes that would speed it up most (history in
`docs/results/speed_history.md`).

**Your own clip, by hand:** `python src/scripts/run_video.py --video path/to/clip.mp4
--data data/runs/my_clip --prefix my_` runs the frozen pipeline on any video
into its own data folder, timing every stage, and ends with demo data for
its clips in `data/runs/my_clip/demo/`. The video must decode to as many
frames as its container says (`src/scripts/download.py --kuwait` shows how to
make sure). The app below does all of that for you.

## 5. Try it on your own video

The AI referee as a web app. Upload a clip or give a YouTube link (with a
start and an end, or none for a short video) and get the demo's referee page
for it: the match on top (every rally the run found, a scoreboard per team
with "Called", "Likely" and "Can't tell" kept apart), each rally's video with
the ball's ring, a live feed of every bounce and hit with the calls (in or
out, double bounce, the serve, who won the point): a call made at 0.90 or
above with its confidence, "Likely ..." below that (its number in the ⓘ or the
feed's tooltip) or "Can't tell"; the side view and the 3D view, and the
players' cards behind one row that opens. Nothing is scored: your video has
no labels. Not an official referee.

```bash
.venv/bin/python src/scripts/app.py        # then open http://localhost:8003
```

- **What it does:** "Try a sample" opens the 8 demo clips at once (their
  precomputed data). "Your own clip": the app checks the file with ffprobe,
  rewrites it losslessly at a constant 29.97 fps in 1080p (the pipeline
  reads your pixels unchanged), and runs the frozen pipeline and the demo's
  own display steps on it (`src/scripts/run_clip.py`) into
  `data/uploads/<id>/` (gitignored). The run has its own page
  (`/run/<id>/`; a reload or a closed tab loses nothing) with each stage,
  the time left, its place in the queue and "Cancel this run" (which stops
  every process it started). The whole-rally fit (the side view's
  "Flights") runs afterwards in the background, up to 15 minutes per rally
  (`src/scripts/run_fit.py`). Downloads: the JSON event log, and the video with
  the overlay burned in.
- **Time on the M4, upload to page:** about 2.5 minutes for a 20 s clip,
  8.5 minutes for 60 s ([final_report_M.md](docs/final_report_M.md)).
- **Limits:** a broadcast-style view from the main camera behind one end of
  the court, like the samples (if the court's lines are not found, it says so
  and what failed, instead of guessing; on a short clip that happens more
  often than it should: LIMITATIONS.md, 2026-12-07); at most 10 minutes on
  your own computer, 60 seconds and 300 MB in the hosted app; a 16:9
  picture. A clip may hold no shot long enough for the page (6 s of live
  play).
- **Frame rates:** broadcast footage at 30 or 60 frames per second (29.97
  and 59.94 included). Other frame rates (23.98, 24, 25, 50) aren't
  supported yet and are refused before the run: every limit in the pipeline
  is counted in frames at 29.97 fps (for example, two bounces on one side
  count as a double bounce only within 75 frames, 2.5 s, of each other), and
  nothing has been measured at other rates.
- **Other venues:** in the app's runs only, every painted line of every
  court fit is checked on its own (each within the same 4 px bound, not only
  their pooled median), so a court drawn wrong is refused rather than shown;
  a shot left without a court gets a second try that learns the floor's
  colour from the video (`padel.court.fallback`). A court in another colour
  is fitted that way (Premier Padel Madrid P1, a World Padel Tour court); a
  grey court is refused; a camera farther back than Rotterdam's (Madrid's,
  about twice as far) leaves most calls at "Can't tell"
  ([final_report_N.md](docs/final_report_N.md), LIMITATIONS.md). On the
  Rotterdam run the line check refuses 3 of 2,446 samples and no shot. The
  frozen pipeline never uses either.
- **YouTube links** in both modes, fetched with yt-dlp, only the part
  between the start and the end (at least 6 seconds; times as
  minutes:seconds with a colon, 2:10, or h:mm:ss past an hour, since "2.10"
  is refused). Leave both times empty to run the whole video: up to 10
  minutes on your own computer, 60 seconds in the hosted app. The page shows
  the video's title and length first, and asks for a part when it is
  longer. Use them only for videos you have the right to use. YouTube often
  refuses cloud servers: whether it lets the hosted app download is checked
  on deploy day (`src/scripts/go_live.py` says so in one line); when it refuses,
  the page says why and suggests uploading the part. Some match videos are
  not offered in every country.
- **Two modes:** `--mode local` (the default, above) and `--mode hosted`, a
  public page: uploads and YouTube video links (no playlists, channels or
  other sites), 60 s per clip or part and 300 MB per upload, one
  job at a time with 5 waiting, 3 jobs per address an hour, **2 hours of
  processing per UTC day across everyone** (then "The app has done its share
  of work for today"; the samples keep working), every clip and result
  deleted 24 hours after its run; port `$PORT`, or 7860.
- **Online:** the same app on Modal, an NVIDIA L4 per job
  (`src/deploy/modal_app.py`, built from the `Dockerfile`), a free,
  non-commercial demo (the pose weights' licence: LIMITATIONS.md).
  [docs/GO_LIVE.md](docs/GO_LIVE.md) has the steps, one command at a time;
  [docs/DEPLOY.md](docs/DEPLOY.md) the costs, the timings and two other
  hosts. It is not hosted for this review ("Live app:" under "Start here").

## 6. How the labelled set was made

- **Model-assisted:** the pipeline proposed every shot class, contact, serve
  and rally boundary, and I confirmed or corrected each item one key press at
  a time on a browser review page (`src/scripts/review_server.py`), in about
  4 hours for the labels in the repo: the final pass over the 20 rallies
  2 hours 50 minutes (8 to 10 minutes a rally) with a lead-up video (each
  proposed contact first plays the 1.5 s before it at half speed and stops on
  it), the 100 ball frames about 15 minutes, and the second look 50 minutes.
  Before that, a first pass from three still pictures per contact took about
  4 hours (about 30 minutes a rally); the final pass replaced it, so the
  video cut the time per rally about threefold. **How it was measured:** my
  own timings; the review page saves one time per answers file, not per
  answer, so its records cannot measure it (their save times fit: the final
  pass ran between a backup at 11:45 and a save at 14:55 on 3 Dec).
  Labels: `docs/labels/shots_rotterdam.json` (91 shots),
  `docs/labels/dev/rallies.json`, `docs/labels/eval/rallies.json`,
  `docs/labels/eval/ball_review.json` (100 random eval frames).
- **Size:** 14 eval and 5 dev rallies, all finished (one more eval rally was
  skipped as not a live point), with 191 eval bounces (111 floor, 66 glass,
  8 mesh, 6 net; 97 confirmed proposals and 94 added) and 42 dev bounces
  (20 and 22), 14 eval and 5 dev serves. The brief asked for roughly 15 to
  30 rallies.
- **Missed bounces were added on a second look at every rally, after the
  first eval score** (under an hour, on the same page): the floor, glass,
  mesh and net contacts the pipeline never proposed
  ([docs/results/second_look.md](docs/results/second_look.md)). So bounce
  recall is measured against bounces the pipeline missed too. The first
  score, before them, is kept in
  [eval_first_labels.md](docs/results/eval_first_labels.md).
- **Missed racket and player hits were never added,** so hits get precision
  only, as a lower bound. A contact typed "other" means "can't tell" and is
  left out of every score.
- **My in/out answers mean "in front of or behind the service line"**, the
  padel rule for a serve's bounce, not "inside the court's lines" (inside
  the lines a rally bounce is always in). So in/out is scored on serves only,
  as the serve's lands-in-box check; rally bounces get only checks whose
  truth does not come from those answers (eval.md, "In/out: what these
  labels can check").
- **How consistent the labels are:** the first 6 finished rallies were
  labelled twice, once from still pictures and once with the lead-up video.
  The passes agree on 53% of contacts (Cohen's kappa 0.41) once a rule change
  between them is set aside (a ball in the air: "other" in the first pass,
  "not a contact" in the second), and on 92% of in/out calls
  ([docs/results/label_agreement.md](docs/results/label_agreement.md)). Every
  score uses the second pass.
- **Split:** `src/configs/splits.yaml` cuts the video into 2-minute blocks that
  alternate dev and eval, starting with dev; shots and rallies that straddle
  a block edge are used for neither. Nothing was trained, tuned or
  calibrated on eval.
- **Bias:** a reviewer shown a proposal tends to accept it, and one event
  proposed twice was sometimes confirmed twice (duplicate bounces and swings
  a few frames apart); 10 of the 94 eval bounces added on the second look lie
  within 3 frames of a labelled contact of the same type, most likely one
  event labelled twice (eval.md gives recall without them too)
  ([docs/results/error_analysis.md](docs/results/error_analysis.md)).
  LIMITATIONS.md has the details.

## 7. Results in short

Eval, frozen pipeline, 14 rallies, labels with the missed bounces added on
the second look; 95% intervals bootstrap over rallies
([docs/results/eval.md](docs/results/eval.md)):

| Measure | Eval | Dev (in-sample) |
| --- | --- | --- |
| Bounces asserted (P(real) >= 0.5): precision | 72% [52, 92] (13/18) | 80% [67, 100] (4/5) |
| Bounce recall, asserted | 7% [3, 11] (13/191) | 10% [0, 21] (4/42) |
| Every logged candidate: precision / recall | 37% [30, 46] (64/174) / 34% [27, 39] (64/191) | 38% [25, 50] (17/45) / 41% [29, 52] (17/42) |
| Racket precision, a lower bound | 75% [57, 89] (18/24) | 78% (7/9) |
| In/out, serves only (lands in box): abstain rate; right if answered | 100% (1/1); 1 of 1 | 100% (3/3); 3 of 3 |
| Serve legality: abstain rate; right if answered | 100% (1/1); 0 of 1 | 100% (3/3); 0 of 3 |
| Serve calls at the 0.90 threshold | 0 of 8 made | 0 of 15 made |
| Serves found and paired with a label | 2 of 14 | 3 of 5 |
| Rally start error, median | 0 frames (n=14) | 0 (n=5) |
| Live-play shot classification | 97% [85, 99.5] (34 shots) | 100% (in-sample) |

Who won the point, on the 12 eval rallies with a labelled winner (the scorer counts calls made at 0.90; the
leanings from `src/scripts/leaning_scores.py`):

| Point call | Called right / wrong | Leans right / wrong | No call |
| --- | --- | --- | --- |
| Version 1.0, frozen | 0 / 0 | 4 / 8 (11 of the 12 the 0.00 default) | 0 |
| Version 1.1, the page's (session J) | 0 / 0 | 6 / 1 | 5 |
| Version 1.3, beside it (session S) | 0 / 0 | 6 / 1 | 5 |

Versions 1.1 and 1.3 came after the freeze, so these are not a clean held-out test: session P looked at the 12 eval
endings by eye before version 1.3 was written ([point_calls_v1_3.md](docs/point_calls_v1_3.md); none of the five
clips its owner judged is an eval rally). Version 1.3 reads padel's rules (FIP's numbers) on the contacts that are
real, with P(real) calibrated on dev, so it can never reach 0.90 on these contacts.

**Version 1.4 (session U, after the freeze; dev only, not the default, not on the page or in the app).** TrackNetV3
fills the gaps in WASB's ball track (`src/scripts/ball_v1_4.py`; the 5 dev rallies' logs are in `docs/outputs/v1_4/`).
On the 5 labelled dev rallies the track covers 77% of the rally frames instead of 56%, and 35 of 42 labelled bounces
reach it instead of 26. But the unchanged contact stage turns the extra track into 5 more right bounce tags and 8 false
ones, so it failed its third dev check and has no eval score ([dev_v1_4.md](docs/results/dev_v1_4.md)). It was
decided on dev only; nothing was tuned on eval.

First score, on labels with no missed bounce: asserted precision 72%
(13/18), recall 13% (13/97) asserted and 58% (56/97) every candidate
([eval_first_labels.md](docs/results/eval_first_labels.md)); its in/out
numbers measured the service line, not in or out.

**What we built:** a contact proposer with an honest abstain, not a referee.
At its frozen threshold it makes none of the 8 serve calls the labels can
score (answering each by its leaning, 5 of 8 are right). The bounces it
asserts are right 72% of the time but are 7% of the labelled bounces; every
candidate together finds 34%. The reasons, from
[docs/results/error_analysis.md](docs/results/error_analysis.md): of the 94
eval bounces the pipeline missed, 71 never reach a contact candidate (29
with no WASB peak at the ball, where TrackNetV3 had one at 28; 23 where the
final track went elsewhere; 19 in the track with no candidate found;
error_analysis.md's "52 never reach a contact candidate" counts only the
first two), and where a
candidate exists the surface type is often wrong (right on 88% where a 3D
flight fit decides it, 51% where the image rules do). Rally in/out has no
labels to score against; on the 31 labelled eval floor bounces the rally
shows were in (play went on), the pipeline's in/out leans in on 30.

**Another match, never tuned on:** the frozen pipeline ran unchanged on 3
minutes of the Kuwait 2026 men's final (`src/scripts/run_video.py`: 25 minutes
in session E's run on a shared Mac, 3.6 fps; the app took 20.0 minutes, 4.5
fps, on the M4); two of its clips are on the live page. The court fit, camera,
players and flights carry over (6 of 8 live shots fit on every sample); the
contact typing fails the same way as on Rotterdam (bursts of false wall
contacts on the far half). No labels, so no score
([docs/final_report.md](docs/final_report.md), "The other match").

**What the page and the videos draw (sessions G to I, display only):** the ball
**where its track is consistent**: a ring on every detection that lands where
the last two predicted it, once 4 such detections come in a row, and a thin
trail along its smoothed path for up to 1 s, restarting at contacts and
sharp turns, with an ellipse on the floor at each floor bounce. The ring
shows only on frames with a detection: through a gap of 1 to 3 frames the
trail carries on and the ring blinks off (a ring drawn in the gap sat off
the ball 6 times as often). Isolated detections, jumps that come straight
back, things that do not move and runs on a player's head or feet are
hidden. On the demo clips the ring is on 29 to 74% of the frames (46 to 57%
on five of the six Rotterdam clips; sessions G and H's stricter drawing: 18
to 44%; every track point, before G: 43 to 88%), and by eye it sits off the
ball for 0.4 to 1.2 s per minute on the eval clips, against 2.2 to 4.8
before G judged the same way. `BALL_MODE = "strict"` in
`src/padel/viz/ball_track.py` brings back G and H's drawing; the page's
"raw detections" switch shows every detection again. **Tags** show only
typed contacts (floor, glass, mesh, net, racket), one per burst of the
same kind within 5 frames, plus the serve checks and the point call; body
contacts are hidden with the untyped ones (the log marks all six "other",
and every one is followed by racket hits in the same rally). The
"all contacts" switch shows every one, and the scores count every contact.
The side view draws only the fitted flights that
**obey physics** (clear the net, stay inside the walls and above the floor,
at most 45 m/s): 29 of the 54 flights on the demo clips, 12 of them with a
hollow circle where the tracker picked the ball up away from a logged
contact; 25 are hidden (a flight can fail more than one check: 19 start or
go behind the glass, 4 pass under the net, 3
leave through a side wall or over a wall top; "show rejected flights"
brings them back in grey), and 10 dashed arcs
infer the flight where the track was lost. A **"3D view"** button beside the
side view (closed by default) draws the same flights with the same rules in
3D: the court, the net and the walls, a ball moving along the current
flight, and three views ("broadcast camera", through the camera fitted
nearest the current frame so the court lines up with the video, "side" and
"top"); drag to orbit. **None of this changes a
score:** every scored file (`docs/outputs/v1_0/`, `docs/labels/`, `src/configs/`,
`data/derived/events/`) has the same sha256 as before. The videos are drawn
at the source's 1080p; the reel is `src/demo/media/demo_reel_{1,2,3}.mp4`, one
per eval clip.

**Version 2 (after submission):** one full camera per shot from the net
tape and the glass tops as well as the floor lines; each rally solved as one
physics problem anchored at its contacts, with the net and the walls as
limits (expect depth errors of 0.2 to 0.5 m instead of about 0.8 m; a preview
on one dev rally, not scored, is in [docs/v2_preview.md](docs/v2_preview.md):
it draws almost four times as much physically valid path, but twice as far
from the pixels, because most contacts are missing from the log); ball
tracking by whole flight pieces, with a mirror test for glass reflections;
WASB fine-tuned on our own padel frames; TrackNetV3 as a second opinion
only where WASB's track has a gap (it had a peak at 93 of the 94 bounces the
pipeline missed, but runs at 5.6 fps against WASB's 34.5; version 1.4 tried
this on dev, above: the contact stage must first be refitted on the filled tracks); lighter models,
since pose and player detection take 78% of the run time (pose every other
frame on the GPU would save about 45 of 116 minutes, by session E's
estimate, and smaller models such as RTMPose-t and RF-DETR Nano could save
more; each measured on dev before it is adopted); and fresh labels from
other matches to score it. (The hosted app this list once planned is built,
but not hosted for this review: section 5.) How points end without a double bounce, sound and the players'
reactions are later ideas too, measured but not used (LIMITATIONS.md,
2026-12-08).

**Ball models** ([docs/results/ball_models.md](docs/results/ball_models.md)):
on 100 random eval frames, TrackNetV3's raw rank 1 is within 15 px of the
ball on 81% of the 78 frames with a ball, WASB's on 65%, the final track on
60% (with 2 false points on 21 frames with no ball), even though the truth
favours WASB. WASB was kept (chosen before any label, about 6 times faster);
on the bounces the pipeline missed, TrackNetV3 had a peak at 93 of 94 and
WASB at 65.

**Scouting delivered** (per player, every metric flagged "indicative": the
identities rest on shirt colour and partners keeping their sides, and 58% of
samples are on the far, low-resolution half): positioning (heatmap, zone
shares, partner distance) and movement (distance per minute, sprints,
accelerations, lateral share). **Dropped, with the reason:** winners, errors
and points won by court end (they need a rally outcome, and the outcome call
always abstains), forced against unforced errors (a judgement call), and
shot types (no stroke classifier, and hitter attribution is not checked).

## Repository map

Two folders: `src/` holds everything that runs, `docs/` everything to read or check.

```
padel-ai-referee/
├── README.md     what to read first; the tool configs sit beside it (pyproject.toml, requirements*, Dockerfile)
├── src/
│   ├── padel/        the pipeline: shots, court, players, ball, events, scouting, evaluation, display
│   ├── scripts/      one entry point per stage, the scorers, the app (app.py), the review and demo builders
│   ├── configs/      one YAML per stage; every threshold has its reason beside it
│   ├── demo/         the static live page (src/scripts/export_site.py makes dist/site/ for the host)
│   ├── upload/       the web app's own pages (src/scripts/app.py serves them)
│   ├── review/       the browser page the labels were reviewed on (src/scripts/review_server.py)
│   ├── deploy/       the app on Modal (modal_app.py, built from the Dockerfile)
│   ├── tests/        pytest, synthetic data only
│   └── third_party/  TrackNetV3 and WASB-SBDT, pinned git submodules
└── docs/             the deck, the decisions log, session reports, results and figures
    ├── LIMITATIONS.md  every known failure and assumption, dated
    ├── SOURCES.md      every model, dataset, video and package, with its link and licence
    ├── labels/       the hand labels: dev/ (tuning and calibration), eval/ (scored, never tuned on)
    └── outputs/      the frozen rally logs: v1_0/ (the frozen pipeline, what the scorer reads), v1_1/, v1_3/, v1_4/
```

`data/`, `weights/` and `dist/` are created on your machine (the video, the weights, run outputs and the site
export) and are not in the repo. In `docs/outputs/`, `v1_0/` holds the frozen pipeline's rally logs (what the
scorer reads), `v1_1/` the logs with version 1.1's calls (the default: the page and the app), `v1_3/` the logs with
version 1.3's point call beside it, and `v1_4/` the 5 dev rallies' logs with TrackNetV3 in WASB's gaps (dev only, no
eval score; section 7). `src/padel/paths.py` names every folder above for the code. The dated reports in
`docs/` (and the frozen files) keep the paths of their day, from before the move on 9 Dec: `scripts/` is now
`src/scripts/`, `results/` is `docs/outputs/v1_0/`, `labels/` is `docs/labels/` (the full list: `MOVED` in
`src/padel/paths.py`). `LIMITATIONS.md` and `SOURCES.md` moved into `docs/` the same day; where code comments and
reports name them, they mean these two.

More: [docs/LIMITATIONS.md](docs/LIMITATIONS.md), [docs/SOURCES.md](docs/SOURCES.md),
[docs/results/](docs/results/), [docs/decisions.md](docs/decisions.md).

## Credits

Every model, dataset and video this project uses, with its source and licence (the full list, with versions and
hashes: [SOURCES.md](docs/SOURCES.md)). The app, when hosted, is a free, non-commercial demo.

| What | Used for | Source | Licence |
| --- | --- | --- | --- |
| RF-DETR Small (Roboflow), COCO weights | player detection | [roboflow/rf-detr](https://github.com/roboflow/rf-detr), rfdetr 1.12.1 | Apache-2.0 (Nano to Large weights) |
| ByteTrack in Roboflow's `trackers` 2.6.1, with `supervision` | player tracking | [roboflow/trackers](https://github.com/roboflow/trackers) | Apache-2.0; supervision MIT |
| RTMPose-m, body7 (OpenMMLab), through rtmlib 0.0.16 | player keypoints | [open-mmlab/mmpose](https://github.com/open-mmlab/mmpose) (RTMPose), ONNX export from download.openmmlab.com | no licence stated for the weights; MMPose's code Apache-2.0; 4 of its 7 training sets research-only, so used for this non-commercial case study and demo only |
| WASB-SBDT, tennis weights (NTT) | the ball | [nttcom/WASB-SBDT](https://github.com/nttcom/WASB-SBDT) | MIT |
| TransNetV2 (Souček), PyTorch port with converted weights | camera cuts | [soCzech/TransNetV2](https://github.com/soCzech/TransNetV2), transnetv2-pytorch 1.0.5 | MIT |
| OpenCLIP ViT-B/32, LAION-2B | shot types (live, replay, close-up, graphic) | [laion/CLIP-ViT-B-32-laion2B-s34B-b79K](https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K), open_clip_torch | MIT |
| TrackNetV3 | compared with WASB, not in the pipeline | [qaz812345/TrackNetV3](https://github.com/qaz812345/TrackNetV3) | MIT |
| PadelTracker100 v2 | audited, not used for training ([docs/data_audit_padeltracker100.md](docs/data_audit_padeltracker100.md)) | [Zenodo 17020011](https://zenodo.org/records/17020011) | CC BY 4.0 (Bada-Nerín et al., 2025) |
| Premier Padel Rotterdam 2026, women's final highlights (beIN SPORTS USA) | the footage, labels and live page | [YouTube](https://www.youtube.com/watch?v=MO6ZyevAtdU); supplied by the client for this assignment | standard YouTube licence; never committed |
| Premier Padel Kuwait 2026, men's final highlights (beIN SPORTS USA) | another match, never tuned on (two demo clips) | [YouTube](https://www.youtube.com/watch?v=FqOTXaY-i_w) | standard YouTube licence; never committed |
| Inter, Space Grotesk | the pages' fonts | [rsms/inter](https://github.com/rsms/inter), [floriankarsten/space-grotesk](https://github.com/floriankarsten/space-grotesk) | SIL Open Font License 1.1 |
| FIP Rules of Padel | the rules the calls follow, the court's dimensions | [padelfip.com](https://www.padelfip.com/wp-content/uploads/2025/12/FIP_Rules-of-Padel.pdf) | read only |

## Submitting

Done on 9 Dec: the page's link is under "Live page:" above and the deck is [docs/deck.pdf](docs/deck.pdf). The app is
not hosted for this review. To host it later, deploy it (`~/.venvs/modal/bin/modal deploy src/deploy/modal_app.py`),
then run `src/scripts/go_live.py <the app's link>` (it checks the live app, puts its link in the README and the page,
and re-exports the site); [docs/GO_LIVE.md](docs/GO_LIVE.md) has the steps. Session V's fix for the hosted app's run
videos (`c002036`) is in the code and goes live with that deploy. Then `git push origin main`, and make the
repository public.
