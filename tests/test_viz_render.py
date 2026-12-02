"""The demo video's drawing rules (padel.viz.render) on synthetic data."""

import numpy as np
import pytest

from padel.viz import render


def test_source_pixels_scale_to_720p():
    assert render.px((1920, 1080)) == (1280, 720)
    assert render.px((300, 150)) == (200, 100)


def test_nearest_sample_holds_at_most_five_frames():
    samples = [{"frame": 0}, {"frame": 10}, {"frame": 40}]
    assert render.nearest_sample(samples, 4)["frame"] == 0
    assert render.nearest_sample(samples, 6)["frame"] == 10
    assert render.nearest_sample(samples, 25) is None          # 15 frames from both: no court drawn


def test_event_panel_keeps_the_newest_four_lines_newest_first_for_about_two_and_a_half_seconds():
    rows = [{"frame": f, "badge": f"b{f}"} for f in (0, 5, 10, 15, 20)] + [{"frame": 12, "badge": None}]
    rows.sort(key=lambda r: r["frame"])
    assert [r["badge"] for r in render.live_badges(rows, 21)] == ["b20", "b15", "b10", "b5"]   # newest 4, newest first
    assert render.BADGE_FRAMES == 75                                                        # 2.5 s at 29.97 fps
    assert [r["badge"] for r in render.live_badges(rows, 5 + render.BADGE_FRAMES)] == ["b20", "b15", "b10"]
    assert render.live_badges(rows, 20 + render.BADGE_FRAMES) == []


def test_recent_markers_keep_the_last_four_of_six_seconds_and_fade_the_old_ones():
    items = [{"frame": f} for f in (0, 10, 20, 30, 40, 300)]
    shown = render.recent_markers(items, 40)
    assert [item["frame"] for item, _ in shown] == [10, 20, 30, 40]          # at most 4: the oldest one leaves
    assert all(opacity == 1.0 for _, opacity in shown)                       # all younger than 3 s: opaque
    late = render.recent_markers(items, 10 + 135)                            # bounce 10 is 4.5 s old
    assert [item["frame"] for item, _ in late][0] == 10 and late[0][1] == pytest.approx(0.5)
    assert [item["frame"] for item, _ in render.recent_markers(items, 200)] == [30, 40]   # 10, 20 are 6 s old
    assert render.recent_markers(items, 5)[-1][0]["frame"] == 0              # nothing from the future


def blank_frame_inputs(minimap_status: str):
    """One frame (clip frame 4) of synthetic overlay and events, with one player of the given minimap status."""
    overlay = {"ball": [[3, 960.0, 540.0, "detected"], [4, 970.0, 545.0, "interpolated"]],
               "players": [{"frame": 4, "players": [{"name": "team_A_left", "slot": "near_left",
                                                     "box": [600, 500, 700, 800], "foot_m": [3.0, 4.0],
                                                     "minimap": minimap_status}]}],
               "court": [{"frame": 0, "lines": [[100, 900, 1800, 900]]}]}
    rows = [{"frame": 4, "badge": "Bounce · abstained, leans IN 0.97", "kind": "bounce", "minimap": "abstain",
             "court_m": [7.0, 15.0], "position_px": [970.0, 545.0], "surface": "floor"}]
    return render.index_overlay(overlay), {"rows": rows, "calibrated": False}


def test_draw_frame_draws_on_a_blank_frame():
    index, events = blank_frame_inputs("shown")
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    render.draw_frame(image, index, events, 4, "Shot 001 · dev · frame 104")
    assert image[600, 640].any()                         # the court line at y = 900 * 2/3
    centre = render.px((970.0, 545.0))
    assert not image[centre[1], centre[0]].any()         # an interpolated ball is hollow: its centre stays empty
    assert image[centre[1], centre[0] + 7].any()         # ...and its 7 px ring is drawn
    # The event panel: one line above the sponsor boards, left side, its bottom at PANEL_BOTTOM
    # (rows 586-596 hold the line's capitals, above the synthetic court line at y 600).
    assert image[586:596, 40:300].any() and not image[render.PANEL_BOTTOM + 5:render.PANEL_BOTTOM + 40, 12:380].any()
    marker = (render.PANEL_LEFT + 14, render.PANEL_BOTTOM - render.PANEL_PAD_PX - 16)
    assert tuple(image[marker[1], marker[0]]) == render.KIND["bounce"]      # the bounce's marker colour
    player = render.court_to_minimap(3.0, 4.0)
    assert tuple(image[player[1], player[0]]) == render.TEAM["team_A"]      # the player's dot on the minimap
    bounce = render.court_to_minimap(7.0, 15.0)
    assert tuple(image[bounce[1], bounce[0]]) == render.BOUNCE["abstain"]   # the bounce's cross, far half


def test_minimap_leaves_out_players_the_build_hid():
    index, events = blank_frame_inputs("third_on_half")
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    render.draw_frame(image, index, events, 4, "")
    player = render.court_to_minimap(3.0, 4.0)
    assert tuple(image[player[1], player[0]]) == render.MINIMAP_BG


def test_title_card_size():
    card = render.title_card((1280, 720), "Rally 1 of 3 · shot 032", ["dev shot"])
    assert card.shape == (720, 1280, 3) and card.max() > 24
