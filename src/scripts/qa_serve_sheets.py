"""QA sheets for session L's item 1a (the serve, checked by its own bounce): crops of the source video every 3rd
frame, around the server and the net, with the ball track (magenta: detected, cyan: filled in), session K's fitted
path through the frame's camera (green) and the players' boxes (yellow, with their slot). Display QA only.

Reads data/scratch_l/serve_bounce.json (src/scripts/qa_serve_bounce.py --json) for the clips' logged serves and the
serves the test finds. Writes src/demo/qa/l/serve/<name>.jpg.

Usage:
    python src/scripts/qa_serve_sheets.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qa_serve_bounce as q  # noqa: E402

from padel import paths
from padel.io.derived import load_cameras, nearest_sample, set_derived_dir, source_video  # noqa: E402
from padel.io.video import read_frames  # noqa: E402
from padel.viz import serve_bounce as sb  # noqa: E402

REPO = paths.ROOT
OUT = paths.DEMO / "qa" / "l" / "serve"
TILE_W = 480                    # each crop scaled to this width
COLUMNS = 4
STEP = 3                        # every 3rd frame
TRAIL = 8                       # track points drawn up to this many frames back
FIT_SPAN = 15                   # fitted path drawn this many frames either side
PAD_PX = 260                    # crop margin around the server's box and the ball


def crop_box(points: list[tuple[float, float]], shape) -> tuple[int, int, int, int]:
    """A 16:9 crop around pixels, with PAD_PX, inside the frame."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, x1 = min(xs) - PAD_PX, max(xs) + PAD_PX
    y0, y1 = min(ys) - PAD_PX * 0.6, max(ys) + PAD_PX * 0.6
    w = max(x1 - x0, (y1 - y0) * 16 / 9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    h = w * 9 / 16
    x0, y0 = int(np.clip(cx - w / 2, 0, shape[1] - w)), int(np.clip(cy - h / 2, 0, shape[0] - h))
    return x0, y0, int(x0 + w), int(y0 + h)


def draw(image: np.ndarray, frame: int, shot: dict, cameras) -> None:
    """Players' boxes, the track's last TRAIL points and the fitted path near the frame, on a source frame."""
    for p in shot["players"].get(frame, []):
        x1, y1, x2, y2 = (int(v) for v in p["box"])
        cv2.rectangle(image, (x1, y1), (x2, y2), (0, 220, 255), 2)
        cv2.putText(image, p.get("slot") or "?", (x1, y1 - 6), 0, 0.8, (0, 220, 255), 2)
    camera = nearest_sample(frame, *cameras)
    fit = [shot["fit_points"][f] for f in range(frame - FIT_SPAN, frame + FIT_SPAN) if f in shot["fit_points"]]
    if camera is not None and len(fit) > 1:
        pixels = camera.project(np.array(fit))
        cv2.polylines(image, [pixels.astype(np.int32).reshape(-1, 1, 2)], False, (80, 255, 80), 2)
    track = shot["track"]
    for f, xy, filled in zip(track["frame"], track["xy"], track["interpolated"]):
        if frame - TRAIL <= f <= frame and not np.isnan(xy[0]):
            colour = (255, 255, 0) if filled else (255, 0, 255)
            cv2.circle(image, (int(xy[0]), int(xy[1])), 10 if f == frame else 4, colour, 2)


def sheet(name: str, shot: dict, cameras, frames: list[int], first: int, title: str) -> None:
    """One sheet of crops at the given source frames, captioned with clip time and frames."""
    images = read_frames(source_video(), frames)
    track = {int(f): xy for f, xy in zip(shot["track"]["frame"], shot["track"]["xy"]) if not np.isnan(xy[0])}
    around = [(p["box"][0], p["box"][1]) for f in frames for p in shot["players"].get(f, [])]
    around = [xy for f, xy in track.items() if frames[0] <= f <= frames[-1]] or around or [(960, 540)]
    box = crop_box(around, images[frames[0]].shape)
    tiles = []
    for f in frames:
        image = images[f].copy()
        draw(image, f, shot, cameras)
        tile = image[box[1]:box[3], box[0]:box[2]]
        tile = cv2.resize(tile, (TILE_W, round(TILE_W * tile.shape[0] / tile.shape[1])))
        cv2.rectangle(tile, (0, 0), (TILE_W, 20), (0, 0, 0), -1)
        cv2.putText(tile, f"{(f - first) / shot['fps']:6.2f} s  clip {f - first}  src {f}", (4, 15), 0, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
        tiles.append(tile)
    while len(tiles) % COLUMNS:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)]
    head = np.zeros((28, rows[0].shape[1], 3), np.uint8)
    cv2.putText(head, title, (6, 20), 0, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    OUT.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(OUT / f"{name}.jpg"), np.vstack([head, *rows]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(OUT / f"{name}.jpg", len(frames))


def span(first: int, from_s: float, to_s: float, fps: float) -> list[int]:
    """Source frames every STEP from first + from_s to first + to_s seconds."""
    return list(range(first + round(from_s * fps), first + round(to_s * fps) + 1, STEP))


def main() -> None:
    found = json.loads((REPO / "data" / "scratch_l" / "serve_bounce.json").read_text())
    clips = {c["id"]: c for c in q.demo_clips()}
    for name, info in found.items():
        clip = clips.get(name)
        derived = q.KUWAIT if name.startswith("kuwait_") else q.ROTTERDAM
        shot = q.load_shot(info["shot_id"], derived, name if clip else None, info["source_start"])
        set_derived_dir(derived)
        cameras = load_cameras(info["shot_id"])
        first, fps = info["source_start"], shot["fps"]
        jobs = []
        if name == "shot_020":
            jobs += [("eval20_0-3s", span(first, 0, 3, fps)), ("eval20_10-16s", span(first, 10, 16, fps)),
                     ("eval20_3s_before", span(first, -3, -0.05, fps))]
        if name == "shot_067":
            jobs.append(("eval67_first_3s", span(first, 0, 3, fps)))
        serve = info["logged_serve"]
        if serve:
            jobs.append((f"{name}_before_logged_serve", list(range(serve["frame"] - 60, serve["frame"] + 7, STEP))))
        for row in info["rows"]:
            if sb.is_serve(row) and not (serve and abs(row["hit_frame"] - serve["frame"]) <= 3):
                jobs.append((f"{name}_found_serve_{row['hit_frame']}",
                             list(range(row["hit_frame"] - 60, row["hit_frame"] + 7, STEP))))
        for job, frames in jobs:
            frames = [f for f in frames if f >= first - 90]
            sheet(job, shot, cameras, frames, first, f"{name} {job}: magenta detected, cyan filled in, green "
                                                     "session K's fit, yellow players")


if __name__ == "__main__":
    main()
