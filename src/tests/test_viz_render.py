"""The demo video's drawing rules (padel.viz.render) on synthetic data."""

import numpy as np
import pytest

from padel.viz import render


def test_the_video_is_drawn_at_the_source_size_with_the_720p_layout_scaled():
    assert render.OUTPUT_SIZE_PX == (1920, 1080)
    assert render.px((1920, 1080)) == (1920, 1080)
    assert render.ui(12) == 18 and render.PANEL_BOTTOM == 930       # the 720p layout, 1.5 times


def test_nearest_sample_holds_at_most_five_frames():
    samples = [{"frame": 0}, {"frame": 10}, {"frame": 40}]
    assert render.nearest_sample(samples, 4)["frame"] == 0
    assert render.nearest_sample(samples, 6)["frame"] == 10
    assert render.nearest_sample(samples, 25) is None          # 15 frames from both: no court drawn


def test_event_panel_keeps_the_newest_four_lines_newest_last_for_about_two_and_a_half_seconds():
    rows = [{"frame": f, "badge": f"b{f}"} for f in (0, 5, 10, 15, 20)] + [{"frame": 12, "badge": None}]
    rows.sort(key=lambda r: r["frame"])
    # Newest 4, newest last: drawn top to bottom, the newest sits on the panel's fixed bottom edge (session J).
    assert [r["badge"] for r in render.live_badges(rows, 21)] == ["b5", "b10", "b15", "b20"]
    assert render.BADGE_FRAMES == 75                                                        # 2.5 s at 29.97 fps
    assert [r["badge"] for r in render.live_badges(rows, 5 + render.BADGE_FRAMES)] == ["b10", "b15", "b20"]
    assert render.live_badges(rows, 20 + render.BADGE_FRAMES) == []


def test_a_new_tag_takes_the_bottom_line_on_its_own_frame():
    rows = [{"frame": f, "badge": f"b{f}"} for f in (0, 30, 60, 61)]
    for row in rows:
        assert render.live_badges(rows, row["frame"])[-1]["frame"] == row["frame"]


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
    """One frame (clip frame 4) of synthetic overlay and events, with one player of the given minimap status
    and a clean ball whose piece runs along y = 300 with its ring at clip frame 4."""
    curve = [[f, 900.0 + 10 * f, 300.0] for f in range(5)]
    overlay = {"ball": [[3, 960.0, 540.0, "detected"], [4, 970.0, 545.0, "interpolated"]],
               "players": [{"frame": 4, "players": [{"name": "team_A_left", "slot": "near_left",
                                                     "box": [600, 500, 700, 800], "foot_m": [3.0, 4.0],
                                                     "minimap": minimap_status}]}],
               "court": [{"frame": 0, "lines": [[100, 900, 1800, 900]]}],
               "ball_clean": {"pieces": [{"first": 0, "last": 4, "shown": True, "curve": curve}],
                              "ring": [[4, 940.0, 300.0, 1.0]], "bounces": []}}
    rows = [{"frame": 4, "badge": "Bounce · abstained, leans IN 0.97", "kind": "bounce", "minimap": "abstain",
             "court_m": [7.0, 15.0], "position_px": [970.0, 545.0], "surface": "floor"}]
    return render.index_overlay(overlay), {"rows": rows, "calibrated": False}


def test_draw_frame_draws_on_a_blank_frame():
    index, events = blank_frame_inputs("shown")
    image = np.zeros((1080, 1920, 3), dtype=np.uint8)
    render.draw_frame(image, index, events, 4, "Shot 001 · dev · frame 104", 29.97)
    assert image[900, 960].any()                         # the court line at y = 900
    assert not image[545, 970].any()                     # the raw track point is not drawn (the page's raw switch)
    assert image[300, 935].any()                         # the fitted trail along y = 300
    # The ring: drawn at its radius, hollow inside (7 px above the curve is inside the ring and off the trail).
    assert image[300, 940 + render.RING_RADIUS_PX].any() and not image[300 - 7, 940].any()
    # The event panel: one line above the sponsor boards, left side, its bottom at PANEL_BOTTOM
    # (rows 879-894 hold the line's capitals, above the synthetic court line at y 900).
    assert image[879:894, 60:450].any() and not image[render.PANEL_BOTTOM + 8:render.PANEL_BOTTOM + 60, 18:570].any()
    marker = (render.PANEL_LEFT + render.ui(14), render.PANEL_BOTTOM - render.PANEL_PAD_PX - render.ui(16))
    assert tuple(image[marker[1], marker[0]]) == render.KIND["bounce"]      # the bounce's marker colour
    player = render.court_to_minimap(3.0, 4.0)
    assert tuple(image[player[1], player[0]]) == render.TEAM["team_A"]      # the player's dot on the minimap
    bounce = render.court_to_minimap(7.0, 15.0)
    assert tuple(image[bounce[1], bounce[0]]) == render.BOUNCE["abstain"]   # the bounce's cross, far half


def test_trail_fades_out_and_starts_nowhere_before_its_piece():
    index, events = blank_frame_inputs("shown")
    late = np.zeros((1080, 1920, 3), dtype=np.uint8)
    render.draw_trail(late, index["pieces"], 4 + 20, 29.97)                  # 0.67 s later: past the 0.35 s trail
    assert not late.any()
    early = np.zeros((1080, 1920, 3), dtype=np.uint8)
    render.draw_trail(early, index["pieces"], 0, 29.97)                      # one point: no segment yet
    assert not early.any()


def test_bounce_mark_is_drawn_for_about_a_second():
    marks = [{"frame": 10, "colour": "in", "px": [[900.0, 600.0], [960.0, 590.0], [1020.0, 600.0], [960.0, 610.0]]}]
    for frame, drawn in ((9, False), (10, True), (39, True), (40, False)):
        image = np.zeros((1080, 1920, 3), dtype=np.uint8)
        render.draw_bounce_marks(image, marks, frame)
        assert image.any() == drawn, frame


def test_minimap_leaves_out_players_the_build_hid():
    index, events = blank_frame_inputs("third_on_half")
    image = np.zeros((1080, 1920, 3), dtype=np.uint8)
    render.draw_frame(image, index, events, 4, "", 29.97)
    player = render.court_to_minimap(3.0, 4.0)
    assert tuple(image[player[1], player[0]]) == render.MINIMAP_BG


def test_title_card_size():
    card = render.title_card((1920, 1080), "Rally 1 of 3 · shot 032", ["dev shot"])
    assert card.shape == (1080, 1920, 3) and card.max() > 24
