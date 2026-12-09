"""Tests for padel.viz.view3d (session I): the 3D view's court in metres and the clip's cameras."""

import numpy as np

import padel.viz.view3d as v3
from padel.court.camera import Camera


def test_the_floor_lines_lie_on_the_floor_and_include_the_outline():
    lines = v3.floor_lines()
    assert all(point[2] == 0.0 for line in lines for point in line)
    assert [[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]] in lines            # the near back wall's foot
    assert [[0.0, 3.05, 0.0], [10.0, 3.05, 0.0]] in lines          # the near service line, 6.95 m from the net


def test_the_net_is_0_92_m_at_the_posts_and_0_88_m_at_the_centre():
    assert v3.net_line() == [[0.0, 10.0, 0.92], [5.0, 10.0, 0.88], [10.0, 10.0, 0.92]]


def test_every_panel_is_a_vertical_rectangle_of_glass_or_mesh():
    panels = v3.enclosure()["panels"]
    assert {p["material"] for p in panels} == {"glass", "mesh"}
    for panel in panels:
        corners = np.array(panel["corners_m"])
        assert corners.shape == (4, 3)
        assert np.ptp(corners[:, 0]) == 0 or np.ptp(corners[:, 1]) == 0     # on one wall plane
        assert corners[:, 2].max() <= 4.0                                    # the enclosure is 4 m high


def test_clip_cameras_keeps_the_clip_samples_in_clip_frames(monkeypatch):
    cam = Camera(2700.0, np.eye(3), np.array([-5.0, 2.0, 18.0]))
    monkeypatch.setattr(v3, "load_cameras", lambda shot_id: (np.array([90, 100, 110, 250]), [cam] * 4))
    clip = {"shot_id": 18, "source_start_frame": 100, "n_frames": 150}
    cameras = v3.clip_cameras(clip)
    assert [c["frame"] for c in cameras] == [0, 10]
    assert cameras[0]["f_px"] == 2700.0 and cameras[0]["t"] == [-5.0, 2.0, 18.0] and cameras[0]["R"][0] == [1, 0, 0]
