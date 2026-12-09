"""The demo's data adapters (padel.viz.overlay_data, padel.viz.events_data) on synthetic inputs."""

import json

import numpy as np
import pytest

from padel.court.model import apply_homography, model_lines
from padel.io.event_log import Call, Event, RallyLog
from padel.viz import overlay_data as od
from padel.viz.events_data import (badge_call_text, badge_kind, badge_text, build_events, call_text, leaning, parse_logs,
                                   stats_line)

# A synthetic court -> image homography (perspective, like a camera behind the near baseline).
COURT_TO_IMAGE = np.array([[80.0, 10.0, 560.0], [0.0, -30.0, 900.0], [0.0, 0.02, 1.0]])
IMAGE_TO_COURT = np.linalg.inv(COURT_TO_IMAGE)


def test_court_lines_go_through_the_projected_landmarks():
    lines = od.court_lines_px(IMAGE_TO_COURT)
    names = list(model_lines())
    assert len(lines) == len(names)
    start, end = model_lines()["near_service_line"]
    expected = apply_homography(COURT_TO_IMAGE, np.array([start, end]))
    assert np.allclose(np.reshape(lines[names.index("near_service_line")], (2, 2)), expected, atol=0.05)


def test_court_line_midpoints_stay_on_the_projected_line():
    # The page draws straight segments between projected end points: check
    # that the projected midpoint of a court line lies on that segment.
    start, end = model_lines()["centre_line"]
    x1, y1, x2, y2 = od.court_lines_px(IMAGE_TO_COURT)[list(model_lines()).index("centre_line")]
    mid = apply_homography(COURT_TO_IMAGE, ((start + end) / 2)[None])[0]
    cross = (x2 - x1) * (mid[1] - y1) - (y2 - y1) * (mid[0] - x1)
    assert abs(cross) / np.hypot(x2 - x1, y2 - y1) < 0.05


def test_court_samples_use_clip_frames_and_drop_samples_outside_the_clip():
    samples = od.court_samples(np.array([990, 1000, 1010, 1100]), [IMAGE_TO_COURT] * 4, source_start=1000, n_frames=100)
    assert [s["frame"] for s in samples] == [0, 10]


def test_frame_offset():
    assert od.clip_frame(1234, 1200) == 34
    assert od.clip_frame(1200, 1200) == 0


def test_ball_from_track_keeps_the_kind_and_offsets_frames():
    rows = [{"frame": "500", "visible": "1", "x": "10.04", "y": "20", "score": "0.9", "source": "detected"},
            {"frame": "501", "visible": "1", "x": "11", "y": "21", "score": "", "source": "interpolated"},
            {"frame": "502", "visible": "0", "x": "", "y": "", "score": "", "source": ""},
            {"frame": "503", "visible": "1", "x": "13", "y": "23", "score": "", "source": "flight"}]
    assert od.ball_from_track(rows, 500, 10) == [[0, 10.0, 20.0, "detected"], [1, 11.0, 21.0, "interpolated"],
                                                 [3, 13.0, 23.0, "flight"]]


def test_ball_fallback_takes_rank_one_above_the_threshold_only():
    candidates = {100: [{"rank": 1, "x": 5.0, "y": 6.0, "score": 0.7}, {"rank": 2, "x": 1.0, "y": 1.0, "score": 0.9}],
                  101: [{"rank": 1, "x": 7.0, "y": 8.0, "score": od.RAW_BALL_MIN_SCORE - 0.01}],
                  102: [{"rank": 1, "x": 9.0, "y": 9.0, "score": od.RAW_BALL_MIN_SCORE}],
                  250: [{"rank": 1, "x": 9.0, "y": 9.0, "score": 0.99}]}
    assert od.ball_from_candidates(candidates, 100, 50) == [[0, 5.0, 6.0, "raw"], [2, 9.0, 9.0, "raw"]]


def test_players_take_identity_names_and_fall_back_to_the_slot():
    frames = {10: [{"slot": "near_left", "box": [1, 2, 3, 4], "foot_m": [2.0, 3.0], "kpts": [[0, 0, 1]]},
                   {"slot": "far_right", "box": [5, 6, 7, 8], "foot_m": None}]}
    out = od.player_frames(frames, {"near_left": "team_A_left"}, source_start=10, n_frames=5, ok_flags={10: True})
    assert out == [{"frame": 0, "players": [
        {"name": "team_A_left", "slot": "near_left", "box": [1.0, 2.0, 3.0, 4.0], "foot_m": [2.0, 3.0],
         "minimap": "shown"},
        {"name": "far_right", "slot": "far_right", "box": [5.0, 6.0, 7.0, 8.0], "foot_m": None,
         "minimap": "no_foot_point"}]}]


def four_players(near_left_y: float = 3.0, far_left_y: float = 15.0) -> list[dict]:
    """A frame's four players, one per slot, with chosen court y (m) for near_left and far_left."""
    feet = {"near_left": [2.0, near_left_y], "near_right": [8.0, 4.0], "far_left": [2.0, far_left_y],
            "far_right": [8.0, 16.0]}
    return [{"slot": slot, "box": [0, 0, 1, 1], "foot_m": foot} for slot, foot in feet.items()]


def test_minimap_hides_a_third_player_on_a_half_by_slot():
    assert od.minimap_status(four_players(), court_ok=True) == ["shown"] * 4
    # far_left's foot point lands on the near half (a foot-point error): 3 there, the far slot is hidden.
    assert od.minimap_status(four_players(far_left_y=8.0), court_ok=True) == ["shown", "shown", "third_on_half", "shown"]
    # near_left's lands on the far half: the near slot is the odd one out there.
    assert od.minimap_status(four_players(near_left_y=12.0), court_ok=True) == ["third_on_half", "shown", "shown", "shown"]
    # Two players on a half, whatever their slots, are left alone.
    two = [{"slot": "near_left", "foot_m": [2.0, 3.0]}, {"slot": "far_left", "foot_m": [2.0, 8.0]}]
    assert od.minimap_status(two, court_ok=True) == ["shown", "shown"]


def test_minimap_hides_every_player_where_the_court_sample_is_not_ok():
    flags = {100: True, 110: False, 120: True}
    assert od.court_ok_at(104, flags) and not od.court_ok_at(108, flags) and od.court_ok_at(116, flags)
    assert not od.court_ok_at(5, {})
    assert od.minimap_status(four_players(), court_ok=False) == ["court_not_ok"] * 4
    frames = {f: four_players(far_left_y=8.0 if f == 101 else 15.0) for f in (100, 101, 110)}
    out = od.player_frames(frames, {}, source_start=100, n_frames=20, ok_flags=flags)
    assert od.minimap_counts(out) == {"frames": 3, "frames_court_not_ok": 1, "frames_third_on_half": 1,
                                      "players_third_on_half": 1}
    assert od.court_ok_flags({"samples": [{"frame": 3, "ok": True, "H": []}, {"frame": 13, "ok": False}]}) == \
        {3: True, 13: False}


# ------------------------------------------------------------------- events
def synthetic_log(calibration: str = "not calibrated (no reviewed labels yet)") -> RallyLog:
    in_out = Call("in_out", "abstain", p=0.97, confidence=0.48, evidence={"frame": 1010}, reason="event p 0.5")
    out_call = Call("in_out", "out", p=0.04, confidence=0.96, evidence={"frame": 1020})
    serve = Call("serve", "abstain", p=0.2, confidence=0.4, evidence={"frame": 1002})
    box = Call("lands_in_box", "abstain", p=0.5, confidence=0.25, evidence={"frame": 1002})
    events = [
        Event("r_start", "rally_start", 1002, 33.4),
        Event("r_serve", "serve", 1002, 33.4, calls=[box, serve], player_slot="near_left"),
        Event("r_c0", "contact", 1002, 33.4, surface="racket", side="near", player_slot="near_left"),
        Event("r_c1", "contact", 1010, 33.7, surface="floor", side="far", court_m=[3.0, 15.0], calls=[in_out]),
        Event("r_c2", "contact", 1015, 33.9, surface="glass", side="far", court_m=[3.0, 20.0, 1.2]),
        Event("r_c3", "contact", 1020, 34.0, surface="floor", side="near", court_m=[4.0, 2.0], calls=[out_call]),
        Event("r_end", "rally_end", 1030, 34.4),
    ]
    outcome = Call("rally_outcome", "abstain", p=0.25, confidence=0.0,
                   evidence={"winner_if_called": "far", "rules_deciding_frame": 1020}, reason="chain broken")
    return RallyLog(meta={"code_commit": "abc", "calibration": calibration}, rally_id="r", shot_id=7,
                    start_frame=1002, end_frame=1031, start_s=33.4, end_s=34.4, events=events, outcome=outcome)


def test_leaning_and_call_text():
    log = synthetic_log()
    in_out = log.events[3].calls[0]
    assert leaning(in_out) == ("in", 0.97)
    assert call_text(in_out, calibrated=False) == "abstained (confidence 0.48; leans IN, 0.97 if the event is real, uncalibrated)"
    assert leaning(log.events[5].calls[0]) == ("out", pytest.approx(0.96))
    assert call_text(log.events[5].calls[0], calibrated=True) == "OUT 0.96"
    assert leaning(log.events[1].calls[0]) == (None, 0.5)
    assert call_text(log.events[1].calls[0], calibrated=False) == "abstained (confidence 0.25, no leaning, uncalibrated)"
    assert leaning(log.outcome) == ("far wins", 0.25)


def test_badges_are_short_and_have_a_kind():
    log = synthetic_log()
    names = {"near_left": "team_A_left"}
    assert badge_text(log.events[1], names) == "Serve · abstained 0.40, leans FAULT"
    assert badge_text(log.events[2], names) == "Hit · team_A_left"
    assert badge_text(log.events[2], {}) == "Hit · near left"
    assert badge_text(log.events[3], names) == "Bounce · abstained 0.48, leans IN"
    assert badge_text(log.events[4], names) == "Wall · glass"
    assert badge_text(log.events[0], names) is None
    assert badge_text(log.events[0], names, mid_rally=True) == "Rally start · no serve seen"
    assert [badge_kind(e) for e in log.events] == ["other", "serve", "hit", "bounce", "wall", "bounce", "other"]
    assert badge_call_text(log.events[1].calls[0]) == "abstained 0.25"      # p 0.5: nothing seen
    rows = build_events([log], 1000, 30.0, names)["rows"]
    assert rows[-1]["kind"] == "point" and rows[-1]["badge"] == "Point · abstained 0.00, leans FAR WINS"


def test_rows_say_where_the_landing_point_came_from_and_when_no_serve_was_seen():
    log = synthetic_log()
    log.meta["starts_mid_rally"] = True
    log.events[3].calls[0].evidence["point_source"] = "flight"
    rows = build_events([log], 1000, 30.0, {})["rows"]
    assert rows[0]["badge"].startswith("Rally start · no serve seen")
    bounce = next(r for r in rows if r["minimap"] == "abstain")
    assert bounce["calls"][0]["point_source"] == "flight"


def test_events_adapter_rows_frames_and_minimap_classes():
    log = synthetic_log()
    data = json.loads(log.to_json())
    events = build_events(parse_logs(data), source_start=1000, fps=30.0, names={})
    assert events["status"] == "ready" and events["invalid"] == [] and events["calibrated"] is False
    rows = events["rows"]
    assert [r["frame"] for r in rows] == [2, 2, 2, 10, 15, 20, 30, 30]
    assert [r["source_frame"] for r in rows][:2] == [1002, 1002]
    assert [r["minimap"] for r in rows if r["minimap"]] == ["abstain", "out"]
    outcome = rows[-1]
    assert outcome["event"] == "outcome" and outcome["frame"] == 30     # the rally's last frame, after rally_end
    assert outcome["badge"] == "Point · abstained 0.00, leans FAR WINS"
    assert events["rallies"][0]["rally_id"] == "r"


def test_the_rally_stats_line_counts_only_what_the_log_has_made_so_far():
    events = build_events([synthetic_log()], source_start=1000, fps=30.0, names={"near_left": "team_A_left"})
    stats = events["rally_stats"]
    assert stats_line(stats, 1) is None                                       # before the rally starts (clip 2)
    assert stats_line(stats, 2) == "Rally 1 · 0:00 · hits A 1, B 0 · bounces 0 near, 0 far"
    assert stats_line(stats, 12) == "Rally 1 · 0:00 · hits A 1, B 0 · bounces 0 near, 1 far"
    assert stats_line(stats, 30) == "Rally 1 · 0:00 · hits A 1, B 0 · bounces 1 near, 1 far"
    assert stats_line(stats, 31) is None                                      # the rally has ended (end 1031)
    unnamed = build_events([synthetic_log()], 1000, 30.0, {})["rally_stats"]
    assert stats_line(unnamed, 2) == "Rally 1 · 0:00 · hits A 0, B 0, ? 1 · bounces 0 near, 0 far"
    late = dict(stats, rallies=[dict(stats["rallies"][0], end=3000)])
    assert stats_line(late, 2 + 75 * 30).startswith("Rally 1 · 1:15 ·")


def test_events_adapter_pending_and_invalid():
    assert build_events(None, 0, 30.0, {})["status"] == "pending"
    bad = synthetic_log()
    bad.events[3].frame = 5000                     # outside the rally: fails validation
    events = build_events([bad], 1000, 30.0, {})
    assert events["rallies"] == [] and events["invalid"][0]["rally_id"] == "r"


def test_calibrated_logs_drop_the_uncalibrated_mark():
    log = synthetic_log(calibration="fitted on dev rallies")
    events = build_events([log], 1000, 30.0, {})
    bounce = next(r for r in events["rows"] if r["minimap"] == "out")
    assert bounce["badge"] == "Bounce · OUT 0.96" and bounce["calls"][0]["text"] == "OUT 0.96"
    assert events["calibrated"] is True                 # the panel header then drops "leanings uncalibrated"
    uncalibrated = next(r for r in build_events([synthetic_log()], 1000, 30.0, {})["rows"] if r["minimap"] == "out")
    assert uncalibrated["calls"][0]["text"] == "OUT 0.96 (uncalibrated)"   # the table still says it per call


def flight_segment(start_cut, sigma_z, sigma_vz):
    """A good flight starting at frame 10 with velocity (3, 4, 0) m/s, so 5 m/s = 18 km/h."""
    return {"start_cut": start_cut, "fit": {"t0_frame": 10.0, "velocity_mps": [3.0, 4.0, 0.0],
                                            "sigma_velocity_mps": [0.3, 0.4, sigma_vz],
                                            "sigma_position_m": [0.05, 0.5, sigma_z]}}


def test_flight_numbers_show_speed_and_height_only_under_15_percent_uncertainty():
    frames, positions = [10, 11, 12], np.array([[5.0, 3.0, 1.0], [5.1, 3.1, 2.0], [5.2, 3.2, 1.5]])
    sure = od.flight_numbers(flight_segment(9, 0.1, 3.0), frames, positions, 30.0)
    # speed sigma sqrt(0.6^2 0.3^2 + 0.8^2 0.4^2) = 0.367 m/s, 7%; top 2.0 m at t = 1/30 s: hypot(0.1, 0.1) = 7%
    assert sure["label"] == "18 km/h · top 2.0 m" and sure["apex_index"] == 1
    assert sure["speed_rel_sigma"] == pytest.approx(0.073, abs=1e-3)
    assert sure["apex_rel_sigma"] == pytest.approx(0.071, abs=1e-3)
    unsure = od.flight_numbers(flight_segment(9, 0.4, 3.0), frames, positions, 30.0)
    assert unsure["label"] == "18 km/h · top uncertain"
    no_contact = od.flight_numbers(flight_segment(None, 0.1, 3.0), frames, positions, 30.0)
    assert no_contact["label"] == "top 2.0 m" and no_contact["speed_kmh"] is None
