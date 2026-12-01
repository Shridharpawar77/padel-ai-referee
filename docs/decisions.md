# Decisions log

Each entry records a decision made while nobody could be asked, and its reason.
Newest last. Dates are local (UTC+4).

## 2026-12-02, overnight session A

- **Killed a stalled TrackNetV3 job at start-up.** `scripts/run_ball_bakeoff.py`
  (uncommitted, from the previous session) had started upstream `predict.py
  --batch_size 16` at 23:58. At 00:07 it showed 0% CPU and its CPU time did not
  move over 5 s: the known batch-16 stall (LIMITATIONS.md). It held memory that
  tonight's jobs need, so it was killed. Its outputs are replaced by item 3a.
- **Left the previous session's uncommitted bake-off files untracked.**
  `scripts/run_ball_bakeoff.py`, `scripts/score_ball_bakeoff.py` and
  `docs/results/ball_bakeoff.md` describe the older 3-stretch, hand-picked
  bake-off. `scripts/score_*.py` and the bake-off report belong to session B
  tonight, and the stretches are now chosen by rule (item 2). They stay on disk,
  uncommitted, for the morning review. The one real finding in them (the slow
  median build in `predict.py --large_video`) was already in LIMITATIONS.md and
  is committed.
- **Bootstrapped pip with `python -m ensurepip`.** The venv was made by uv and
  has no pip, and `uv` is not on tonight's allow list. ensurepip adds pip to the
  same venv without recreating it.
- **OpenCV, not PyAV, for frame-accurate reads.** OpenCV's `CAP_PROP_POS_FRAMES`
  seek returned exactly the same pixels as a sequential decode on 5 random
  frames of the source (H.264 with B-frames), and OpenCV and PyAV decode
  identical pixels. Importing both in one process loads two copies of FFmpeg's
  libavdevice (macOS prints a "may cause mysterious crashes" warning), so
  `padel.io.video` uses OpenCV only. PyAV stays pinned as the documented
  fallback.
- **Net-post landmarks at x = 0 and x = 10.** The posts stand at the side walls;
  the landmark is the floor point under the net at each wall.
- **TransNetV2 through the transnetv2-pytorch port, not TensorFlow.** A
  `pip install tensorflow --dry-run` was still downloading and resolving after
  12 minutes. Installing TensorFlow next to torch on a nearly full disk risks
  breaking the torch stack. The port (MIT, same author's licence) ships weights
  converted from the official checkpoint and claims identical output. Its parity
  with TensorFlow was not re-checked here (LIMITATIONS.md). Preprocessing,
  windowing (100 frames, step 50) and the 0.5 threshold follow the official
  inference code. Runs on CPU: the port itself warns that MPS output differs.
- **A second cut rule next to TransNetV2.** TransNetV2 at 0.5 left 70 shots,
  one of 95.6 s, because the editor joins points from the main camera with
  same-camera jump cuts it cannot see, and it scored several main-to-close-up
  cuts just under 0.5. The plan says TransNetV2 finds the cuts; we keep it and
  add a frame-difference spike rule, because a shot holding two points breaks
  tracking, the per-shot background median and rally segmentation. This was
  decided before any shot labels existed, so no shot ids had to change after
  labelling. Every shot records which rule cut it, so the labels can measure
  each rule. Details and the not-fully-blind caveat are in LIMITATIONS.md.
- **The official 0.5 TransNetV2 threshold was kept,** rather than lowered to
  catch the 0.4 to 0.5 cuts, because the spike rule already catches them
  without changing the model's own operating point.
- **Main camera is "close to the main cluster's centre", not "in the main
  cluster".** k-means split main-camera shots over two clusters (the ad boards
  change colour between points). Cosine to the centre separates them cleanly
  (main 0.857 or more, others 0.714 or less), so the threshold is 0.80.
  Pre-label only.
- **Still pictures are not slow motion.** A static graphic has motion near 0;
  slow motion needs at least 0.1 of main-camera motion.
- **The bake-off stretches were checked by eye and kept.** All 5 are live
  main-camera play (`data/qa/bakeoff_stretches.jpg`). p_live saturates at
  about 0.9999 for main-camera shots, so the order among the top shots says
  little; the dev-block spread rule decided most of the picks.
- **The h264 "mmco: unref short failure" messages after seeks are harmless.**
  42 seeks to shot starts (and 5 frames after) matched a sequential decode
  pixel for pixel. The messages come from pre-roll frames that are discarded.
