"""Click court landmarks on chosen frames, with a live homography fit and its reprojection error.

Asks for each landmark of src/configs/court.yaml in turn (a small court diagram
shows which). From 4 points it fits H with RANSAC, draws the projected court
lines and shows each click's reprojection error in pixels.

    --purpose ref   writes docs/labels/dev/court_points.json: reference clicks that
                    session A fits its fallback homography to (dev frames only)
    --purpose eval  writes docs/labels/eval/court_points.json: clicks used only to
                    measure homography error (eval frames only)

Frames come from --frame, or from the frame numbers in the file names of
session A's reference frames (data/qa/court_ref_frames/, e.g. f004523.jpg).
Pixels are always read from the video itself. A frame whose split does not
match the purpose is skipped with a warning.

Keys: click = set the landmark; s = skip it (not visible); a, d = previous,
next landmark (to come back to a skipped one); [ ] = previous, next frame;
backspace = undo the last click; q = quit (everything is already saved).

Usage:
    python src/scripts/label_court.py --purpose ref [--frame 4523 9100] [--ref-dir data/qa/court_ref_frames]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import cv2
import numpy as np
import yaml

from padel.io.labels import load_court_points
from padel.io.video import read_frame, video_info
from padel.labelling.court import COURT_KEYS, HELP, CourtLabelSession
from padel.labelling.keys import key_name
from padel.labelling.view import (CYAN, DEFAULT_DISPLAY_WIDTH_PX, GREEN, PANEL_WIDTH_PX, RED, WHITE, YELLOW,
                                  FrameView, put_text)
from padel.splits import split_for_frame

WINDOW = "label_court"
KEY_WAIT_MS = 30
SPLIT_OF_PURPOSE = {"ref": "dev", "eval": "eval"}
DIAGRAM_PX_PER_M = 10
DIAGRAM_MARGIN_PX = 8
DIAGRAM_TOP_PX = PANEL_WIDTH_PX + 80
FRAME_NUMBER_IN_NAME = re.compile(r"(?:^|_)f(?:rame)?_?(\d+)")


def frames_from_names(ref_dir: Path) -> list[int]:
    """Frame numbers from image names such as f004523.jpg, frame_4523.png or shot12_f4523_720.jpg."""
    frames = []
    for path in sorted(Path(ref_dir).glob("*.*")):
        match = FRAME_NUMBER_IN_NAME.search(path.stem)
        if match:
            frames.append(int(match.group(1)))
        else:
            print(f"WARNING: no frame number in {path.name}; skipped")
    return frames


def frames_in_split(frames: list[int], split: str) -> list[int]:
    """Keep the frames of one split, warning about the others."""
    kept = [frame for frame in frames if split_for_frame(frame) == split]
    for frame in sorted(set(frames) - set(kept)):
        print(f"WARNING: frame {frame} is {split_for_frame(frame)}, not {split}; skipped")
    return kept


def court_diagram(landmarks_m: dict, lines: dict, current: str, clicked: set[str]) -> np.ndarray:
    """A small top-down court: lines in white, clicked landmarks green, the asked-for one yellow.

    Near end (y = 0) at the bottom, as the main camera sees it.
    """
    size = (int(20 * DIAGRAM_PX_PER_M) + 2 * DIAGRAM_MARGIN_PX, int(10 * DIAGRAM_PX_PER_M) + 2 * DIAGRAM_MARGIN_PX)
    image = np.zeros((size[0], size[1], 3), np.uint8)

    def to_px(point_m):
        return (round(DIAGRAM_MARGIN_PX + point_m[0] * DIAGRAM_PX_PER_M),
                round(size[0] - DIAGRAM_MARGIN_PX - point_m[1] * DIAGRAM_PX_PER_M))
    for line in lines.values():
        cv2.line(image, to_px(landmarks_m[line["from"]]), to_px(landmarks_m[line["to"]]), WHITE, 1)
    for name, point in landmarks_m.items():
        colour, radius = (YELLOW, 5) if name == current else (GREEN, 3) if name in clicked else ((90, 90, 90), 3)
        cv2.circle(image, to_px(point), radius, colour, -1)
    return image


def draw_fit(display: np.ndarray, view: FrameView, session: CourtLabelSession, lines: dict) -> list[str]:
    """Clicks (green inliers, red outliers), projected court lines, and one error line per point."""
    fit, points = session.fit(), session.points()
    if fit:
        for line in lines.values():
            ends = np.array([[session.landmarks_m[line["from"]], session.landmarks_m[line["to"]]]], dtype=float)
            a, b = cv2.perspectiveTransform(ends, fit["G"])[0]
            cv2.line(display, view.to_display(*a), view.to_display(*b), CYAN, 1, cv2.LINE_AA)
    for name, (x, y) in points.items():
        colour = RED if fit and not fit["inliers"].get(name, True) else GREEN
        cv2.circle(display, view.to_display(x, y), 5, colour, 1, cv2.LINE_AA)
        error = f" {fit['errors_px'][name]:.1f}px" if fit else ""
        put_text(display, f"{name}{error}", view.to_display(x + 8, y - 8), colour)
    if not fit:
        return [f"{len(points)} points: need 4 for H"]
    errors = list(fit["errors_px"].values())
    inliers = sum(fit["inliers"].values())
    # Four points fix a homography exactly, so with only 4 inliers their errors are 0 by construction.
    note = " (4 inliers: exact fit, no check)" if inliers == 4 else ""
    return [f"{len(points)} points, {inliers} inliers, median error {np.median(errors):.1f}px, "
            f"max {max(errors):.1f}px{note}"]


def render(session: CourtLabelSession, view: FrameView, frame: np.ndarray, court: dict) -> np.ndarray:
    """The canvas: frame with clicks and fitted lines, magnifier, prompt, and the court diagram."""
    display, zoom = view.scaled_frame(frame), view.magnifier(frame)
    fit_lines = draw_fit(display, view, session, court["lines"])
    panel = [f"CLICK: {session.landmark()}", f"frame {session.frames[session.frame_index]} "
             f"({session.frame_index + 1}/{len(session.frames)})"]
    canvas = view.compose(display, zoom, panel, [fit_lines[0], session.message, HELP])
    diagram = court_diagram(court["landmarks"], court["lines"], session.landmark(), set(session.points()))
    left = view.display_size[0] + (PANEL_WIDTH_PX - diagram.shape[1]) // 2
    bottom = min(DIAGRAM_TOP_PX + diagram.shape[0], canvas.shape[0])
    canvas[DIAGRAM_TOP_PX:bottom, left:left + diagram.shape[1]] = diagram[:bottom - DIAGRAM_TOP_PX]
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--purpose", choices=sorted(SPLIT_OF_PURPOSE), required=True)
    parser.add_argument("--frame", type=int, nargs="*", default=[])
    parser.add_argument("--ref-dir", type=Path, default=Path("data/qa/court_ref_frames"))
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--court-config", type=Path, default=Path("src/configs/court.yaml"))
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--display-width", type=int, default=DEFAULT_DISPLAY_WIDTH_PX)
    args = parser.parse_args()

    split = SPLIT_OF_PURPOSE[args.purpose]
    frames = frames_in_split(args.frame or frames_from_names(args.ref_dir), split)
    if not frames:
        raise SystemExit(f"no {split} frames to label: pass --frame or fill {args.ref_dir}")
    court = yaml.safe_load(args.court_config.read_text())
    path = args.labels_dir / split / "court_points.json"
    meta = {"video": str(args.video), "tool": "scripts/label_court.py", "purpose": args.purpose}
    data = load_court_points(path, set(court["landmarks"])) if path.exists() else {"meta": meta, "frames": []}
    session = CourtLabelSession(frames, court["landmarks"], data, path)
    info = video_info(args.video)
    view = FrameView(info.width, info.height, args.display_width)
    images = {}

    def on_mouse(event, u, v, flags, param):
        view.on_mouse_move(u, v)
        if event == cv2.EVENT_LBUTTONDOWN and (xy := view.canvas_to_source(u, v)):
            session.click(*xy)

    print(HELP)
    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)
    while True:
        frame_number = session.frames[session.frame_index]
        images.setdefault(frame_number, read_frame(args.video, frame_number))
        cv2.imshow(WINDOW, render(session, view, images[frame_number], court))
        action = COURT_KEYS.get(key_name(cv2.waitKeyEx(KEY_WAIT_MS)))
        if action and not session.handle(action):
            break
    cv2.destroyAllWindows()
    print(f"saved {path}")


if __name__ == "__main__":
    main()
