"""QA (sessions K2 and K3): the whole-rally fit's flights projected onto the page's video, one crop per flight.

For each flight of a clip's whole-rally fit (overlay.json's side_view_v2, from scripts/v2_page_block.py), a crop of
the page's video (demo/media/<clip>.mp4, 1280 x 720) at the flight's middle frame, centred on the path there, with
the flight's whole path projected through each frame's camera (yellow if drawn, grey if not), the page's ball
detections over the flight (magenta dots) and the ball's projected point at that frame (a ring). Captioned with
the flight's frames, its RMS (px) and its failed checks. Writes demo/qa/k3/v2_on_video_<clip>_<only>.jpg.

Usage:
    python scripts/qa_v2_on_video.py shot_080 [--only drawn|near-bound|all]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from padel.court.camera_frames import projection_matrices
from padel.io.derived import load_cameras, set_derived_dir
from padel.v2.rally_fit import project_positions

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "demo"
CROP = (320, 200)            # video pixels
COLUMNS = 4
NEAR_BOUND_PX = (6.0, 25.0)  # "near-bound": flights with an RMS in this range, both sides of the bound
KUWAIT_DERIVED = REPO / "data" / "runs" / "kuwait_2026" / "derived"


def projected(flight: dict, clip: dict) -> np.ndarray:
    """(F, 2) source pixels of the flight's path, each frame through its own camera."""
    frames = list(range(flight["first"], flight["last"] + 1))
    sample_frames, cameras = load_cameras(clip["shot_id"])
    P = projection_matrices([f + clip["source_start_frame"] for f in frames], sample_frames, cameras)
    cams = np.array([P[f + clip["source_start_frame"]] for f in frames])
    return project_positions(cams, np.asarray(flight["points_m"], dtype=float))


def crop_for(video: cv2.VideoCapture, flight: dict, clip: dict, ball: dict) -> np.ndarray:
    """One captioned crop around the flight's middle frame (see the module docstring)."""
    scale = clip["video_width"] / clip["width"]
    path = projected(flight, clip) * scale
    middle = (flight["last"] - flight["first"]) // 2
    video.set(cv2.CAP_PROP_POS_FRAMES, flight["first"] + middle)
    ok, image = video.read()
    cx, cy = path[middle]
    x0 = int(min(max(cx - CROP[0] / 2, 0), clip["video_width"] - CROP[0]))
    y0 = int(min(max(cy - CROP[1] / 2, 0), clip["video_height"] - CROP[1]))
    colour = (0, 230, 255) if flight["drawn"] else (160, 160, 160)
    cv2.polylines(image, [np.round(path).astype(np.int32)], False, colour, 1, cv2.LINE_AA)
    for f in range(flight["first"], flight["last"] + 1):
        if f in ball:
            cv2.circle(image, (round(ball[f][0] * scale), round(ball[f][1] * scale)), 2, (255, 0, 255), -1)
    cv2.circle(image, (round(cx), round(cy)), 7, colour, 1, cv2.LINE_AA)
    tile = cv2.resize(image[y0:y0 + CROP[1], x0:x0 + CROP[0]], None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
    caption = f"{flight['first']}-{flight['last']}  rms {flight['rms_px']}  " + (", ".join(flight["failed"]) or "drawn")
    cv2.rectangle(tile, (0, 0), (tile.shape[1], 18), (0, 0, 0), -1)
    cv2.putText(tile, caption[:60], (3, 13), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
    return tile


def chosen(flights: list[dict], only: str) -> list[dict]:
    """The flights the sheet shows."""
    if only == "drawn":
        return [f for f in flights if f["drawn"]]
    if only == "near-bound":
        return [f for f in flights if f["rms_px"] is not None and NEAR_BOUND_PX[0] <= f["rms_px"] <= NEAR_BOUND_PX[1]]
    return flights


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip")
    parser.add_argument("--only", choices=("drawn", "near-bound", "all"), default="drawn")
    args = parser.parse_args()
    clip = next(c for c in json.loads((DEMO / "data" / "clips.json").read_text())["clips"] if c["id"] == args.clip)
    set_derived_dir(KUWAIT_DERIVED if clip["id"].startswith("kuwait_") else REPO / "data" / "derived")
    overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
    ball = {f: (x, y) for f, x, y, kind in overlay["ball"] if kind == "detected"}
    video = cv2.VideoCapture(str(DEMO / clip["video"]))
    tiles = [crop_for(video, f, clip, ball) for f in chosen(overlay["side_view_v2"]["flights"], args.only)]
    tiles += [np.zeros_like(tiles[0])] * (-len(tiles) % COLUMNS)
    rows = [np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)]
    out = DEMO / "qa" / "k3" / f"v2_on_video_{clip['id']}_{args.only}.jpg"
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(out, len(tiles))


if __name__ == "__main__":
    main()
