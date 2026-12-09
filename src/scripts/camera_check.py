"""Session G's camera check: does the camera the 3D fit uses put the net tape and the glass tops where they are?

Every height in the side view comes from the per-shot pinhole camera
(src/scripts/build_cameras.py). Here that camera projects the net tape (0.92 m
at the posts, 0.88 m at the centre) and the top edges of the glass (3 m at the
back walls, the stepped side glass) onto the middle frame of 3 shots per
camera setup, and the tape's offset is measured: in each image column along
the projected tape, the brightest row within TAPE_SEARCH_PX of it (the tape
is the brightest near-horizontal line there), median over the columns where
the tape is bright enough to be seen (a player in front hides it).

Writes src/demo/qa/g/camera/<setup>_shot_NNN.jpg (projected tape red, glass tops
cyan, the measured tape yellow) and src/demo/qa/g/camera/camera_check.json.
Reads only. Setups: Rotterdam dev shots (data/derived) and the Kuwait window.

Usage:
    python src/scripts/camera_check.py
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from padel import paths
from padel.court.walls import GLASS, net_top_points, panel_corners, panels
from padel.io.derived import load_cameras, nearest_sample, set_derived_dir, shots_file
from padel.io.video import read_frame

REPO = paths.ROOT
OUT = paths.DEMO / "qa" / "g" / "camera"
SETUPS = {"rotterdam": (REPO / "data" / "derived", [30, 32, 80]),          # dev shots: nothing eval is looked at
          "kuwait": (REPO / "data" / "runs" / "kuwait_2026" / "derived", [3, 15, 9])}
TAPE_SEARCH_PX = 12        # the brightest row is looked for this far above and below the projected tape
TAPE_MIN_GREY = 170        # a column whose brightest row is darker than this has the tape hidden (a player, a ball)
POST_MARGIN = 0.1          # leave out the outer 10% of the net at each post (posts and side glass)
OFFSET_LIMIT_PX = 3.0      # the brief: more than 3 px means every height is biased
NET_X_SAMPLES = 201


def glass_top_edges() -> list[np.ndarray]:
    """(2, 3) end points (m) of the top edge of every glass panel."""
    edges = []
    for panel in panels():
        if panel.material == GLASS:
            corners = panel_corners(panel)                 # going round: the last two are the top edge
            edges.append(corners[2:4])
    return edges


def tape_offset(grey: np.ndarray, tape_px: np.ndarray) -> tuple[float | None, int]:
    """Median (measured row - projected row) of the tape over the visible columns (px; positive = the real tape
    lies lower in the image), and how many columns were used."""
    xs = tape_px[:, 0]
    keep = (xs > xs.min() + POST_MARGIN * np.ptp(xs)) & (xs < xs.max() - POST_MARGIN * np.ptp(xs))
    offsets = []
    for x, y in tape_px[keep]:
        column, row = int(round(x)), int(round(y))
        if not (0 <= column < grey.shape[1] and TAPE_SEARCH_PX <= row < grey.shape[0] - TAPE_SEARCH_PX):
            continue
        profile = grey[row - TAPE_SEARCH_PX:row + TAPE_SEARCH_PX + 1, column]
        if profile.max() >= TAPE_MIN_GREY:
            offsets.append(int(np.argmax(profile)) - TAPE_SEARCH_PX + (row - y))
    return (round(float(np.median(offsets)), 1) if offsets else None), len(offsets)


def metres_per_px_at_net(camera) -> float:
    """Vertical metres per image pixel at the net's centre: 1 m up the net's centre plane, through the camera."""
    low, high = camera.project(np.array([[5.0, 10.0, 0.88], [5.0, 10.0, 1.88]]))
    return 1.0 / abs(low[1] - high[1])


def check_shot(setup: str, shot: dict, cam_frames, cameras, video: Path) -> dict:
    """Project the tape and the glass tops onto the shot's middle frame, measure the tape, write the still."""
    frame = (shot["start_frame"] + shot["end_frame"]) // 2
    camera = nearest_sample(frame, cam_frames, cameras)
    if camera is None:
        return {"shot": shot["shot_id"], "frame": frame, "camera": None}
    image = read_frame(video, frame)
    tape_px = camera.project(net_top_points(NET_X_SAMPLES))
    offset, columns = tape_offset(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), tape_px)
    for edge in glass_top_edges():
        cv2.polylines(image, [np.round(camera.project(edge)).astype(np.int32)], False, (255, 220, 0), 2, cv2.LINE_AA)
    cv2.polylines(image, [np.round(tape_px).astype(np.int32)], False, (0, 0, 255), 2, cv2.LINE_AA)
    if offset is not None:
        cv2.polylines(image, [np.round(tape_px + [0, offset]).astype(np.int32)], False, (0, 230, 255), 1, cv2.LINE_AA)
    bias_cm = None if offset is None else round(float(100 * offset * metres_per_px_at_net(camera)), 1)
    words = f"{setup} shot {shot['shot_id']} frame {frame}: tape offset {offset} px over {columns} columns"
    cv2.putText(image, words + (f", about {bias_cm} cm at the net" if bias_cm is not None else ""), (20, 60),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(OUT / f"{setup}_shot_{shot['shot_id']:03d}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return {"shot": shot["shot_id"], "frame": frame, "f_px": round(float(camera.f_px), 1),
            "tape_offset_px": offset, "columns": columns, "height_bias_cm_at_net": bias_cm}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for setup, (derived, shot_ids) in SETUPS.items():
        set_derived_dir(derived)
        doc = shots_file()
        video = REPO / doc["video"] if not Path(doc["video"]).is_absolute() else Path(doc["video"])
        shots = {s["shot_id"]: s for s in doc["shots"]}
        report[setup] = []
        for shot_id in shot_ids:
            cam_frames, cameras = load_cameras(shot_id)
            report[setup].append(check_shot(setup, shots[shot_id], cam_frames, cameras, video))
            print(setup, report[setup][-1])
    (OUT / "camera_check.json").write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
