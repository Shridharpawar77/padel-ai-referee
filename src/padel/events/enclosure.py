"""A floor bounce cannot land outside the enclosure: a "floor" contact beyond a side wall is a side-wall contact.

Padel courts are closed by walls on all four sides (FIP), so the floor ends
at the side walls' lines. A floor contact whose point lies beyond a side
wall's line by more than OUTSIDE_SIGMAS standard deviations of the point is
the ball touching that wall above the floor: an airborne ball maps further
from the camera than it is, and near a side wall that is outwards (demo
report: dev shot 30, frame 8676, the ball on the left side wall by the net
post, placed at x = -0.27 m). It is retyped as a contact on that wall, glass
or mesh by the panel the ball's image ray meets there, and it no longer
gets an in/out call. The back walls are left to the existing rules (the
near back glass and the floor look alike from this camera).

Units: metres (court), pixels (1920x1080).
"""

from __future__ import annotations

from padel.court.camera import Camera
from padel.events.contact_type import WIDTH_M, side_of_y, wall_contact_point
from padel.events.in_out import apply_homography, court_sigma
from padel.events.rally_builder import contact_sigma_px, landing_sigma_m

# Two standard deviations beyond the line (one-sided 2.3%): a point on the
# line, or just past it within its error, stays a floor bounce and its
# in/out call says how sure it is.
OUTSIDE_SIGMAS = 2.0


def floor_point_and_sigma(c: dict, H, sigma_px: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """A floor contact's court point (m) and its sigma (m): the flight's landing point where one is used,
    else the ball pixel through the homography (the same point and error its in/out call uses)."""
    if c.get("landing_m") is not None:
        return tuple(c["landing_m"]), landing_sigma_m(c, H, 1.0)
    pixel = tuple(c["ball_px"])
    return apply_homography(H, pixel), court_sigma(H, pixel, contact_sigma_px(c, sigma_px, 1.0))


def outside_side_wall(point_m, sigma_m) -> str | None:
    """"left" or "right" if the point lies beyond that side wall's line by OUTSIDE_SIGMAS sigmas, else None."""
    x, sigma_x = point_m[0], sigma_m[0]
    if x + OUTSIDE_SIGMAS * sigma_x < 0.0:
        return "left"
    if x - OUTSIDE_SIGMAS * sigma_x > WIDTH_M:
        return "right"
    return None


def retype_outside_floor(c: dict, H, camera: Camera | None, sigma_px: float) -> bool:
    """Retype a floor contact beyond a side wall as a contact on that wall; True if it was retyped.

    The material is that of the panel where the ball's image ray meets the
    wall's plane ("other" without a camera, or when the ray meets the wall
    above its top).
    """
    if c["type"] != "floor" or H is None:
        return False
    point, sigma = floor_point_and_sigma(c, H, sigma_px)
    wall = outside_side_wall(point, sigma)
    if wall is None:
        return False
    on_wall = wall_contact_point(camera, c["ball_px"], wall) if camera is not None else \
        {"wall_point_m": None, "material": None, "panel_edge_m": None}
    for key in ("landing_m", "landing_cov_m2", "point_m"):
        c.pop(key, None)
    c.update(on_wall, type=on_wall["material"] or "other", wall=wall, near_wall=True,
             side=side_of_y(on_wall["wall_point_m"][1] if on_wall["wall_point_m"] else point[1]),
             floor_point_outside_m=[round(point[0], 3), round(point[1], 3)])
    c["notes"] = c.get("notes", []) + [f"floor point x {point[0]:.2f} m is beyond the {wall} wall: "
                                       f"retyped as a contact on that wall"]
    return True
