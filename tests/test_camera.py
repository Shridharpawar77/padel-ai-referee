"""Camera from a homography (padel.court.camera) and the 3D walls (padel.court.walls)."""

import cv2
import numpy as np
import pytest

from padel.court import walls
from padel.court.camera import (Camera, camera_from_homography, closed_form_camera, floor_grid_m,
                                floor_reprojection_px, focal_length_px, homography_image, intersect_plane)


def broadcast_camera() -> Camera:
    """A camera like the Rotterdam main camera: 17.5 m behind the near baseline, 8.2 m up, looking down the court."""
    centre = np.array([4.9, -17.5, 8.2])
    target = np.array([5.0, 10.0, 0.0])
    forward = (target - centre) / np.linalg.norm(target - centre)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    R = np.vstack([right, down, forward])          # rows: camera x, y, z axes in court coordinates
    return Camera(2725.0, R, -R @ centre)


def image_to_court_of(camera: Camera) -> np.ndarray:
    """The floor homography of a camera: inverse of K [r1 r2 t]."""
    court_to_image = camera.K @ np.column_stack([camera.R[:, 0], camera.R[:, 1], camera.t])
    return np.linalg.inv(court_to_image / court_to_image[2, 2])


def test_synthetic_camera_is_recovered_exactly():
    truth = broadcast_camera()
    H = image_to_court_of(truth)
    assert focal_length_px(np.linalg.inv(H)) == pytest.approx(truth.f_px, rel=1e-9)
    for recovered in (closed_form_camera(H), camera_from_homography(H)):
        assert recovered.f_px == pytest.approx(truth.f_px, rel=1e-6)
        assert recovered.R == pytest.approx(truth.R, abs=1e-6)
        assert recovered.centre_m == pytest.approx([4.9, -17.5, 8.2], abs=1e-4)
        assert np.linalg.det(recovered.R) == pytest.approx(1.0)


def test_floor_points_project_like_the_homography():
    H = image_to_court_of(broadcast_camera())
    camera = camera_from_homography(H)
    assert floor_reprojection_px(camera, H) < 1e-6
    corners = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 20.0], [0.0, 20.0]])
    projected = camera.project(np.column_stack([corners, np.zeros(4)]))
    assert projected == pytest.approx(homography_image(H, corners), abs=1e-6)


def test_noisy_homography_still_gives_a_close_camera():
    truth = broadcast_camera()
    floor = floor_grid_m(2.0)
    image = truth.project(np.column_stack([floor, np.zeros(len(floor))]))
    image += np.random.default_rng(0).normal(0.0, 1.0, image.shape)     # 1 px noise
    H, _ = cv2.findHomography(image, floor)
    camera = camera_from_homography(H)
    assert camera.f_px == pytest.approx(truth.f_px, rel=0.05)
    assert camera.centre_m == pytest.approx(truth.centre_m, abs=0.5)
    assert floor_reprojection_px(camera, H) < 5.0


def test_upward_axis_projects_upwards_in_the_image():
    camera = camera_from_homography(image_to_court_of(broadcast_camera()))
    floor, raised = camera.project(np.array([[5.0, 10.0, 0.0], [5.0, 10.0, 1.0]]))
    assert raised[1] < floor[1]        # z up -> smaller image y


def test_ray_through_a_projected_point_meets_its_wall():
    camera = camera_from_homography(image_to_court_of(broadcast_camera()))
    point = walls.wall_point("left", 3.0, 2.5)          # on the side wall x = 0
    origin, direction = camera.ray(tuple(camera.project(point[None])[0]))
    hit = intersect_plane(origin, direction, np.array([1.0, 0.0, 0.0]), 0.0)
    assert hit == pytest.approx(point, abs=1e-6)


def test_panels_follow_the_fip_layout():
    assert walls.panel_at("near_back", 5.0, 2.0).material == walls.GLASS
    assert walls.panel_at("far_back", 5.0, 3.5).material == walls.MESH
    assert walls.panel_at("left", 1.0, 2.5).material == walls.GLASS       # first step: glass to 3 m
    assert walls.panel_at("left", 3.0, 2.5).material == walls.MESH        # second step: glass to 2 m only
    assert walls.panel_at("right", 3.0, 1.5).material == walls.GLASS
    assert walls.panel_at("right", 18.5, 2.8).material == walls.GLASS     # mirrored at the far end
    assert walls.panel_at("left", 10.0, 1.0).material == walls.MESH       # centre: mesh from the floor
    assert walls.panel_at("left", 10.0, 3.5) is None                       # centre fence is 3 m high
    assert walls.panel_at("left", 5.0, 3.5).material == walls.MESH        # 4 m high near the ends


def test_panels_tile_each_side_wall_without_gaps():
    for wall in ("left", "right"):
        mine = [p for p in walls.panels() if p.wall == wall]
        floor_level = sorted(p.along for p in mine if p.height[0] == 0.0)
        assert floor_level[0][0] == 0.0 and floor_level[-1][1] == 20.0
        assert all(a[1] == pytest.approx(b[0]) for a, b in zip(floor_level, floor_level[1:]))


def test_net_top_sags_from_the_posts_to_the_centre():
    top = walls.net_top_points(21)
    assert top[0, 2] == pytest.approx(0.92) and top[-1, 2] == pytest.approx(0.92)
    assert top[10, 2] == pytest.approx(0.88)
    assert np.all(top[:, 1] == 10.0)


def test_distance_to_panel_edge():
    panel = walls.panel_at("left", 1.0, 2.5)
    assert walls.distance_to_panel_edge(panel, 1.0, 2.5) == pytest.approx(0.5)
