"""Tests for scouting metrics (padel.scouting) on synthetic court tracks with known answers."""

import json

import numpy as np
import pytest

from padel.io.event_log import Call, Event, RallyLog
from padel.scouting import movement, outcomes, positioning, report, tracks, trust

FPS = 30.0
CFG = report.load_scouting_config()


def segment(xy, shot_id=1, slot="near_left", start=0):
    xy = np.array(xy, dtype=float)
    frames = np.arange(start, start + len(xy))
    return tracks.Segment(shot_id, slot, frames, xy, tracks.moving_average(xy, 9))


def still(x, y, seconds, **kwargs):
    return segment([[x, y]] * int(seconds * FPS), **kwargs)


def run_along_x(speed_mps, seconds, y=2.0, **kwargs):
    t = np.arange(int(seconds * FPS)) / FPS
    return segment(np.column_stack([1.0 + speed_mps * t, np.full_like(t, y)]), **kwargs)


# ------------------------------------------------------------------- tracks

def test_player_file_is_cut_to_live_spans_and_split_at_gaps(tmp_path):
    lines = []
    for frame in list(range(0, 20)) + list(range(30, 40)):            # a 10-frame gap after 19
        lines.append({"frame": frame, "players": [
            {"track_id": 1, "slot": "near_left", "foot_m": [2.0, 3.0]},
            {"track_id": 9, "slot": None, "foot_m": [5.0, 25.0]},       # the umpire: no slot
            {"track_id": 2, "slot": "far_right", "foot_m": None}]})     # no court position
    path = tmp_path / "shot_4.jsonl"
    path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    rows = tracks.read_player_rows(path)
    assert {slot for _, slot, _ in rows} == {"near_left"}
    parts = tracks.segments_for_shot(4, rows, spans=[(5, 35)], smooth_window=9, max_gap=5)
    assert [(p.frames[0], p.frames[-1]) for p in parts] == [(5, 19), (30, 34)]


def test_moving_average_keeps_a_constant_and_measures_jitter():
    flat = np.full((20, 2), 3.0)
    assert tracks.moving_average(flat, 9) == pytest.approx(flat)
    zigzag = segment([[5.0, 5.0 + (0.1 if i % 2 else -0.1)] for i in range(60)])
    assert tracks.jitter_m(zigzag) == pytest.approx(0.1, abs=0.02)


# --------------------------------------------------------------- positioning

def test_heatmap_and_zones():
    at_net = still(2.0, 8.0, 10)            # 2 m from the net
    at_back = still(2.0, 1.0, 5)            # 9 m from the net
    grid = positioning.heatmap_seconds([at_net, at_back], 0.5, FPS)
    assert grid.shape == (40, 20) and grid.sum() == pytest.approx(15.0)
    assert grid[16, 4] == pytest.approx(10.0)        # cell of (2.0, 8.0)
    zones = positioning.zone_seconds([at_net, at_back], 4.0, 6.95, FPS)
    assert zones == pytest.approx({"net": 10.0, "transition": 0.0, "back": 5.0})


def test_partner_distance_uses_shared_frames_of_the_same_shot():
    left, right = still(2.0, 4.0, 2), still(5.0, 8.0, 2, slot="near_right")
    other_shot = still(9.0, 9.0, 2, slot="near_right", shot_id=2)
    distance, frames = positioning.partner_distance_m([left], [right, other_shot])
    assert distance == pytest.approx(5.0) and frames == 60


# ------------------------------------------------------------------ movement

def test_steady_run_distance_and_lateral_share():
    metrics = movement.movement_metrics([run_along_x(2.0, 3.0)], FPS, CFG["movement"])
    # Exact: odd-reflection smoothing keeps a steady run's ends in place (a
    # shrinking window under-counted this 3 s run by 5.5%).
    assert metrics["distance_m_per_min"] == pytest.approx(120.0, rel=1e-9)
    assert metrics["lateral_share"] == pytest.approx(1.0)
    assert metrics["sprints_per_min"] == 0


def test_sprint_and_acceleration_counts():
    t = np.arange(90) / FPS
    speed = np.where(t < 1.0, 0.0, np.where(t < 2.0, 5.0, 0.0))     # stand, 1 s at 5 m/s, stand
    x = 1.0 + np.cumsum(speed) / FPS
    burst = segment(np.column_stack([x, np.full_like(x, 2.0)]))
    totals = movement.movement_totals([burst], FPS, CFG["movement"])
    assert totals["sprints"] == 1
    assert totals["accelerations"] == 2           # speeding up, then stopping
    assert movement.count_episodes(np.array([1, 1, 0, 1, 1, 1, 1], bool), 3) == 1


def test_no_movement_counted_across_segments():
    # Two still segments far apart (a cut): the jump between them is not distance.
    totals = movement.movement_totals([still(1.0, 1.0, 1), still(9.0, 19.0, 1, start=100)], FPS, CFG["movement"])
    assert totals["distance_m"] == pytest.approx(0.0)


# ------------------------------------------------------------------ outcomes

def rally(reason, won, hitter="near_left", server=None, shot_id=1):
    contacts = [{"frame": 1, "type": "racket", "side": hitter.split("_")[0], "player_slot": hitter},
                {"frame": 2, "type": "floor", "side": "far"}]
    return {"shot_id": shot_id, "contacts": contacts, "point_won_by": won, "end_reason": reason,
            "serve": {"server_slot": server} if server else None}


def test_winners_errors_and_sides():
    rallies = [rally("double_bounce", "near"), rally("net", "far"), rally("mesh_dead", "near", "far_right"),
               rally("double_fault", "far", server="near_right"), rally("player_hit", "near"), rally("unclear", "unclear")]
    counts = outcomes.winners_and_errors(rallies, report.by_slot)
    assert counts["near_left"] == {"winners": 1, "errors": 1}
    assert counts["far_right"]["winners"] == 1 and counts["near_right"]["errors"] == 1
    sides = outcomes.points_by_side(rallies)
    assert (sides["points"], sides["near"], sides["near_share"]) == (5, 3, 0.6)


def test_predicted_log_converts_to_rally_format():
    log = RallyLog({"code_commit": "x"}, "r1", 7, 100, 200, 0, 0, events=[
        Event("a", "contact", 110, 0, 0.9, "racket", "far", player_slot="far_left"),
        Event("b", "contact", 120, 0, 0.9, "floor", "near")],
        outcome=Call("rally_outcome", "far", 0.95, 0.95, {"frame": 150, "end_reason": "double_bounce"}))
    converted = outcomes.rally_from_log(log)
    assert outcomes.credited_player(converted) == ("far_left", "winners")
    abstained = RallyLog({"code_commit": "x"}, "r2", 7, 100, 200, 0, 0,
                         outcome=Call("rally_outcome", "abstain", 0.5, 0.5, {}))
    assert outcomes.rally_from_log(abstained)["point_won_by"] is None


# --------------------------------------------------------------------- trust

def test_grade_takes_the_worst_flag():
    cfg = CFG["trust"]
    assert trust.grade(1.0, [None])["trust"] == "reliable"
    graded = trust.grade(1.0, [trust.coverage_flag(60, cfg), trust.jitter_flag(0.2, cfg)])
    assert graded["trust"] == "unreliable" and "jitters" in graded["reason"] and "60 s" in graded["reason"]
    assert trust.far_side_flag(0.8, cfg)[0] == "indicative"


# -------------------------------------------------------------------- report

def test_report_structure_and_flags():
    segments = [still(2.0, 3.0, 200), still(7.0, 3.0, 200, slot="near_right"), run_along_x(2.0, 20, y=15.0, slot="far_left")]
    panel = report.scouting_report(segments, [rally("double_bounce", "near")], FPS, CFG)
    near_left = panel["players"]["near_left"]
    assert near_left["positioning"]["partner_distance_m"]["value"] == pytest.approx(5.0)
    assert near_left["positioning"]["zone_share"]["value"]["back"] == pytest.approx(1.0)
    assert near_left["movement"]["distance_m_per_min"]["trust"] == "indicative"       # identity by slot
    assert "slot" in near_left["movement"]["distance_m_per_min"]["reason"]
    assert near_left["outcomes"]["winners"]["value"] == 1
    assert near_left["outcomes"]["forced_vs_unforced"]["trust"] == "unreliable"
    far_left = panel["players"]["far_left"]
    assert far_left["movement"]["distance_m_per_min"]["trust"] == "unreliable"       # only 20 s tracked
    assert "far side" in far_left["positioning"]["zone_share"]["reason"]
    named = report.scouting_report(segments, [], FPS, CFG, player_of=lambda shot, slot: f"player {slot}")
    assert named["players"]["player near_left"]["movement"]["distance_m_per_min"]["trust"] == "reliable"
