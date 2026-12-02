"""Reflections of the ball in the glass walls, found from the ball's fitted 3D flight.

Glass is a mirror. The camera sees the ball's reflection in a glass panel
where the ball's mirror image (the 3D point reflected through the wall's
plane) projects, provided that
- the camera and the ball are on the same side of the wall (the camera
  stands behind the near back wall, so it never sees the ball mirrored in
  that wall: light from the ball reflects off it back into the court), and
- the reflection point, where the camera's line to the mirror image crosses
  the wall, lies on a glass panel (mesh does not mirror).
A ball candidate (rank 1 to 3) within MIRROR_RADIUS_PX of such a projected
mirror image, and not on the ball itself, is a reflection.

The image line through the ball and its mirror image runs through the
vanishing point of the wall's normal (the 3D line between them is parallel
to the normal); line_angle_deg measures how well a found pair agrees.

Units: metres, pixels (1920x1080), frames.
"""

from __future__ import annotations

import math

import numpy as np

from padel.ball import flight as fl
from padel.court import walls

# The brief: about 6 px, two heatmap cells (3.75 px each) plus a little blur.
MIRROR_RADIUS_PX = 6.0
# A candidate this close to the ball's own projected position is the ball,
# not its reflection (near a wall the two images meet).
BALL_RADIUS_PX = 6.0
# The test only runs where the mirror image lies at least this far from the
# ball's projected image. Closer, the fitted ball can be a few pixels off and
# the real ball then sits on its own mirror image: on dev shots 2 (frame 501)
# and 77 (frame 23727) the ball beside the far glass was rejected as its own
# reflection before this rule.
MIN_SEPARATION_PX = 3 * MIRROR_RADIUS_PX
WALL_NORMALS = {"near_back": np.array([0.0, 1.0, 0.0]), "far_back": np.array([0.0, 1.0, 0.0]),
                "left": np.array([1.0, 0.0, 0.0]), "right": np.array([1.0, 0.0, 0.0])}


def mirror(points: np.ndarray, wall: str) -> np.ndarray:
    """(N, 3) points reflected through a wall's plane."""
    axis, value, _ = walls.WALL_PLANES[wall]
    mirrored = np.array(points, dtype=float, copy=True)
    mirrored[:, axis] = 2 * value - mirrored[:, axis]
    return mirrored


def glass_panel_at(wall: str, point: np.ndarray) -> walls.Panel | None:
    """The glass panel of a wall holding a point on its plane, or None (mesh, or off the wall)."""
    panel = walls.panel_at(wall, float(point[walls.WALL_PLANES[wall][2]]), float(point[2]))
    return panel if panel is not None and panel.material == walls.GLASS else None


def reflection_point(centre: np.ndarray, ball: np.ndarray, wall: str) -> np.ndarray | None:
    """Where the camera's line to the ball's mirror image crosses the wall, or None if the camera cannot
    see the ball mirrored in it: the ball must be on the court side of the wall, and so must the camera
    (from behind the wall, the reflection faces away)."""
    axis, value, _ = walls.WALL_PLANES[wall]
    inward = 1.0 if value == 0.0 else -1.0          # the court lies at larger x or y than walls at 0
    if (centre[axis] - value) * inward <= 0 or (ball[axis] - value) * inward <= 0:
        return None
    image = mirror(ball[None], wall)[0]
    s = (value - centre[axis]) / (image[axis] - centre[axis])
    return centre + s * (image - centre)


def mirror_pixels(path: np.ndarray, P: np.ndarray, wall: str) -> list[tuple[np.ndarray, walls.Panel] | None]:
    """Per frame, (pixel of the ball's mirror image, glass panel) where the camera can see it; else None.

    path: (N, 3) ball positions; P: (N, 3, 4) cameras of the same frames.
    """
    found = []
    mirrored = mirror(path, wall)
    pixels = fl.project(P, mirrored)
    for i in range(len(path)):
        point = reflection_point(fl.camera_centre(P[i]), path[i], wall)
        panel = glass_panel_at(wall, point) if point is not None else None
        found.append((pixels[i], panel) if panel is not None else None)
    return found


def reflections_of(frames: np.ndarray, path: np.ndarray, P: np.ndarray, candidates: dict[int, list]) -> list[dict]:
    """Candidates that sit on the ball's mirror image in a glass panel, over the frames of one flight.

    candidates: {frame: [(x, y, score), ...]} (rank order). Returns one dict
    per reflection: frame, rank, pixel, score, wall, panel, distance to the
    mirror image, and the ball's own projected pixel.
    """
    ball_pixels = fl.project(P, path)
    found = []
    for wall in WALL_NORMALS:
        for i, hit in enumerate(mirror_pixels(path, P, wall)):
            if hit is None:
                continue
            mirror_px, panel = hit
            if math.hypot(*(mirror_px - ball_pixels[i])) < MIN_SEPARATION_PX:
                continue
            for rank, (x, y, score) in enumerate(candidates.get(int(frames[i]), []), start=1):
                to_mirror = math.hypot(x - mirror_px[0], y - mirror_px[1])
                to_ball = math.hypot(x - ball_pixels[i][0], y - ball_pixels[i][1])
                if to_mirror <= MIRROR_RADIUS_PX and to_ball > BALL_RADIUS_PX:
                    found.append({"frame": int(frames[i]), "rank": rank, "x": x, "y": y, "score": score,
                                  "wall": wall, "panel_along_m": list(panel.along), "panel_height_m": list(panel.height),
                                  "mirror_px": fl.rounded(mirror_px, 1), "distance_px": round(to_mirror, 2),
                                  "ball_px": fl.rounded(ball_pixels[i], 1)})
    return found


def vanishing_point(P: np.ndarray, wall: str) -> np.ndarray:
    """Image point (homogeneous, 3) of the direction of a wall's normal: P (n, 0)."""
    return P[:, :3] @ WALL_NORMALS[wall]


def line_angle_deg(P: np.ndarray, wall: str, ball_px, reflection_px) -> float | None:
    """Angle (degrees) between the line ball -> reflection and the line ball -> the normal's vanishing point.

    0 means the pair lines up with the vanishing point, as a true mirror pair
    must. None when the two pixels are under 2 px apart (no direction).
    """
    a = np.subtract(reflection_px, ball_px)
    if np.linalg.norm(a) < 2.0:
        return None
    v = vanishing_point(P, wall)
    # Direction from the ball towards the vanishing point, also when it lies at infinity (v[2] ~ 0).
    b = v[:2] - np.asarray(ball_px) * v[2]
    cosine = abs(float(a @ b)) / (np.linalg.norm(a) * np.linalg.norm(b))
    return math.degrees(math.acos(min(1.0, cosine)))
