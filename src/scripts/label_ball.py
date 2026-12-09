"""Click the ball centre on the bake-off label frames. Blind: no model output is ever shown.

Reads data/derived/bakeoff_stretches.json (written by session A) and labels
every `label_frames` entry of the main stretches. A rejected stretch is
replaced by the next backup. Saves docs/labels/dev/ball_bakeoff.json after every
change and, when started again, resumes at the first unlabelled frame.

The window shows the frame scaled to fit and a 4x magnifier that follows the
mouse over the frame. Move the mouse into the magnifier and it stays put, so
you can click there for sub-pixel precision. Rules: docs/labels/GUIDE.md.

Keys:
    click        ball centre (visible); saves and moves on
    n            not visible               u    unsure
    a, d         previous, next label frame (arrow keys too)
    , .          one source frame back, forward (context only; labelling is off there)
    r            reject this stretch (not live play); a backup replaces it
    backspace    undo the last change      q    quit (everything is already saved)

Usage:
    python src/scripts/label_ball.py [--stretches data/derived/bakeoff_stretches.json]
        [--labels docs/labels/dev/ball_bakeoff.json] [--video data/raw/MO6ZyevAtdU.mp4]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from padel.evaluation.meta import sha256_of
from padel.io.labels import load_ball_labels, load_json
from padel.io.video import iter_frames, video_info
from padel.labelling.ball import BALL_KEYS, HELP, BallLabelSession, new_label_file
from padel.labelling.frames import FrameCache
from padel.labelling.keys import key_name
from padel.labelling.view import CYAN, DEFAULT_DISPLAY_WIDTH_PX, GREEN, FrameView

WINDOW = "label_ball"
KEY_WAIT_MS = 30
CURRENT_RADIUS_PX, PREVIOUS_RADIUS_PX = 6, 10


def load_or_start(labels_path: Path, stretches_path: Path, stretches_file: dict, video: Path) -> dict:
    """The existing label file, checked against the stretches file, or a new one."""
    if not labels_path.exists():
        return new_label_file(stretches_file, stretches_path, str(video))
    labels = load_ball_labels(labels_path)
    known = {s["stretch_id"] for s in stretches_file["stretches"]}
    unknown = {s["stretch_id"] for s in labels["stretches"]} - known
    if unknown:
        raise ValueError(f"{labels_path} uses stretches {sorted(unknown)} that {stretches_path} does not have")
    if labels["meta"].get("stretches_sha256") != sha256_of(stretches_path):
        print(f"WARNING: {stretches_path} changed since labelling started; check the stretch ids still match.")
    return labels


def render(session: BallLabelSession, view: FrameView, frame: np.ndarray) -> np.ndarray:
    """The canvas: frame, magnifier, this frame's label (green) and the previous label frame's (cyan)."""
    display, zoom = view.scaled_frame(frame), view.magnifier(frame)
    plan = session.plan()
    if session.index > 0 and plan[session.index - 1][0] == plan[session.index][0]:
        previous = session.label_of(plan[session.index - 1][1])
        if previous and previous["status"] == "visible":
            view.draw_mark(display, zoom, (previous["x"], previous["y"]), CYAN, PREVIOUS_RADIUS_PX)
    current = session.label_of(session.label_frame())
    if current and current["status"] == "visible" and not session.offset:
        view.draw_mark(display, zoom, (current["x"], current["y"]), GREEN, CURRENT_RADIUS_PX)
    status = current["status"] if current else "not labelled"
    panel = [f"frame {session.shown_frame()}", f"label: {status}", "cyan = previous label"]
    return view.compose(display, zoom, panel, [session.progress(), session.message, HELP])


def run(session: BallLabelSession, view: FrameView, cache: FrameCache) -> None:
    """The window loop: draw, then pass mouse clicks and keys to the session."""
    def on_mouse(event, u, v, flags, param):
        view.on_mouse_move(u, v)
        if event == cv2.EVENT_LBUTTONDOWN and (xy := view.canvas_to_source(u, v)):
            session.click(*xy)

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)
    while session.plan():
        cv2.imshow(WINDOW, render(session, view, cache.get(session.shown_frame())))
        action = BALL_KEYS.get(key_name(cv2.waitKeyEx(KEY_WAIT_MS)))
        if action and not session.handle(action):
            break
    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stretches", type=Path, default=Path("data/derived/bakeoff_stretches.json"))
    parser.add_argument("--labels", type=Path, default=Path("docs/labels/dev/ball_bakeoff.json"))
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--display-width", type=int, default=DEFAULT_DISPLAY_WIDTH_PX)
    args = parser.parse_args()

    stretches_file = load_json(args.stretches)
    session = BallLabelSession(stretches_file, load_or_start(args.labels, args.stretches, stretches_file, args.video),
                               args.labels)
    if not session.plan():
        raise SystemExit("every stretch is rejected and no backup is left; nothing to label")
    info = video_info(args.video)
    view = FrameView(info.width, info.height, args.display_width)
    cache = FrameCache(lambda start, end: iter_frames(args.video, start, end))
    print(HELP)
    print(f"{len(session.labels['frames'])} of {len(session.plan())} frames already labelled; "
          f"starting at frame {session.label_frame()}.")
    run(session, view, cache)
    print(f"Saved {len(session.labels['frames'])} labels to {args.labels}")


if __name__ == "__main__":
    main()
