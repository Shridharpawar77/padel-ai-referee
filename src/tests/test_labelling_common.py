"""Tests for the shared labelling-tool logic: key codes, click mapping, frame cache."""

import cv2
import numpy as np
import pytest

from padel.labelling.frames import FrameCache
from padel.labelling.keys import key_name
from padel.labelling.view import (MAGNIFIER_FACTOR, MAGNIFIER_SOURCE_PX, PANEL_WIDTH_PX, FrameView,
                                  display_to_source, magnifier_origin, magnifier_to_source,
                                  source_to_display, source_to_magnifier)


# ------------------------------------------------------------------ keys

@pytest.mark.parametrize("code, name", [
    (63234, "left"), (65361, "left"), (2424832, "left"),        # macOS, Linux, Windows
    (63235, "right"), (65363, "right"), (2555904, "right"),
    (127, "backspace"), (8, "backspace"), (65288, "backspace"),
    (13, "enter"), (9, "tab"), (32, "space"), (27, "esc"),
    (ord("a"), "a"), (ord(","), ","), (ord("]"), "]"), (ord("1"), "1"),
    (0x100000 | ord("d"), "d"),                                  # Linux with NumLock on
    (-1, None), (0, None),
])
def test_key_names(code, name):
    assert key_name(code) == name


# ------------------------------------------------------------- mapping

def test_display_mapping_round_trips():
    scale = 1120 / 1920
    for x, y in [(0.0, 0.0), (959.5, 540.25), (1919.0, 1079.0)]:
        assert display_to_source(*source_to_display(x, y, scale), scale) == pytest.approx((x, y))


def test_click_lands_on_the_source_pixel_the_display_shows():
    # One bright source pixel; after cv2.resize the brightest display pixel,
    # mapped back, must be within half a display pixel of it.
    scale = 1120 / 1920
    frame = np.zeros((1080, 1920), np.uint8)
    frame[777, 1234] = 255
    display = cv2.resize(frame, (1120, 630), interpolation=cv2.INTER_AREA)
    v, u = np.unravel_index(np.argmax(display), display.shape)
    x, y = display_to_source(u, v, scale)
    assert abs(x - 1234) <= 0.5 / scale and abs(y - 777) <= 0.5 / scale


def test_at_scale_one_the_mapping_is_the_identity():
    assert display_to_source(10, 20, 1.0) == (10.0, 20.0)


def test_magnifier_mapping_round_trips_and_is_sub_pixel():
    origin = (400, 300)
    assert magnifier_to_source(*source_to_magnifier(431.25, 310.5, origin), origin) == pytest.approx((431.25, 310.5))
    # The 4 magnifier pixels of source pixel 400 map to 400 -/+ 3/8.
    assert magnifier_to_source(0, 0, origin)[0] == pytest.approx(400 - 0.375)
    assert magnifier_to_source(3, 0, origin)[0] == pytest.approx(400 + 0.375)


def test_magnifier_stays_inside_the_frame():
    assert magnifier_origin((5, 5), (1080, 1920)) == (0, 0)
    assert magnifier_origin((1919, 1079), (1080, 1920)) == (1920 - MAGNIFIER_SOURCE_PX, 1080 - MAGNIFIER_SOURCE_PX)


def test_frame_view_routes_clicks_by_region():
    view = FrameView(1920, 1080, 1120)
    view.on_mouse_move(560, 315)                         # over the frame: magnifier follows
    assert view.magnifier_centre == pytest.approx(display_to_source(560, 315, view.scale))
    centre = view.magnifier_centre
    view.on_mouse_move(1120 + 10, 10)                    # over the panel: magnifier stays
    assert view.magnifier_centre == centre
    in_frame = view.canvas_to_source(100, 100)
    in_magnifier = view.canvas_to_source(1120 + 2 * MAGNIFIER_FACTOR, 0)
    assert in_frame == pytest.approx(display_to_source(100, 100, view.scale))
    assert in_magnifier == pytest.approx(magnifier_to_source(2 * MAGNIFIER_FACTOR, 0, view.origin()))
    assert view.canvas_to_source(1120 + 5, PANEL_WIDTH_PX + 5) is None   # panel text area


def test_edge_clicks_are_clamped_into_the_frame():
    # Magnifier at the top-left corner: its first pixel maps to -0.375 px, outside the frame.
    view = FrameView(1920, 1080, 1120)
    view.on_mouse_move(0, 0)
    assert view.canvas_to_source(1120, 0) == (0.0, 0.0)
    assert view.canvas_to_source(1119, 629)[0] <= 1919.0


def test_compose_has_room_for_frame_panel_and_status():
    view = FrameView(1920, 1080, 1120)
    frame = np.zeros((1080, 1920, 3), np.uint8)
    canvas = view.compose(view.scaled_frame(frame), view.magnifier(frame), ["a", "b"], ["status"])
    assert canvas.shape[1] == 1120 + PANEL_WIDTH_PX and canvas.shape[0] > 630


# --------------------------------------------------------------- frames

def fake_video(n_frames):
    """A read_range over a fake video whose frame i is filled with the value i."""
    calls = []

    def read_range(start, end):
        calls.append((start, end))
        for i in range(start, min(end, n_frames)):
            yield i, np.full((2, 2, 3), i % 256, np.uint8)
    return read_range, calls


def test_cache_decodes_windows_and_steps_forward_without_redecoding_behind():
    read_range, calls = fake_video(1000)
    cache = FrameCache(read_range, capacity=20, behind=5, ahead=10)
    assert cache.get(100)[0, 0, 0] == 100
    assert calls == [(95, 110)]
    for i in range(95, 110):           # all cached: no new decode
        cache.get(i)
    assert len(calls) == 1
    cache.get(110)                     # moving forward: decode ahead only
    assert calls[-1] == (110, 120)
    assert len(cache.frames) <= 20


def test_cache_raises_past_the_end():
    read_range, _ = fake_video(10)
    with pytest.raises(IndexError):
        FrameCache(read_range, capacity=20, behind=5, ahead=10).get(50)
