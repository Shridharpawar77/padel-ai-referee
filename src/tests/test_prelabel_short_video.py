"""The main-camera rule for a video too short to cluster (padel.shots.prelabel, session G's app)."""

import numpy as np

from padel.shots import prelabel


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.linalg.norm(v)


def test_no_big_cluster_means_no_main_cluster():
    table = [{"cluster": k, "size": 1, "tightness": 1.0, "match": 0.3} for k in range(5)]
    assert prelabel.pick_main_cluster(table) is None


def test_short_video_main_camera_is_the_wide_view_shot_and_its_look_alikes():
    wide_view = unit([1.0, 0.0, 0.0])
    shots = np.array([unit([0.9, 0.1, 0.0]),       # the most wide-view-like shot
                      unit([0.85, 0.2, 0.05]),     # the same camera a moment later
                      unit([0.0, 1.0, 0.0]),       # a close-up
                      unit([0.1, 0.0, 1.0])])      # a graphic
    assert prelabel.main_camera_by_prompt(shots, wide_view).tolist() == [True, True, False, False]
