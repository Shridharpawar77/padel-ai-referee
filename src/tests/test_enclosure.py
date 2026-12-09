"""A floor contact beyond a side wall becomes a contact on that wall (padel.events.enclosure)."""

import numpy as np

from conftest import broadcast_camera, image_to_court_of
from padel.events.enclosure import retype_outside_floor


def floor_contact_at(point_m) -> dict:
    """A floor contact whose ball pixel is the image of a floor point."""
    camera = broadcast_camera()
    pixel = camera.project(np.array([[point_m[0], point_m[1], 0.0]]))[0]
    return {"type": "floor", "side": "near", "ball_px": [float(pixel[0]), float(pixel[1])], "notes": []}


def test_floor_point_beyond_the_right_wall_becomes_a_wall_contact():
    camera = broadcast_camera()
    c = floor_contact_at((10.5, 5.0))
    assert retype_outside_floor(c, image_to_court_of(camera), camera, 4.0)
    assert c["type"] in ("glass", "mesh") and c["wall"] == "right"
    assert np.isclose(c["wall_point_m"][0], 10.0) and c["wall_point_m"][2] > 0
    assert c["floor_point_outside_m"][0] > 10.0 and "beyond the right wall" in c["notes"][0]


def test_floor_point_on_the_line_stays_a_floor_bounce():
    camera = broadcast_camera()
    c = floor_contact_at((10.01, 5.0))
    assert not retype_outside_floor(c, image_to_court_of(camera), camera, 4.0)
    assert c["type"] == "floor"


def test_only_floor_contacts_are_retyped():
    camera = broadcast_camera()
    c = {**floor_contact_at((11.0, 5.0)), "type": "racket"}
    assert not retype_outside_floor(c, image_to_court_of(camera), camera, 4.0)
