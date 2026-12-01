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
