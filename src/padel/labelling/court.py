"""State of the court-landmark tool (src/scripts/label_court.py) and its homography check, with no window code.

The tool asks for each landmark of src/configs/court.yaml in turn on one or more
frames. From 4 clicked points it fits the homography and reports how far each
click is from where the fitted court puts that landmark (reprojection error).

H is fitted from court metres to image pixels (G) so that RANSAC's inlier
threshold is in pixels, the unit the click noise is in, and then inverted:
the saved convention (session A's) is H from image pixels to court metres.
"""

from __future__ import annotations

import copy
from pathlib import Path

import cv2
import numpy as np

from padel.io.labels import save_court_points

MIN_POINTS_FOR_H = 4
RANSAC_THRESHOLD_PX = 6.0       # a click this far from the fitted court is an outlier (about 3 line widths)

COURT_KEYS = {"s": "skip", "backspace": "undo", "a": "previous_landmark", "left": "previous_landmark",
              "d": "next_landmark", "right": "next_landmark", "[": "previous_frame", "]": "next_frame",
              "q": "quit"}
HELP = "click=landmark  s=skip (not visible)  a/d=prev/next landmark  [ ]=prev/next frame  backspace=undo  q=quit"


def fit_homography(points_px: dict[str, list[float]], landmarks_m: dict[str, list[float]]) -> dict | None:
    """Fit H from clicked landmarks; None with fewer than 4 points or a degenerate set.

    Returns {"H": image px -> court m (3x3), "G": court m -> image px,
    "errors_px": {name: reprojection error}, "inliers": {name: bool}}.
    """
    names = [name for name in points_px if name in landmarks_m]
    if len(names) < MIN_POINTS_FOR_H:
        return None
    court = np.array([landmarks_m[name] for name in names], dtype=np.float64)
    image = np.array([points_px[name] for name in names], dtype=np.float64)
    court_to_image, mask = cv2.findHomography(court, image, cv2.RANSAC, RANSAC_THRESHOLD_PX)
    if court_to_image is None:
        return None
    projected = cv2.perspectiveTransform(court[None], court_to_image)[0]
    errors = np.linalg.norm(projected - image, axis=1)
    image_to_court = np.linalg.inv(court_to_image)
    return {"H": image_to_court / image_to_court[2, 2], "G": court_to_image,
            "errors_px": {name: float(e) for name, e in zip(names, errors)},
            "inliers": {name: bool(m) for name, m in zip(names, mask.ravel())}}


class CourtLabelSession:
    """The frame and landmark being asked for, the clicks so far, and the undo history."""

    def __init__(self, frames: list[int], landmarks_m: dict[str, list[float]], data: dict, path: Path):
        self.frames, self.landmarks_m = frames, landmarks_m
        self.names = list(landmarks_m)
        self.data, self.path = data, Path(path)
        self.history: list[tuple[dict, int, int]] = []
        self.message = ""
        self.frame_index = 0
        self.landmark_index = self.resume_landmark()

    def points(self) -> dict[str, list[float]]:
        """Clicked points of the frame on screen (an empty dict before the first click)."""
        frame = self.frames[self.frame_index]
        entry = next((e for e in self.data["frames"] if e["frame"] == frame), None)
        return entry["points"] if entry else {}

    def resume_landmark(self) -> int:
        """The landmark after the last one clicked on this frame (0 on a fresh frame)."""
        clicked = [self.names.index(name) for name in self.points() if name in self.names]
        return min(max(clicked) + 1, len(self.names) - 1) if clicked else 0

    def landmark(self) -> str:
        """The landmark being asked for."""
        return self.names[self.landmark_index]

    def fit(self) -> dict | None:
        """The homography from this frame's clicks, if there are enough."""
        return fit_homography(self.points(), self.landmarks_m)

    def handle(self, action: str) -> bool:
        """Do one key action; return False when the tool should quit."""
        if action == "quit":
            return False
        if action == "skip":
            self.message = f"skipped {self.landmark()}"
            self.next_landmark()
        elif action == "undo":
            self.undo()
        elif action in ("previous_landmark", "next_landmark"):
            step = 1 if action == "next_landmark" else -1
            self.landmark_index = min(max(self.landmark_index + step, 0), len(self.names) - 1)
        elif action in ("previous_frame", "next_frame"):
            self.go_to_frame(self.frame_index + (1 if action == "next_frame" else -1))
        return True

    def click(self, x: float, y: float) -> None:
        """Set the current landmark at source pixel (x, y), save, and ask for the next one."""
        self.history.append((copy.deepcopy(self.data), self.frame_index, self.landmark_index))
        frame = self.frames[self.frame_index]
        entry = next((e for e in self.data["frames"] if e["frame"] == frame), None)
        if entry is None:
            entry = {"frame": frame, "points": {}}
            self.data["frames"].append(entry)
        entry["points"][self.landmark()] = [round(x, 1), round(y, 1)]
        save_court_points(self.path, self.data, set(self.names))
        self.message = f"{self.landmark()} at ({x:.1f}, {y:.1f})"
        self.next_landmark()

    def next_landmark(self) -> None:
        """Ask for the next landmark; after the last one, say so."""
        if self.landmark_index == len(self.names) - 1:
            self.message += "; last landmark on this frame: ] for the next frame, q to quit"
            return
        self.landmark_index += 1

    def go_to_frame(self, index: int) -> None:
        """Move to another frame and resume after its last clicked landmark."""
        self.frame_index = min(max(index, 0), len(self.frames) - 1)
        self.landmark_index = self.resume_landmark()

    def undo(self) -> None:
        """Take back the last click and save."""
        if not self.history:
            self.message = "nothing to undo"
            return
        self.data, self.frame_index, self.landmark_index = self.history.pop()
        save_court_points(self.path, self.data, set(self.names))
        self.message = "undone"
