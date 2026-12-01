"""Click the ball centre on every 3rd frame of the bake-off stretches.

Opens two windows: the frame ("label_ball", scaled to fit) and a 5x zoom
("zoom") that follows the mouse over the frame. Left-click the ball in
either window. The zoom window is more precise: right-click near the ball in
the main window to pin the zoom there, then left-click the ball in the zoom.

Keys:
    left click   ball centre: saves and moves to the next frame
    right click  (main window) pin the zoom at this point; again to move it
    n            ball not visible: saves and moves on
    b            back one frame, to fix a label
    q or Esc     quit; everything so far is already saved

Labelling rules (also written into the JSON):
    - Visible means some part of the ball can be seen in this frame.
    - Click the centre of the ball. If motion blur smears it into a streak,
      click the centre of the streak. If it shows comb stripes (alternate
      lines, from the interlaced broadcast) with a faint copy nearby, click
      the centre of the brightest striped body and ignore the faint copy.
    - Not visible: hidden behind a player, the net or a post, outside the
      frame, or impossible to tell apart from the background.

The tool saves after every label and starts at the first unlabelled frame,
so it can be stopped and restarted at any time. To redo a frame after
finishing, delete its entry from the JSON and run the tool again. Needs the
clips from scripts/bakeoff_make_clips.py.

Usage:
    python scripts/label_ball.py
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import yaml

from padel.io.ball_labels import load_ball_labels, save_ball_labels
from padel.io.video import read_frames

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG = REPO_ROOT / "configs" / "ball_bakeoff.yaml"
CLIPS_DIR = REPO_ROOT / "data" / "bakeoff" / "clips"
LABELS_PATH = REPO_ROOT / "labels" / "dev" / "ball_bakeoff.json"

DISPLAY_WIDTH_PX = 1280      # main window width; the 1920 px frame is scaled to this
ZOOM_SOURCE_PX = 48          # side of the source square shown in the zoom window
ZOOM_FACTOR = 5              # so the zoom window is 240 x 240 px
KEY_WAIT_MS = 20
GREEN, CYAN, YELLOW = (0, 255, 0), (255, 255, 0), (0, 255, 255)

RULES = ("Visible = some part of the ball can be seen. Click the ball centre, or the centre "
         "of its blur streak; with comb stripes, the centre of the brightest striped body, "
         "ignoring faint copies. Not visible = hidden, outside the frame, or indistinguishable.")


def label_plan(config: dict) -> list[dict]:
    """List the frames to label: every label_step-th frame of each stretch, in order."""
    plan = []
    for stretch in config["stretches"]:
        first, last = stretch["frames"]
        for frame in range(first, last + 1, config["label_step"]):
            plan.append({"stretch": stretch["name"], "frame": frame,
                         "clip_index": frame - stretch["shot"][0]})
    return plan


def load_plan_frames(plan: list[dict]) -> dict[int, np.ndarray]:
    """Read every planned frame (BGR, full size) from the bake-off clips, keyed by source frame."""
    frames = {}
    for name in dict.fromkeys(item["stretch"] for item in plan):
        items = [item for item in plan if item["stretch"] == name]
        clip_frames = read_frames(CLIPS_DIR / f"{name}.mp4", [item["clip_index"] for item in items])
        frames.update({item["frame"]: clip_frames[item["clip_index"]] for item in items})
    return frames


def start_labels(config: dict, frame_size: tuple[int, int]) -> dict:
    """Return the existing label file, or a new empty one with the stretch metadata."""
    if LABELS_PATH.exists():
        return load_ball_labels(LABELS_PATH)
    stretches = [{"name": s["name"], "first_frame": s["frames"][0], "last_frame": s["frames"][1],
                  "step": config["label_step"]} for s in config["stretches"]]
    return {"video": config["video"], "frame_size": list(frame_size), "fps": "30000/1001",
            "method": "hand clicks with scripts/label_ball.py", "rules": RULES,
            "stretches": stretches, "labels": []}


class LabelSession:
    """Holds the labelling state: which frame is shown, the mouse, and the labels."""

    def __init__(self, plan: list[dict], frames: dict[int, np.ndarray], labels: dict):
        self.plan, self.frames, self.data = plan, frames, labels
        done = {label["frame"] for label in labels["labels"]}
        self.index = next((i for i, item in enumerate(plan) if item["frame"] not in done), len(plan))
        self.scale = DISPLAY_WIDTH_PX / next(iter(frames.values())).shape[1]
        self.zoom_centre = (0.0, 0.0)       # source pixels; follows the mouse unless pinned
        self.zoom_pinned = False
        self.zoom_origin = (0, 0)           # source pixel at the zoom window's top-left

    def label_of(self, frame: int) -> dict | None:
        return next((label for label in self.data["labels"] if label["frame"] == frame), None)

    def record(self, label: dict) -> None:
        """Store a label for the current frame, save the file and move on."""
        self.data["labels"] = [old for old in self.data["labels"] if old["frame"] != label["frame"]]
        self.data["labels"].append(label)
        save_ball_labels(LABELS_PATH, self.data)
        self.go_to(self.index + 1)

    def go_to(self, index: int) -> None:
        """Show another frame; the zoom follows the mouse again."""
        self.index = index
        self.zoom_pinned = False

    def on_main_mouse(self, event, x, y, flags, param) -> None:
        source_xy = (x / self.scale, y / self.scale)
        if event == cv2.EVENT_RBUTTONDOWN:
            self.zoom_centre, self.zoom_pinned = source_xy, True
        elif not self.zoom_pinned:
            # Without pinning, moving to the zoom window would drag the zoom
            # along the mouse's path across the frame.
            self.zoom_centre = source_xy
        if event == cv2.EVENT_LBUTTONDOWN:
            self.click_ball(*source_xy)

    def on_zoom_mouse(self, event, x, y, flags, param) -> None:
        if event == cv2.EVENT_LBUTTONDOWN:
            self.click_ball(self.zoom_origin[0] + x / ZOOM_FACTOR, self.zoom_origin[1] + y / ZOOM_FACTOR)

    def click_ball(self, x: float, y: float) -> None:
        frame = self.plan[self.index]["frame"]
        self.record({"frame": frame, "visible": True, "x": round(x, 1), "y": round(y, 1)})

    def mark_not_visible(self) -> None:
        self.record({"frame": self.plan[self.index]["frame"], "visible": False})


def draw_ring(image: np.ndarray, label: dict | None, scale: float, colour: tuple, radius: int) -> None:
    """Draw a hollow circle at a visible label's position (scaled to the display)."""
    if label and label["visible"]:
        centre = (round(label["x"] * scale), round(label["y"] * scale))
        cv2.circle(image, centre, radius, colour, 1, cv2.LINE_AA)


def render_main(session: LabelSession) -> np.ndarray:
    """The scaled frame with the previous and current labels and a status line."""
    item = session.plan[session.index]
    frame = session.frames[item["frame"]]
    height = round(frame.shape[0] * session.scale)
    image = cv2.resize(frame, (DISPLAY_WIDTH_PX, height), interpolation=cv2.INTER_AREA)
    previous = session.plan[session.index - 1] if session.index > 0 else None
    if previous and previous["stretch"] == item["stretch"]:
        draw_ring(image, session.label_of(previous["frame"]), session.scale, CYAN, 10)
    draw_ring(image, session.label_of(item["frame"]), session.scale, GREEN, 6)
    status = (f"{item['stretch']}  frame {item['frame']}  ({session.index + 1}/{len(session.plan)})"
              "   click=ball  right-click=pin zoom  n=not visible  b=back  q=quit")
    cv2.putText(image, status, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 2, cv2.LINE_AA)
    return image


def render_zoom(session: LabelSession) -> np.ndarray:
    """A ZOOM_FACTOR x view of the source square around the zoom centre, with a crosshair."""
    frame = session.frames[session.plan[session.index]["frame"]]
    cx, cy = session.zoom_centre
    half = ZOOM_SOURCE_PX // 2
    x0 = int(np.clip(cx - half, 0, frame.shape[1] - ZOOM_SOURCE_PX))
    y0 = int(np.clip(cy - half, 0, frame.shape[0] - ZOOM_SOURCE_PX))
    session.zoom_origin = (x0, y0)
    crop = frame[y0:y0 + ZOOM_SOURCE_PX, x0:x0 + ZOOM_SOURCE_PX]
    zoom = cv2.resize(crop, None, fx=ZOOM_FACTOR, fy=ZOOM_FACTOR, interpolation=cv2.INTER_NEAREST)
    centre = (round((cx - x0) * ZOOM_FACTOR), round((cy - y0) * ZOOM_FACTOR))
    marker = cv2.MARKER_TILTED_CROSS if session.zoom_pinned else cv2.MARKER_CROSS
    cv2.drawMarker(zoom, centre, YELLOW, marker, 20, 1)
    return zoom


def run(session: LabelSession) -> None:
    """Show frames and handle keys until every frame is labelled or the user quits."""
    cv2.namedWindow("label_ball")
    cv2.namedWindow("zoom")
    cv2.setMouseCallback("label_ball", session.on_main_mouse)
    cv2.setMouseCallback("zoom", session.on_zoom_mouse)
    while session.index < len(session.plan):
        cv2.imshow("label_ball", render_main(session))
        cv2.imshow("zoom", render_zoom(session))
        key = cv2.waitKey(KEY_WAIT_MS) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("n"):
            session.mark_not_visible()
        elif key == ord("b"):
            session.go_to(max(0, session.index - 1))
    cv2.destroyAllWindows()


def main() -> None:
    config = yaml.safe_load(CONFIG.read_text())
    plan = label_plan(config)
    print(f"Reading {len(plan)} frames from {CLIPS_DIR.relative_to(REPO_ROOT)} ...")
    frames = load_plan_frames(plan)
    height, width = next(iter(frames.values())).shape[:2]
    session = LabelSession(plan, frames, start_labels(config, (width, height)))
    print(f"{session.index} of {len(plan)} frames already labelled.")
    run(session)
    print(f"Labelled {session.index} of {len(plan)}. Saved to {LABELS_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
