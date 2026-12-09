"""The court's walls and net in 3D (src/configs/court.yaml, "3D structure"), in court metres.

Four walls, each a vertical plane: near_back (y = 0), far_back (y = 20),
left (x = 0) and right (x = 10). A point on a wall is given by `along`
(metres along the wall: x for the back walls, y for the side walls) and z
(height). Each wall is cut into rectangular panels of glass or mesh.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from padel.court.model import load_court

GLASS, MESH = "glass", "mesh"
# wall name -> (axis fixed by the plane: 0 = x, 1 = y; its value in metres; axis that runs along the wall)
WALL_PLANES = {"near_back": (1, 0.0, 0), "far_back": (1, 20.0, 0), "left": (0, 0.0, 1), "right": (0, 10.0, 1)}


@dataclass(frozen=True)
class Panel:
    """One rectangle of one material on one wall: along and height ranges in metres."""

    wall: str
    material: str
    along: tuple[float, float]
    height: tuple[float, float]


def stacked(wall: str, along: tuple[float, float], glass_height: float, total_height: float) -> list[Panel]:
    """Glass from the floor to glass_height, then mesh up to total_height (either part may be empty)."""
    panels = []
    if glass_height > 0:
        panels.append(Panel(wall, GLASS, along, (0.0, glass_height)))
    if total_height > glass_height:
        panels.append(Panel(wall, MESH, along, (glass_height, total_height)))
    return panels


def side_wall_panels(wall: str, cfg: dict, length_m: float) -> list[Panel]:
    """A side wall's panels: the stepped sections from each back wall, mirrored, and the centre."""
    panels, start = [], 0.0
    for section in cfg["side_sections_from_back"]:
        for along in ((start, start + section["length_m"]), (length_m - start - section["length_m"], length_m - start)):
            panels += stacked(wall, along, section["glass_height_m"], section["total_height_m"])
        start += section["length_m"]
    centre = cfg["side_centre"]
    return panels + stacked(wall, (start, length_m - start), centre["glass_height_m"], centre["total_height_m"])


def panels() -> list[Panel]:
    """Every glass and mesh panel of the enclosure."""
    court = load_court()
    cfg = court["walls"]
    result = []
    for wall in ("near_back", "far_back"):
        result += stacked(wall, (0.0, court["width_m"]), cfg["back"]["glass_height_m"], cfg["back"]["total_height_m"])
    for wall in ("left", "right"):
        result += side_wall_panels(wall, cfg, court["length_m"])
    return result


def wall_point(wall: str, along: float, z: float) -> np.ndarray:
    """The 3D court point (m) at `along` metres along a wall and height z."""
    fixed_axis, value, along_axis = WALL_PLANES[wall]
    point = np.zeros(3)
    point[fixed_axis], point[along_axis], point[2] = value, along, z
    return point


def panel_corners(panel: Panel) -> np.ndarray:
    """(4, 3) corners of a panel, going round."""
    (a0, a1), (z0, z1) = panel.along, panel.height
    return np.array([wall_point(panel.wall, a, z) for a, z in ((a0, z0), (a1, z0), (a1, z1), (a0, z1))])


def wall_extent(wall: str) -> tuple[float, float, float]:
    """(along length, lowest top height, highest top height) of a wall, metres."""
    mine = [p for p in panels() if p.wall == wall]
    return max(p.along[1] for p in mine), min(p.height[1] for p in mine), max(p.height[1] for p in mine)


def panel_at(wall: str, along: float, z: float) -> Panel | None:
    """The panel holding a point of a wall, or None if the point is off the enclosure."""
    return next((p for p in panels() if p.wall == wall and p.along[0] <= along <= p.along[1]
                 and p.height[0] <= z <= p.height[1]), None)


def distance_to_panel_edge(panel: Panel, along: float, z: float) -> float:
    """Metres from a point inside a panel to its nearest edge: small means the material call is shaky."""
    return min(along - panel.along[0], panel.along[1] - along, z - panel.height[0], panel.height[1] - z)


def net_top_points(count: int = 21) -> np.ndarray:
    """(count, 3) points along the net's top, sagging from the posts to the centre.

    A tensioned cable sags close to a parabola: height = centre + (post -
    centre) * ((x - 5) / 5)^2, so 0.92 m at the posts and 0.88 m at x = 5.
    """
    court, net = load_court(), load_court()["net"]
    half = court["width_m"] / 2
    x = np.linspace(0.0, court["width_m"], count)
    z = net["centre_height_m"] + (net["post_height_m"] - net["centre_height_m"]) * ((x - half) / half) ** 2
    return np.column_stack([x, np.full(count, court["net_y_m"]), z])
