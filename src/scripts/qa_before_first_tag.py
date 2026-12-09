"""QA (session K2): what a demo clip shows before its first logged event, as one sheet of stills.

One frame per second from the clip's first frame to 1 s after its first logged event (the first row of
src/demo/data/<clip>/events.json), read from the page's own video (src/demo/media/<clip>.mp4, 1280 x 720). Each still is
captioned with its clip time (s) and clip frame; a magenta ring marks the ball detection the page has at that
frame (overlay.json "ball", source pixels), if any. Also prints, per clip, the contact candidates of the frozen
pipeline (data/derived/events/contacts, read only) before the first logged event, in clip frames.

Usage:
    python src/scripts/qa_before_first_tag.py [--clips shot_020 ...] [--out src/demo/qa/k2]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from padel import paths

REPO = paths.ROOT
DEMO = paths.DEMO
TILE = (480, 270)                  # a quarter of the 1920 x 1080 source in each direction
COLUMNS = 4
AFTER_FIRST_S = 1.0                # the sheet runs to 1 s after the first logged event
RING_PX = 10                       # the detection's ring on a 480 x 270 tile
KUWAIT_DERIVED = REPO / "data" / "runs" / "kuwait_2026" / "derived"


def first_event_frame(clip_id: str) -> int:
    """The clip frame of the first row of the clip's events.json."""
    events = json.loads((DEMO / "data" / clip_id / "events.json").read_text())
    return min(row["frame"] for row in events["rows"])


def candidates_before(clip: dict, frame: int) -> list[int]:
    """The frozen pipeline's contact candidates before a clip frame, in clip frames."""
    derived = KUWAIT_DERIVED if clip["id"].startswith("kuwait_") else REPO / "data" / "derived"
    contacts = json.loads((derived / "events" / "contacts" / f"shot_{clip['shot_id']:03d}.json").read_text())
    start = clip["source_start_frame"]
    return [c["frame"] - start for c in contacts["contacts"] if 0 <= c["frame"] - start < frame]


def still(video: cv2.VideoCapture, frame: int, fps: float, ball: dict, scale: float) -> np.ndarray:
    """One captioned tile: the clip frame, its time, and a ring at the page's ball detection."""
    video.set(cv2.CAP_PROP_POS_FRAMES, frame)
    ok, image = video.read()
    tile = cv2.resize(image, TILE, interpolation=cv2.INTER_AREA)
    if frame in ball:
        x, y = ball[frame]
        cv2.circle(tile, (round(x * scale), round(y * scale)), RING_PX, (255, 0, 255), 2)
    caption = f"{frame / fps:5.2f} s  frame {frame}" + ("" if frame in ball else "  (no ball point)")
    cv2.rectangle(tile, (0, 0), (TILE[0], 24), (0, 0, 0), -1)
    cv2.putText(tile, caption, (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    return tile


def sheet(clip: dict, out_dir: Path) -> dict:
    """Write src/demo/qa/k2/before_first_tag_<clip>.jpg; returns the first event frame and the candidates before it."""
    first = first_event_frame(clip["id"])
    overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
    ball = {f: (x, y) for f, x, y, _kind in overlay["ball"]}
    scale = TILE[0] / clip["width"]
    fps = clip["fps"]
    last = min(clip["n_frames"] - 1, first + round(AFTER_FIRST_S * fps))
    frames = [round(k * fps) for k in range(int(last / fps) + 1)] + [first]
    video = cv2.VideoCapture(str(DEMO / clip["video"]))
    tiles = [still(video, f, fps, ball, scale) for f in sorted(set(frames))]
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % COLUMNS)
    rows = [np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)]
    out_dir.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_dir / f"before_first_tag_{clip['id']}.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return {"first_event_frame": first, "first_event_s": round(first / fps, 2),
            "candidates_before": candidates_before(clip, first)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clips", nargs="*", help="only these clip ids")
    parser.add_argument("--out", type=Path, default=DEMO / "qa" / "k2")
    args = parser.parse_args()
    for clip in json.loads((DEMO / "data" / "clips.json").read_text())["clips"]:
        if not args.clips or clip["id"] in args.clips:
            print(clip["id"], json.dumps(sheet(clip, args.out)), flush=True)


if __name__ == "__main__":
    main()
