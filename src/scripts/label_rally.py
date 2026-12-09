"""Label rallies frame by frame: start and end, every ball contact, the serve and its checks, the outcome.

Steps through the live shots: those labelled live in docs/labels/shots_rotterdam.json,
or, for shots not labelled yet, those pre-labelled live in
data/derived/shot_prelabels.json. Frames are read with session A's frame-exact
reader, through a ring buffer so stepping back and forth is instant.

Saves after every completed change to docs/labels/{dev,eval}/rallies.json (a rally
crossing a dev/eval block edge goes to docs/labels/straddle/ and is used for
nothing; the tool warns). Starting again resumes where you stopped.
Formats: docs/labels/SCHEMA.md. Rules: docs/labels/GUIDE.md.

Keys (press h in the window for this list):
    a d / arrows    -1 / +1 frame          s w / arrows  -10 / +10 frames
    space           play or pause at half speed
    [ ]             previous / next live shot
    b               rally start at the serve hit      B  rally start, already under way
    e               rally end at the point-ending contact   E  end because the shot cuts away
                    then the winner (n near, f far, u unclear) and the reason (1-8, u)
    click, then     1 floor (then i in, o out, u unclear)  2 glass  3 mesh  4 net
                    5 racket  6 player (then q near_left, w near_right, e far_left,
                    r far_right, u unclear, enter nearest tracked player)   7 other
                    A contact key without a click stores a hidden contact (no position).
    click, then v   serve hit: the server's slot, then four checks with y, n, u
    t               flip near/far on the nearest contact     x  delete the nearest contact
    X               delete the rally here                    backspace  undo
    z zoom   tab overlays (dev frames only)   h help   esc cancel   q quit

Usage:
    python src/scripts/label_rally.py [--shots data/derived/shots.json] [--labels-dir labels]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np

from padel.io.labels import load_json, load_shot_labels
from padel.io.video import iter_frames, video_info
from padel.labelling.frames import FrameCache
from padel.labelling.keys import key_name
from padel.labelling.overlays import ShotOverlays, draw_overlays
from padel.labelling.rally import OVERLAYS, RallyLabelSession
from padel.labelling.rally_store import RallyStore
from padel.labelling.view import (CYAN, DEFAULT_DISPLAY_WIDTH_PX, GREEN, ORANGE, RED, WHITE, YELLOW, FrameView,
                                  put_text)

WINDOW = "label_rally"
KEY_WAIT_MS = 5
PLAYBACK_SLOWDOWN = 2           # space plays at half speed
SHOW_CONTACTS_WITHIN_FRAMES = 15
CONTACT_COLOURS = {"floor": GREEN, "glass": CYAN, "mesh": ORANGE, "net": WHITE, "racket": RED,
                   "player": (255, 0, 255), "other": (160, 160, 160)}
CONTACT_RADIUS_PX = 9
HELP_LINES = [line.strip() for line in __doc__.split("Keys (press h in the window for this list):")[1]
              .split("Usage:")[0].strip().splitlines()]


def live_shots(shots: list[dict], shot_labels: dict | None, prelabels: dict[int, dict]) -> list[dict]:
    """Shots whose class is live: the hand label where there is one, else the pre-label."""
    label_of = {e["shot_id"]: e["class"] for e in shot_labels["shots"]} if shot_labels else {}
    def shot_class(shot: dict) -> str | None:
        if shot["shot_id"] in label_of:
            return label_of[shot["shot_id"]]
        return prelabels.get(shot["shot_id"], {}).get("prelabel")
    return [shot for shot in shots if shot_class(shot) == "live"]


def draw_rally_marks(display: np.ndarray, zoom: np.ndarray, view: FrameView, session: RallyLabelSession) -> None:
    """Contacts of the rally here within half a second (thick on their own frame), and the click."""
    rally = session.target_rally()
    for contact in (rally["contacts"] if rally else []):
        if contact["x"] is None or abs(contact["frame"] - session.frame) > SHOW_CONTACTS_WITHIN_FRAMES:
            continue
        colour = CONTACT_COLOURS[contact["type"]]
        point = (contact["x"], contact["y"])
        cv2.circle(display, view.to_display(*point), CONTACT_RADIUS_PX, colour,
                   2 if contact["frame"] == session.frame else 1, cv2.LINE_AA)
        if contact["frame"] == session.frame:
            view.draw_mark(display, zoom, point, colour, CONTACT_RADIUS_PX)
    if session.click:
        cv2.drawMarker(display, view.to_display(*session.click), YELLOW, cv2.MARKER_CROSS, 16, 1)
        cv2.drawMarker(zoom, view.to_magnifier(*session.click), YELLOW, cv2.MARKER_TILTED_CROSS, 20, 1)


def draw_help(display: np.ndarray) -> None:
    """The key list over a darkened frame."""
    display[:] = (display * 0.3).astype(np.uint8)
    for i, line in enumerate(HELP_LINES):
        put_text(display, line, (12, 24 + 20 * i), WHITE)


def render(session: RallyLabelSession, view: FrameView, frame: np.ndarray, overlays: ShotOverlays | None,
           fps: float) -> np.ndarray:
    """The canvas: frame (zoomed or not), overlays on dev frames, rally marks, magnifier, status."""
    display, zoom = view.scaled_frame(frame), view.magnifier(frame)
    which = OVERLAYS[session.overlay]
    overlay_note = ""
    if which != "none" and overlays is not None:
        if session.is_eval_frame():
            overlay_note = "overlays off on eval frames"
        else:
            draw_overlays(display, view, overlays, session.shot()["shot_id"], session.frame, which)
    draw_rally_marks(display, zoom, view, session)
    if session.show_help:
        draw_help(display)
    panel = [f"mode: {session.mode}", f"zoom: {view.zoom}x", overlay_note]
    return view.compose(display, zoom, panel, session.status_lines(fps))


def sync_zoom(session: RallyLabelSession, view: FrameView) -> None:
    """Apply the z toggle: 2x around the magnifier centre, or back to the whole frame."""
    wanted = 2 if session.zoomed else 1
    if view.zoom != wanted:
        view.set_zoom(wanted, view.magnifier_centre)


def run(session: RallyLabelSession, view: FrameView, cache: FrameCache, overlays: ShotOverlays | None,
        fps: float) -> None:
    """The window loop: draw, pass clicks and keys to the session, advance frames while playing."""
    def on_mouse(event, u, v, flags, param):
        view.on_mouse_move(u, v)
        if event == cv2.EVENT_LBUTTONDOWN and (xy := view.canvas_to_source(u, v)):
            session.click = xy

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, on_mouse)
    play_step_s = PLAYBACK_SLOWDOWN / fps
    last_step = time.monotonic()
    while True:
        sync_zoom(session, view)
        cv2.imshow(WINDOW, render(session, view, cache.get(session.frame), overlays, fps))
        key = key_name(cv2.waitKeyEx(KEY_WAIT_MS))
        if key is not None and not session.handle(key):
            break
        if session.playing and time.monotonic() - last_step >= play_step_s:
            session.set_frame(session.frame + 1)
            last_step = time.monotonic()
    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    parser.add_argument("--shots", type=Path, default=Path("data/derived/shots.json"))
    parser.add_argument("--shot-labels", type=Path, default=Path("docs/labels/shots_rotterdam.json"))
    parser.add_argument("--prelabels", type=Path, default=Path("data/derived/shot_prelabels.json"))
    parser.add_argument("--labels-dir", type=Path, default=Path("docs/labels"))
    parser.add_argument("--derived", type=Path, default=Path("data/derived"), help="A's outputs, for overlays")
    parser.add_argument("--ball-model", default="wasb_tennis", help="which model's candidates to overlay")
    parser.add_argument("--court-config", type=Path, default=Path("src/configs/court.yaml"))
    parser.add_argument("--display-width", type=int, default=DEFAULT_DISPLAY_WIDTH_PX)
    args = parser.parse_args()

    shot_labels = load_shot_labels(args.shot_labels) if args.shot_labels.exists() else None
    prelabels = ({p["shot_id"]: p for p in load_json(args.prelabels)["shots"]} if args.prelabels.exists() else {})
    shots = live_shots(load_json(args.shots)["shots"], shot_labels, prelabels)
    if not shots:
        raise SystemExit("no live shots: label shots (src/scripts/label_shots.py) or make pre-labels first")
    overlays = ShotOverlays(args.derived, args.ball_model, args.court_config) if args.derived.exists() else None
    session = RallyLabelSession(shots, RallyStore(args.labels_dir, str(args.video)),
                                nearest_slot=(lambda f, x, y: overlays.nearest_slot(session.shot()["shot_id"], f, x, y))
                                if overlays else None)
    info = video_info(args.video)
    view = FrameView(info.width, info.height, args.display_width)
    cache = FrameCache(lambda start, end: iter_frames(args.video, start, end))
    print("\n".join(HELP_LINES))
    print(f"{len(shots)} live shots, {len(session.rallies)} rallies so far; starting at frame {session.frame}.")
    run(session, view, cache, overlays, float(info.fps))
    print(f"{len(session.rallies)} rallies saved under {args.labels_dir}/")


if __name__ == "__main__":
    main()
