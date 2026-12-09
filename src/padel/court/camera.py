"""A pinhole camera recovered from one image-to-court homography, so 3D court points can be projected.

The floor homography only maps the plane z = 0. Walls, the net top and a
ball in the air need the full camera P = K [R | t]. For floor points,
P (X, Y, 0, 1) = K [r1 r2 t] (X, Y, 1), so the court-to-image homography G
(the inverse of our H) equals K [r1 r2 t] up to scale. With K known, r1, r2
and t follow; r3 = r1 x r2.

ASSUMPTIONS (LIMITATIONS.md): square pixels, zero skew, the principal point
at the image centre, and no lens distortion. Only the focal length f is
unknown, and the two rotation constraints (r1 . r2 = 0, |r1| = |r2|) each
give a linear equation in 1 / f^2, solved together by least squares.

Court frame (src/configs/court.yaml): x across (0 to 10 m), y along (0 to 20 m),
z up, origin at the near-left corner. Camera frame: x right, y down, z along
the optical axis. Pixels are 1920x1080 source pixels.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.optimize import least_squares

IMAGE_SIZE_PX = (1920, 1080)
PRINCIPAL_POINT_PX = (IMAGE_SIZE_PX[0] / 2, IMAGE_SIZE_PX[1] / 2)
COURT_WIDTH_M, COURT_LENGTH_M = 10.0, 20.0
# The refinement matches the camera to H on a floor grid of 1 m squares
# (231 points): dense enough to cover the court evenly, cheap to fit.
FLOOR_GRID_STEP_M = 1.0


@dataclass
class Camera:
    """K = [[f, 0, cx], [0, f, cy], [0, 0, 1]]; a court point X maps to camera coordinates R X + t."""

    f_px: float
    R: np.ndarray            # 3x3 rotation, court -> camera
    t: np.ndarray            # (3,) metres, the court origin in camera coordinates
    cx: float = PRINCIPAL_POINT_PX[0]
    cy: float = PRINCIPAL_POINT_PX[1]

    @property
    def K(self) -> np.ndarray:
        """The 3x3 intrinsic matrix."""
        return np.array([[self.f_px, 0.0, self.cx], [0.0, self.f_px, self.cy], [0.0, 0.0, 1.0]])

    @property
    def centre_m(self) -> np.ndarray:
        """The camera's position in court metres: -R^T t."""
        return -self.R.T @ self.t

    def project(self, points_m: np.ndarray) -> np.ndarray:
        """(N, 3) court points (m) -> (N, 2) image points (px)."""
        camera_xyz = np.asarray(points_m, dtype=float).reshape(-1, 3) @ self.R.T + self.t
        image = camera_xyz @ self.K.T
        return image[:, :2] / image[:, 2:3]

    def ray(self, point_px: tuple[float, float]) -> tuple[np.ndarray, np.ndarray]:
        """The viewing ray through an image point, in court metres: (origin, unit direction)."""
        direction_camera = np.array([(point_px[0] - self.cx) / self.f_px, (point_px[1] - self.cy) / self.f_px, 1.0])
        direction = self.R.T @ direction_camera
        return self.centre_m, direction / np.linalg.norm(direction)


def focal_length_px(court_to_image: np.ndarray, principal_point: tuple[float, float] = PRINCIPAL_POINT_PX) -> float:
    """f (px) from the two rotation constraints on the first two columns of K^-1 G, by least squares.

    With the principal point moved to the origin, K^-1 = diag(1/f, 1/f, 1),
    so for columns h1, h2 and w = 1/f^2:
      r1 . r2 = 0:        w (h1x h2x + h1y h2y) + h1z h2z = 0
      |r1|^2 = |r2|^2:    w (h1x^2 + h1y^2 - h2x^2 - h2y^2) + (h1z^2 - h2z^2) = 0
    """
    shift = np.array([[1.0, 0.0, -principal_point[0]], [0.0, 1.0, -principal_point[1]], [0.0, 0.0, 1.0]])
    G = shift @ court_to_image
    G = G / np.linalg.norm(G[:, :2])          # scale does not matter; this keeps the numbers near 1
    h1, h2 = G[:, 0], G[:, 1]
    a = np.array([h1[0] * h2[0] + h1[1] * h2[1], h1[0] ** 2 + h1[1] ** 2 - h2[0] ** 2 - h2[1] ** 2])
    b = np.array([h1[2] * h2[2], h1[2] ** 2 - h2[2] ** 2])
    w = -float(a @ b) / float(a @ a)
    if w <= 0:
        raise ValueError("the homography does not fit a camera with this principal point (1/f^2 <= 0)")
    return float(1.0 / np.sqrt(w))


def nearest_rotation(M: np.ndarray) -> np.ndarray:
    """The rotation matrix closest to M (Frobenius norm), through the SVD; det = +1."""
    U, _, Vt = np.linalg.svd(M)
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(U @ Vt))])
    return U @ D @ Vt


def closed_form_camera(image_to_court: np.ndarray) -> Camera:
    """Recover f, R and t from H (image px -> court m on the floor) in closed form.

    The scale of K^-1 G is the mean length of its first two columns. Its sign
    is chosen so the court lies in front of the camera (positive depth).
    """
    G = np.linalg.inv(image_to_court)
    f = focal_length_px(G)
    K_inv = np.linalg.inv(Camera(f, np.eye(3), np.zeros(3)).K)
    A = K_inv @ G
    scale = (np.linalg.norm(A[:, 0]) + np.linalg.norm(A[:, 1])) / 2
    if A[2, 2] < 0:                 # depth of the court origin must be positive
        scale = -scale
    r1, r2, t = A[:, 0] / scale, A[:, 1] / scale, A[:, 2] / scale
    R = nearest_rotation(np.column_stack([r1, r2, np.cross(r1, r2)]))
    return Camera(f, R, t)


def floor_grid_m(step_m: float = FLOOR_GRID_STEP_M) -> np.ndarray:
    """(N, 2) floor points covering the court, step_m apart, metres."""
    xs = np.arange(0.0, COURT_WIDTH_M + 1e-9, step_m)
    ys = np.arange(0.0, COURT_LENGTH_M + 1e-9, step_m)
    return np.array([(x, y) for y in ys for x in xs])


def homography_image(image_to_court: np.ndarray, points_m: np.ndarray) -> np.ndarray:
    """(N, 2) floor points (m) -> (N, 2) image px through the inverse of H."""
    mapped = np.column_stack([points_m, np.ones(len(points_m))]) @ np.linalg.inv(image_to_court).T
    return mapped[:, :2] / mapped[:, 2:3]


def camera_from_homography(image_to_court: np.ndarray) -> Camera:
    """The pinhole camera (fixed principal point) whose floor image best matches H.

    The closed form makes R exactly orthonormal, which moves the floor's
    image by up to about 25 px on this clip, because a fitted H has one more
    degree of freedom (8) than this camera (7). So the closed form is only
    the start: f, R and t are then refined by least squares on the pixel
    distance between the camera's and H's images of a floor grid (Zhang's
    method, with the principal point held fixed).
    """
    start = closed_form_camera(image_to_court)
    floor = floor_grid_m()
    target = homography_image(image_to_court, floor)
    floor_3d = np.column_stack([floor, np.zeros(len(floor))])

    def residuals(params: np.ndarray) -> np.ndarray:
        camera = Camera(params[0], cv2.Rodrigues(params[1:4])[0], params[4:7])
        return (camera.project(floor_3d) - target).ravel()

    rotation_vector = cv2.Rodrigues(start.R)[0].ravel()
    fitted = least_squares(residuals, np.concatenate([[start.f_px], rotation_vector, start.t]), method="lm").x
    return Camera(float(fitted[0]), cv2.Rodrigues(fitted[1:4])[0], fitted[4:7])


def floor_reprojection_px(camera: Camera, image_to_court: np.ndarray, points_m: np.ndarray | None = None) -> float:
    """Largest distance (px) between the camera's and H's images of floor points (default: the 1 m grid)."""
    points_m = floor_grid_m() if points_m is None else np.asarray(points_m, dtype=float).reshape(-1, 2)
    by_camera = camera.project(np.column_stack([points_m, np.zeros(len(points_m))]))
    return float(np.linalg.norm(by_camera - homography_image(image_to_court, points_m), axis=1).max())


def intersect_plane(origin: np.ndarray, direction: np.ndarray, normal: np.ndarray, offset: float) -> np.ndarray | None:
    """Point where a ray meets the plane normal . X = offset, or None if parallel or behind the origin."""
    denominator = float(normal @ direction)
    if abs(denominator) < 1e-12:
        return None
    distance = (offset - float(normal @ origin)) / denominator
    return origin + distance * direction if distance > 0 else None
