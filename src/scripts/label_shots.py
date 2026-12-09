"""Label each shot's class and its cut errors, with the pre-label shown and enter to accept it.

Reads data/derived/shots.json and (if present) data/derived/shot_prelabels.json,
both written by session A. Saves docs/labels/shots_rotterdam.json after every
change, with the split of each shot, and resumes at the first unlabelled shot.

The window shows the end of the previous shot beside the start of this one
(to judge the cut, `m`), then six frames spread over this shot (to spot a
missed cut, `x`, and to judge the class). Thumbnails are decoded from the
video on demand; the next shot is decoded in the background while you look.
Rules: docs/labels/GUIDE.md.

Keys:
    l live   r replay   c close-up / other camera   g graphic   o crowd / other
    enter    accept the pre-label
    x        one more missed cut inside this shot
    m        the cut at this shot's start is false (press again to clear)
    a, d     previous, next shot (arrow keys too)
    backspace undo      q quit (everything is already saved)

Usage:
    python src/scripts/label_shots.py [--shots data/derived/shots.json]
        [--prelabels data/derived/shot_prelabels.json] [--labels docs/labels/shots_rotterdam.json]
"""

from __future__ import annotations

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from padel.evaluation.meta import sha256_of
from padel.io.labels import load_json, load_shot_labels
from padel.io.video import iter_frames, read_frame
from padel.labelling.keys import key_name
from padel.labelling.shots import HELP, SHOT_KEYS, ShotLabelSession
from padel.labelling.view import STATUS_LINE_PX, WHITE, YELLOW, put_text

WINDOW = "label_shots"
KEY_WAIT_MS = 30
CUT_THUMB = (480, 270)          # the two frames either side of the cut
GRID_THUMB = (320, 180)         # the frames spread over the shot
GRID_COUNT = 6
GRID_COLUMNS = 3
PANEL_WIDTH_PX = 360
# Shots up to 10 s are decoded in one sequential pass (about 0.8 s at 1080p);
# longer ones by one seek per thumbnail (about 0.2 s each).
SEQUENTIAL_MAX_FRAMES = 300
PREFETCH_AHEAD = 2
SOURCE_FPS = 30000 / 1001       # only for showing durations


def thumbnail_frames(shot: dict) -> dict:
    """Which source frames to show: the frame before the cut, the first frame, and an even spread."""
    start, last = shot["start_frame"], shot["end_frame"] - 1
    grid = [round(start + (last - start) * i / (GRID_COUNT - 1)) for i in range(GRID_COUNT)]
    return {"before_cut": start - 1 if start > 0 else None, "first": start, "grid": grid}


def read_thumbnails(video: Path, shot: dict) -> dict[int, np.ndarray]:
    """Small BGR thumbnails of the frames in thumbnail_frames, keyed by source frame."""
    wanted = thumbnail_frames(shot)
    indices = sorted({i for i in [wanted["before_cut"], wanted["first"], *wanted["grid"]] if i is not None})
    if indices[-1] - indices[0] < SEQUENTIAL_MAX_FRAMES:
        frames = {i: f for i, f in iter_frames(video, indices[0], indices[-1] + 1) if i in indices}
    else:
        frames = {i: read_frame(video, i) for i in indices}
    return {i: cv2.resize(frame, CUT_THUMB, interpolation=cv2.INTER_AREA) for i, frame in frames.items()}


class ThumbnailLoader:
    """Decodes thumbnails on a background thread so the next shot is ready when you get there."""

    def __init__(self, video: Path):
        self.video = video
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.futures: dict[int, Future] = {}

    def request(self, shot: dict) -> Future:
        """Start decoding a shot's thumbnails, unless already started."""
        if shot["shot_id"] not in self.futures:
            self.futures[shot["shot_id"]] = self.executor.submit(read_thumbnails, self.video, shot)
        return self.futures[shot["shot_id"]]

    def get(self, shots: list[dict], index: int) -> dict[int, np.ndarray]:
        """Thumbnails of shots[index] (waits if needed), and queue the next ones."""
        future = self.request(shots[index])
        for ahead in range(1, PREFETCH_AHEAD + 1):
            if index + ahead < len(shots):
                self.request(shots[index + ahead])
        return future.result()


def tile(image: np.ndarray, size: tuple[int, int], caption: str) -> np.ndarray:
    """Resize a thumbnail and write a caption on it."""
    out = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    put_text(out, caption, (6, 18), WHITE)
    return out


def panel_lines(session: ShotLabelSession) -> list[str]:
    """Text for the side panel: the shot, its pre-label and its label."""
    shot, entry, prelabel = session.shot(), session.entry(), session.prelabel()
    lines = [f"shot {shot['shot_id']}  ({session.index + 1}/{len(session.shots)})",
             f"frames {shot['start_frame']}-{shot['end_frame'] - 1}",
             f"{(shot['end_frame'] - shot['start_frame']) / SOURCE_FPS:.1f} s", ""]
    if prelabel:
        lines.append(f"pre-label: {prelabel['prelabel']}  p_live {prelabel['p_live']:.2f}")
        lines += [f"  {name} {score:.2f}" for name, score in sorted(prelabel.get("scores", {}).items(),
                                                                     key=lambda item: -item[1])]
    else:
        lines.append("pre-label: none")
    flags = session.flags()
    lines += ["", f"LABEL: {entry['class'] if entry else '-'}",
              f"missed cuts: {flags['missed_cuts']}   false cut: {'yes' if flags['false_cut'] else 'no'}",
              f"labelled {len(session.labels['shots'])} of {len(session.shots)}"]
    return lines


def render(session: ShotLabelSession, thumbs: dict[int, np.ndarray]) -> np.ndarray:
    """The canvas: the cut pair on top, the spread of frames below, the panel on the right."""
    wanted = thumbnail_frames(session.shot())
    blank = np.zeros((CUT_THUMB[1], CUT_THUMB[0], 3), np.uint8)
    before = thumbs[wanted["before_cut"]] if wanted["before_cut"] is not None else blank
    top = np.hstack([tile(before, CUT_THUMB, "end of previous shot"),
                     tile(thumbs[wanted["first"]], CUT_THUMB, "start of this shot")])
    grid = [tile(thumbs[i], GRID_THUMB, f"frame {i}") for i in wanted["grid"]]
    rows = [np.hstack(grid[i:i + GRID_COLUMNS]) for i in range(0, GRID_COUNT, GRID_COLUMNS)]
    images = np.vstack([top, *rows])
    status_height = STATUS_LINE_PX * 3
    canvas = np.zeros((images.shape[0] + status_height, images.shape[1] + PANEL_WIDTH_PX, 3), np.uint8)
    canvas[:images.shape[0], :images.shape[1]] = images
    for i, line in enumerate(panel_lines(session)):
        put_text(canvas, line, (images.shape[1] + 8, STATUS_LINE_PX * (i + 1)), WHITE)
    for i, line in enumerate([session.message, HELP]):
        put_text(canvas, line, (6, images.shape[0] + STATUS_LINE_PX * (i + 1)), YELLOW)
    return canvas


def load_or_start(labels_path: Path, shots_path: Path, prelabels_path: Path) -> dict:
    """The existing shot-label file, or a new empty one."""
    if labels_path.exists():
        labels = load_shot_labels(labels_path)
        if labels["meta"].get("shots_sha256") != sha256_of(shots_path):
            print(f"WARNING: {shots_path} changed since labelling started. Labels keep their own frames, "
                  "but check that shot ids still mean the same shots.")
        return labels
    meta = {"video": "data/raw/MO6ZyevAtdU.mp4", "shots_file": str(shots_path), "shots_sha256": sha256_of(shots_path),
            "prelabels_file": str(prelabels_path), "tool": "scripts/label_shots.py"}
    return {"meta": meta, "shots": []}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=Path, default=Path("data/derived/shots.json"))
    parser.add_argument("--prelabels", type=Path, default=Path("data/derived/shot_prelabels.json"))
    parser.add_argument("--labels", type=Path, default=Path("docs/labels/shots_rotterdam.json"))
    parser.add_argument("--video", type=Path, default=Path("data/raw/MO6ZyevAtdU.mp4"))
    args = parser.parse_args()

    shots = load_json(args.shots)["shots"]
    prelabels = ({p["shot_id"]: p for p in load_json(args.prelabels)["shots"]} if args.prelabels.exists() else {})
    session = ShotLabelSession(shots, prelabels, load_or_start(args.labels, args.shots, args.prelabels), args.labels)
    loader = ThumbnailLoader(args.video)
    print(HELP)
    print(f"{len(session.labels['shots'])} of {len(shots)} shots already labelled; "
          f"starting at shot {session.shot()['shot_id']}.")
    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    while True:
        cv2.imshow(WINDOW, render(session, loader.get(session.shots, session.index)))
        action = SHOT_KEYS.get(key_name(cv2.waitKeyEx(KEY_WAIT_MS)))
        if action and not session.handle(action):
            break
    cv2.destroyAllWindows()
    loader.executor.shutdown(wait=False, cancel_futures=True)
    print(f"Saved {len(session.labels['shots'])} shot labels to {args.labels}")


if __name__ == "__main__":
    main()
