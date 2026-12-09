"""Version 1.4 (session U, after the freeze): TrackNetV3's peaks fill the gaps in WASB's ball track.

The default pipeline tracks the ball with WASB's peaks only. Version 1.4 changes one thing, where the flight
stage rebuilds the track after its reflection test (padel.ball.flight_run.process_shot):
- every point the default track has stays where it is; only frames with no point can gain one;
- in each gap (a run of frames of the shot with no track point), TrackNetV3's peaks are the candidates and the
  track stage's own Viterbi (padel.ball.track.viterbi, same costs and speed limit) chooses at most one per
  frame, with the gap's ends pinned to the track points around it (one end at the shot's start or end);
- TrackNetV3's peaks go through the track stage's other gates first: fixed spots are removed
  (padel.ball.track.fixed_spot_peaks), and so are peaks the flight stage's reflection test flags
  (reflection_peaks); after the Viterbi, a run of filled points that touches no track point is dropped when it
  is shorter than the track's MIN_RUN_FRAMES or is an isolated still run (padel.ball.track.still_runs);
- where nothing is chosen the frame stays empty: no interpolation and no guess.
A filled point records source "tracknetv3" and TrackNetV3's peak score; the later stages take it as a detection.
Every number here was chosen on the dev rallies (docs/decisions.md, session U). Not on the demo page or in the app.

Units: pixels (1920x1080), frames.
"""

from __future__ import annotations

import math

import numpy as np

from padel.ball import reflections as rf
from padel.ball import track as tr

# "1.1": the default (no fill). "1.4": fill WASB's gaps from TrackNetV3. src/scripts/fit_flights.py's
# --pipeline-version sets it per run; the default run never fills.
DEFAULT_PIPELINE_VERSION = "1.1"
FILL_VERSION = "1.4"
FILL_MODEL = "tracknetv3"          # the raw peaks under data/derived/ball/tracknetv3/
FILLED = "tracknetv3"              # a filled point's source in the track files
# The track stage's Viterbi has no limit on a gap's length, so neither has the fill.
FILL_MAX_GAP_FRAMES = math.inf
# The lowest TrackNetV3 peak score taken. The first try used the track stage's own floor (every peak in the
# candidate files, at least 0.05, padel.ball.peaks.PEAK_MIN_SCORE). On the dev crop sheet of 40 filled points,
# 5 of the 8 off the ball scored 0.16 to 0.21, and 29 of the 30 on the ball scored 0.31 or more; on dev, several
# new bounce tags with no labelled bounce sat on fills scoring 0.10 to 0.28. So the second try takes 0.30
# (docs/decisions.md, session U).
FILL_MIN_SCORE = 0.30
# A TrackNetV3 peak this close to a WASB candidate the flight stage rejected as a reflection, in the same frame,
# is the same reflection seen by the other model: the reflection test's own radius.
SAME_REFLECTION_PX = rf.MIRROR_RADIUS_PX


def usable_peaks(peaks: dict, reflections: list[dict]) -> dict:
    """TrackNetV3's peaks ({frame: [(x, y, score)]}) that may fill a gap: at least FILL_MIN_SCORE, not at a fixed
    spot, and not a reflection (reflections: rejected {"frame", "x", "y"} points, either model's)."""
    fixed = tr.fixed_spot_peaks(peaks)
    rejected: dict[int, list] = {}
    for r in reflections:
        rejected.setdefault(r["frame"], []).append((r["x"], r["y"]))
    kept = {}
    for frame, found in peaks.items():
        kept[frame] = [(x, y, s) for k, (x, y, s) in enumerate(found)
                       if s >= FILL_MIN_SCORE and (frame, k) not in fixed
                       and all(math.hypot(x - rx, y - ry) > SAME_REFLECTION_PX for rx, ry in rejected.get(frame, []))]
    return kept


def choose_in_gap(frames: list[int], xy: np.ndarray, start: int, end: int, peaks: dict,
                  limit_px: float) -> dict[int, tuple]:
    """The Viterbi's choice in one gap (indices start to end, end exclusive, of frames): {index: (x, y, score)}.

    The track points just before and after the gap, where they exist, are pinned: the path must pass through
    them, so the speed limit binds the first and last filled points to the track."""
    anchors = [i for i in (start - 1, end) if 0 <= i < len(frames)]
    window = frames[max(start - 1, 0):min(end + 1, len(frames))]
    candidates = {frames[i]: peaks.get(frames[i], []) for i in range(start, end)}
    # A pinned point's score does not matter (every path pays it); NO_BALL_SCORE makes its cost 0.
    candidates.update({frames[i]: [(xy[i, 0], xy[i, 1], tr.NO_BALL_SCORE)] for i in anchors})
    choice = tr.viterbi(window, candidates, limit_px, pinned=frozenset(frames[i] for i in anchors))
    return {i: candidates[frames[i]][choice[frames[i]]] for i in range(start, end) if choice[frames[i]] is not None}


def drop_loose_runs(filled: np.ndarray, track_xy: np.ndarray) -> np.ndarray:
    """Copy of filled (N, 2; NaN = not filled) without the runs that touch no track point and are shorter than
    MIN_RUN_FRAMES or still (the track stage's rules for a run that appears from nowhere)."""
    filled = filled.copy()
    has_track = ~np.isnan(track_xy[:, 0])
    for start, end in tr.runs(~np.isnan(filled[:, 0])):
        touches = (start > 0 and has_track[start - 1]) or (end < len(filled) and has_track[end])
        if touches:
            continue
        still = tr.still_runs(filled[start:end]) == [(0, end - start)]
        if end - start < tr.MIN_RUN_FRAMES or still:
            filled[start:end] = np.nan
    return filled


def fill_rows(rows: list[dict], peaks: dict, limit_px: float) -> list[dict]:
    """The default track's rows (padel.ball.track.build_track) with their gaps filled from usable peaks.

    Rows with a point are returned unchanged; a filled row gets visible 1, the peak's x, y and score, and
    source FILLED."""
    frames = [r["frame"] for r in rows]
    xy = np.array([[r["x"], r["y"]] if r["visible"] else [np.nan, np.nan] for r in rows], dtype=float).reshape(-1, 2)
    filled, scores = np.full_like(xy, np.nan), {}
    for start, end in tr.runs(np.isnan(xy[:, 0])):
        if end - start > FILL_MAX_GAP_FRAMES:
            continue
        for i, (x, y, score) in choose_in_gap(frames, xy, start, end, peaks, limit_px).items():
            filled[i], scores[i] = (x, y), score
    filled = drop_loose_runs(filled, xy)
    out = [dict(r) for r in rows]
    for i in np.nonzero(~np.isnan(filled[:, 0]))[0]:
        out[i].update(visible=1, x=round(float(filled[i, 0]), 2), y=round(float(filled[i, 1]), 2),
                      score=scores[int(i)], source=FILLED)
    return out
