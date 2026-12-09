"""The flight-free mirror test (padel.evaluation.reflection_check) on the synthetic broadcast camera."""

import numpy as np

from conftest import broadcast_camera
from padel.evaluation.reflection_check import mirror_match


def test_a_peak_at_the_mirror_image_makes_the_guess_a_reflection():
    camera = broadcast_camera()
    # 0.5 m from the left wall near the far corner: the camera's line to its mirror image meets the
    # left wall at y 16.1 m, z 1.7 m, on the glass (glass from y 16 m, 2 m high there).
    ball = np.array([[0.5, 19.5, 1.0]])
    mirror = ball.copy()
    mirror[0, 0] = -ball[0, 0]                         # its image in the left wall
    q = tuple(camera.project(mirror)[0])
    real = tuple(camera.project(ball)[0])
    found = mirror_match(camera, q, [(real[0], real[1], 0.8)])
    assert found is not None and found["wall"] == "left"


def test_no_other_peak_or_a_peak_off_the_curve_is_not_a_reflection():
    camera = broadcast_camera()
    q = tuple(camera.project(np.array([[-1.0, 15.0, 1.0]]))[0])
    assert mirror_match(camera, q, []) is None
    assert mirror_match(camera, q, [(q[0] + 4.0, q[1], 0.9)]) is None          # q itself
    assert mirror_match(camera, q, [(q[0] + 400.0, q[1] - 300.0, 0.9)]) is None
