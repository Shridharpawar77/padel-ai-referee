"""The demo video's drawing rules (padel.viz.render) on synthetic data."""

import numpy as np

from padel.viz import render


def test_source_pixels_scale_to_720p():
    assert render.px((1920, 1080)) == (1280, 720)
    assert render.px((300, 150)) == (200, 100)


def test_nearest_sample_holds_at_most_five_frames():
    samples = [{"frame": 0}, {"frame": 10}, {"frame": 40}]
    assert render.nearest_sample(samples, 4)["frame"] == 0
    assert render.nearest_sample(samples, 6)["frame"] == 10
    assert render.nearest_sample(samples, 25) is None          # 15 frames from both: no court drawn


def test_badges_last_about_a_second_and_keep_the_newest():
    rows = [{"frame": f, "badge": f"b{f}"} for f in (0, 5, 10, 15)] + [{"frame": 12, "badge": None}]
    rows.sort(key=lambda r: r["frame"])
    assert [r["badge"] for r in render.live_badges(rows, 16)] == ["b5", "b10", "b15"]   # newest 3
    assert [r["badge"] for r in render.live_badges(rows, render.BADGE_FRAMES)] == ["b5", "b10", "b15"]
    assert render.live_badges(rows, 15 + render.BADGE_FRAMES) == []


def test_draw_frame_draws_on_a_blank_frame():
    overlay = {"ball": [[3, 960.0, 540.0, "detected"], [4, 970.0, 545.0, "interpolated"]],
               "players": [{"frame": 4, "players": [{"name": "team_A_left", "slot": "near_left",
                                                     "box": [600, 500, 700, 800], "foot_m": [3.0, 4.0]}]}],
               "court": [{"frame": 0, "lines": [[100, 900, 1800, 900]]}]}
    rows = [{"frame": 4, "badge": "Bounce · abstained (leaning IN 0.97, uncalibrated)", "minimap": "abstain",
             "court_m": [3.0, 4.0], "position_px": [970.0, 545.0], "surface": "floor"}]
    image = np.zeros((720, 1280, 3), dtype=np.uint8)
    render.draw_frame(image, render.index_overlay(overlay), rows, 4, "Shot 001 · dev · frame 104")
    assert image[600, 640].any()                         # the court line at y = 900 * 2/3
    centre = render.px((970.0, 545.0))
    assert not image[centre[1], centre[0]].any()         # an interpolated ball is hollow: its centre stays empty
    assert image[centre[1], centre[0] + 7].any()         # ...and its 7 px ring is drawn
    assert image[700:715, 20:200].any()                  # the badge, bottom left


def test_title_card_size():
    card = render.title_card((1280, 720), "Rally 1 of 3 · shot 032", ["dev shot"])
    assert card.shape == (720, 1280, 3) and card.max() > 24
