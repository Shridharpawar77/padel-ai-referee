"""Version 1.4's gap fill (padel.ball.gap_fill): TrackNetV3's peaks fill WASB's track gaps, on synthetic tracks;
and, where the derived data exists, on two real shots: the default is unchanged and keeps every detection."""

import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from padel.ball import gap_fill, track
from padel.io import derived

LIMIT_PX = 150.0
REPO = Path(__file__).resolve().parents[1]
NEEDS_DATA = pytest.mark.skipif(not (REPO / "data" / "derived" / "events").exists(),
                                reason="needs the derived data (not in git)")
# Two short scored shots (a dev and an eval rally), so the flight stage runs in seconds.
REAL_SHOTS = (7, 45)


def lob(n: int, start: int = 100) -> dict[int, tuple[float, float]]:
    """A lob: x moves steadily right, y rises then falls (image y grows downwards). Pixels per frame."""
    t = np.arange(n)
    return {start + i: (float(400 + 12.0 * t[i]), float(700 - 30.0 * t[i] + 0.8 * t[i] ** 2)) for i in range(n)}


def default_rows(truth: dict, missing: range) -> list[dict]:
    """Track rows as padel.ball.track.build_track writes them: the true ball everywhere but the missing frames."""
    rows = []
    for frame, (x, y) in sorted(truth.items()):
        seen = frame not in missing
        rows.append({"frame": frame, "visible": int(seen), "x": x if seen else None, "y": y if seen else None,
                     "score": 0.9 if seen else None, "source": track.DETECTED if seen else ""})
    return rows


def test_a_default_point_never_moves_or_disappears():
    truth = lob(30)
    rows = default_rows(truth, range(110, 118))
    # TrackNetV3 also has strong peaks on frames the default track holds, some of them elsewhere.
    peaks = {frame: [(x + 40.0, y, 0.99), (x, y, 0.95)] for frame, (x, y) in truth.items()}
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    for before, after in zip(rows, filled):
        if before["visible"]:
            assert after == before


def test_a_gap_with_a_peak_the_gates_accept_is_filled():
    truth = lob(30)
    gap = range(110, 118)
    rows = default_rows(truth, gap)
    peaks = {frame: [truth[frame] + (0.6,)] for frame in gap}
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    for row in filled:
        if row["frame"] in gap:
            assert row["source"] == gap_fill.FILLED and row["visible"] == 1 and row["score"] == 0.6
            assert (row["x"], row["y"]) == (round(truth[row["frame"]][0], 2), round(truth[row["frame"]][1], 2))


def test_a_peak_beyond_the_speed_limit_stays_empty():
    truth = lob(30)
    rows = default_rows(truth, range(110, 112))
    # A strong peak 600 px from the track on both gap frames: no ball can make that step in one frame.
    peaks = {frame: [(truth[frame][0] + 600.0, truth[frame][1], 0.9)] for frame in (110, 111)}
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    assert [r["visible"] for r in filled if r["frame"] in (110, 111)] == [0, 0]


def test_a_reflection_or_a_fixed_spot_stays_empty():
    truth = lob(40)
    gap = range(110, 125)
    rows = default_rows(truth, gap)
    reflections = [{"frame": f, "x": truth[f][0] + 2.0, "y": truth[f][1]} for f in range(110, 115)]
    peaks = {f: [truth[f] + (0.6,)] for f in range(110, 115)}           # on a rejected reflection
    peaks |= {f: [(1121.0, 147.0, 0.8)] for f in range(115, 125)}       # a spot that never moves (10 frames)
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, reflections), LIMIT_PX)
    assert all(r["visible"] == 0 for r in filled if r["frame"] in gap)


def test_a_short_run_from_nowhere_is_dropped_and_no_frame_is_guessed():
    truth = lob(40)
    gap = range(105, 135)
    rows = default_rows(truth, gap)
    # Two strong peaks on the ball mid-gap, touching no track point: shorter than the track's MIN_RUN_FRAMES.
    peaks = {f: [truth[f] + (0.9,)] for f in (120, 121)}
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    assert all(r["visible"] == 0 for r in filled if r["frame"] in gap)


def test_a_gap_at_the_shots_start_has_one_pinned_end():
    truth = lob(20)
    gap = range(100, 106)
    rows = default_rows(truth, gap)
    peaks = {frame: [truth[frame] + (0.5,)] for frame in gap}
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    assert [r["source"] for r in filled[:6]] == [gap_fill.FILLED] * 6


def test_a_gap_longer_than_the_limit_is_left(monkeypatch):
    truth = lob(30)
    gap = range(110, 118)
    rows = default_rows(truth, gap)
    peaks = {frame: [truth[frame] + (0.6,)] for frame in gap}
    monkeypatch.setattr(gap_fill, "FILL_MAX_GAP_FRAMES", 7)
    filled = gap_fill.fill_rows(rows, gap_fill.usable_peaks(peaks, []), LIMIT_PX)
    assert all(r["visible"] == 0 for r in filled if r["frame"] in gap)


def test_pinned_frames_must_hold_a_candidate():
    frames = [0, 1, 2]
    # Alone, a weak candidate is not worth a "ball" stretch; pinned, it must be chosen.
    candidates = {0: [(10.0, 10.0, 0.06)], 1: [], 2: []}
    assert track.viterbi(frames, candidates, LIMIT_PX)[0] is None
    assert track.viterbi(frames, candidates, LIMIT_PX, pinned=frozenset({0}))[0] == 0
    assert math.isinf(track.no_ball_cost(0, frozenset({0}))) and track.no_ball_cost(1, frozenset({0})) == 0.0


@NEEDS_DATA
def test_on_real_shots_every_default_detection_stays_and_some_gaps_are_filled():
    from padel.ball.flight_run import load_shot, process_shot
    for shot_id in REAL_SHOTS:
        _, default_rows, _ = process_shot(load_shot(shot_id, "wasb_tennis"))
        _, filled_rows, _ = process_shot(load_shot(shot_id, "wasb_tennis", gap_fill.FILL_VERSION))
        assert [r["frame"] for r in default_rows] == [r["frame"] for r in filled_rows]
        for before, after in zip(default_rows, filled_rows):
            if before["source"] == track.DETECTED:
                assert after == before
        assert any(r["source"] == gap_fill.FILLED for r in filled_rows)
        assert not any(r["source"] == gap_fill.FILLED for r in default_rows)


@NEEDS_DATA
def test_the_default_stages_run_again_give_version_1_1s_logs(tmp_path, monkeypatch):
    sys.path.insert(0, str(REPO / "scripts"))
    import ball_v1_4
    # rally_logs points the data folder at tmp_path; put it back after the test.
    monkeypatch.setattr(derived, "_derived_dir", derived._derived_dir)
    monkeypatch.setattr(derived, "_qa_dir", derived._qa_dir)
    ball_v1_4.make_data_folder(tmp_path)
    ball_v1_4.run_stages(tmp_path, list(REAL_SHOTS), gap_fill.DEFAULT_PIPELINE_VERSION)
    for shot_id, log in ball_v1_4.rally_logs(tmp_path, list(REAL_SHOTS)).items():
        want = json.loads((ball_v1_4.V1_1 / f"shot_{shot_id:03d}.json").read_text())
        assert ball_v1_4.without(log) == ball_v1_4.without(want), shot_id
