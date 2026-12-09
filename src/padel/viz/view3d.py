"""The data the page's 3D view draws (session I): the enclosure in court metres and the clip's fitted cameras.

Display only. The flights, the inferred arcs and the contacts the 3D view draws
are the side view's (overlay.json's "flights" and "side_view", events.json's
rows), with the same rules; this block adds what the side view did not need:
- the court's floor lines, the net and every glass and mesh panel in 3D
  (src/configs/court.yaml through padel.court.model and padel.court.walls);
- the clip's ok camera samples (src/scripts/build_cameras.py: square pixels, zero
  skew, principal point at the image centre), so the "broadcast camera" view
  projects through the camera fitted nearest the current frame and the court
  lines up with the video.

Coordinates: court metres, x across (0 to 10), y along (0 to 20, the near end
at y = 0), z up. Camera samples: clip frames; R maps court to camera
coordinates and t is the court origin in camera coordinates (metres), as in
padel.court.camera.Camera.
"""

from __future__ import annotations

import numpy as np

from padel.court.camera import IMAGE_SIZE_PX, PRINCIPAL_POINT_PX
from padel.court.model import load_court
from padel.court.walls import panel_corners, panels
from padel.io.derived import load_cameras

DIGITS = 4          # R and t rounded for the page: 1e-4 m and 1e-4 of a rotation entry move a point < 1 px


def floor_lines() -> list[list[list[float]]]:
    """Each painted floor line and the court's outline as [[x, y, 0], [x, y, 0]] (m)."""
    court = load_court()
    marks = court["landmarks"]
    return [[[*marks[line["from"]], 0.0], [*marks[line["to"]], 0.0]]
            for name, line in court["lines"].items() if line["painted"] or name.endswith("wall")]


def net_line() -> list[list[float]]:
    """The net's top, post to post through the centre: [[x, y, z], ...] (m); 0.92 m at the posts, 0.88 m at the
    centre (FIP rules, src/configs/court.yaml)."""
    court = load_court()
    y, net = court["net_y_m"], court["net"]
    return [[0.0, y, net["post_height_m"]], [court["width_m"] / 2, y, net["centre_height_m"]],
            [court["width_m"], y, net["post_height_m"]]]


def enclosure() -> dict:
    """The court for the 3D view: floor lines, the net's top and every wall panel's corners (m)."""
    walls = [{"material": p.material, "corners_m": panel_corners(p).round(3).tolist()} for p in panels()]
    return {"floor_lines_m": floor_lines(), "net_m": net_line(), "panels": walls}


def clip_cameras(clip: dict) -> list[dict]:
    """The ok camera samples inside a clip: [{frame (clip), f_px, R (3x3), t (3,)}], frames in order."""
    start, n = clip["source_start_frame"], clip["n_frames"]
    frames, cameras = load_cameras(clip["shot_id"])
    return [{"frame": int(frame - start), "f_px": round(float(cam.f_px), 1), "R": cam.R.round(DIGITS).tolist(),
             "t": np.asarray(cam.t).round(DIGITS).tolist()}
            for frame, cam in zip(frames, cameras) if start <= frame < start + n]


def view3d_block(clip: dict) -> dict:
    """overlay.json's "view3d" block: the enclosure, the clip's cameras and the image size they project to."""
    return {**enclosure(), "cameras": clip_cameras(clip), "principal_point_px": list(PRINCIPAL_POINT_PX),
            "image_size_px": list(IMAGE_SIZE_PX)}
