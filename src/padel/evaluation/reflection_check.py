"""Is a contact guess on the ball's reflection in the glass? A mirror test that needs no fitted flight.

The camera sees the ball's reflection at pixel q when the ray through q
meets a glass panel at W and the ray reflected there (the wall's normal
component flipped) passes through the real ball. So the real ball lies on
the reflected ray. Its image is a curve starting at q; if another raw ball
peak of the same frame (not q itself) lies within MIRROR_LINE_PX of that
curve, inside the court's enclosure, q is consistent with being a
reflection of it. C3's test (padel.ball.reflections) asks the stronger
question with the fitted 3D flight; this one works where no flight was fitted.
It is a consistency test: a stray peak near the curve also passes it.

The camera stands behind the near back wall, so that wall never mirrors the
ball for it (light from the ball reflects back into the court).

Units: metres, pixels (1920x1080).
"""

from __future__ import annotations

import math

import numpy as np

from padel.ball.reflections import glass_panel_at
from padel.court.camera import Camera, intersect_plane
from padel.court.walls import WALL_PLANES

MIRROR_WALLS = ("left", "right", "far_back")
MIRROR_LINE_PX = 8.0           # about two heatmap cells plus blur, as C3's 6 px radius plus a little for the line
SAME_PEAK_PX = 10.0            # a peak this close to q is q itself, not the real ball
STEP_M = 0.1                   # sampling of the reflected ray
ENCLOSURE_M = (0.0, 10.0, 0.0, 20.0, 0.0, 8.0)     # x, y, z ranges the real ball can be in


def reflected_ray_pixels(camera: Camera, q: tuple[float, float], wall: str) -> np.ndarray | None:
    """Image points of the ray reflected off a glass wall at q's ray, inside the enclosure; None if q's ray does
    not meet that wall's glass."""
    origin, direction = camera.ray(q)
    axis, value, _ = WALL_PLANES[wall]
    normal = np.zeros(3)
    normal[axis] = 1.0
    hit = intersect_plane(origin, direction, normal, value)
    if hit is None or glass_panel_at(wall, hit) is None:
        return None
    reflected = direction.copy()
    reflected[axis] = -reflected[axis]
    points = hit + np.arange(STEP_M, 30.0, STEP_M)[:, None] * reflected
    x0, x1, y0, y1, z0, z1 = ENCLOSURE_M
    inside = ((points[:, 0] >= x0) & (points[:, 0] <= x1) & (points[:, 1] >= y0) & (points[:, 1] <= y1)
              & (points[:, 2] >= z0) & (points[:, 2] <= z1))
    return camera.project(points[inside]) if inside.any() else None


def mirror_match(camera: Camera, q: tuple[float, float], peaks: list) -> dict | None:
    """The first wall and peak ((x, y, score)) that make q a reflection, or None."""
    for wall in MIRROR_WALLS:
        curve = reflected_ray_pixels(camera, q, wall)
        if curve is None:
            continue
        for peak in peaks:
            if math.dist(peak[:2], q) <= SAME_PEAK_PX:
                continue
            gap = float(np.min(np.hypot(*(curve - np.array(peak[:2])).T)))
            if gap <= MIRROR_LINE_PX:
                return {"wall": wall, "ball_px": [round(peak[0], 1), round(peak[1], 1)], "gap_px": round(gap, 1)}
    return None
