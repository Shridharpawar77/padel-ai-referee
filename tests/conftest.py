"""Shared test helpers."""

import importlib.util
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"


def load_script(name: str):
    """Import scripts/<name>.py as a module, so tests can call its functions.

    scripts/ is not a package (each file is a CLI entry point), so a plain
    import does not work.
    """
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def broadcast_camera():
    """A synthetic camera like the Rotterdam main camera: 17.5 m behind the near
    baseline, 8.2 m up, centred, looking at the middle of the court, f = 2725 px."""
    import numpy as np

    from padel.court.camera import Camera

    centre = np.array([4.9, -17.5, 8.2])
    target = np.array([5.0, 10.0, 0.0])
    forward = (target - centre) / np.linalg.norm(target - centre)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    R = np.vstack([right, down, forward])          # rows: camera x, y, z axes in court coordinates
    return Camera(2725.0, R, -R @ centre)


def image_to_court_of(camera):
    """The floor homography (image px -> court m) of a camera: inverse of K [r1 r2 t]."""
    import numpy as np

    court_to_image = camera.K @ np.column_stack([camera.R[:, 0], camera.R[:, 1], camera.t])
    return np.linalg.inv(court_to_image / court_to_image[2, 2])
