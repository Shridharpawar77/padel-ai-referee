"""QA (session L, item 3): the rebuilt rally path on the page's video, to judge by eye where it is solid and where
physics filled it in.

From a clip's overlay.json "rebuild" block (scripts/v2_rebuild_block.py), crops of demo/media/<clip>.mp4
(1280 x 720) centred on the path's point at the crop's frame, with the path's last TRAIL_FRAMES frames drawn
(yellow where solid, orange dots where dashed), the page's detections over those frames (magenta) and a white ring
at the path's point now. Two kinds of crop, captioned: "reappears" at the first detection after each dashed run
(does the filled-in path meet the ball where the camera finds it again?), and "solid" every SOLID_EVERY frames
inside solid runs (does the solid path stay on the ball?). Writes demo/qa/l/rebuild_on_video_<clip>.jpg.

Usage:
    python scripts/qa_rebuild_on_video.py shot_080
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "demo"
CROP = (320, 200)            # video pixels
COLUMNS = 5
TRAIL_FRAMES = 30
SOLID_EVERY = 45
MAX_CROPS = 60


def moments(block: dict, detections: dict[int, list]) -> list[tuple[int, str]]:
    """(clip frame, kind) of the crops: the first detection after each dashed run, and every SOLID_EVERY-th solid
    frame with a detection."""
    first, solid = block["first"], block["solid"]
    out, k = [], 0
    while k < len(solid):
        if solid[k] == 0 and block["px"][k] is not None:
            end = k
            while end < len(solid) and solid[end] == 0:
                end += 1
            after = next((f for f in range(first + end, first + len(solid)) if f in detections), None)
            if after is not None:
                out.append((after, "reappears"))
            k = end
        else:
            k += 1
    sampled = [first + k for k in range(0, len(solid), SOLID_EVERY) if solid[k] == 1 and first + k in detections]
    return sorted(out + [(f, "solid") for f in sampled])[:MAX_CROPS]


def crop_at(video: cv2.VideoCapture, frame: int, block: dict, detections: dict, scale: float) -> np.ndarray:
    """One captioned crop (module docstring)."""
    video.set(cv2.CAP_PROP_POS_FRAMES, frame)
    ok, image = video.read()
    k = frame - block["first"]
    centre = np.array(block["px"][k] or detections[frame]) * scale
    for f in range(max(frame - TRAIL_FRAMES, block["first"] + 1), frame + 1):
        a, b = block["px"][f - block["first"] - 1], block["px"][f - block["first"]]
        if a and b:
            p, q = (tuple(int(v) for v in np.array(point) * scale) for point in (a, b))
            if block["solid"][f - block["first"]] and block["solid"][f - block["first"] - 1]:
                cv2.line(image, p, q, (0, 230, 255), 2, cv2.LINE_AA)
            else:
                cv2.circle(image, q, 2, (0, 140, 255), -1)
        if f in detections:
            cv2.circle(image, tuple(int(v) for v in np.array(detections[f]) * scale), 3, (255, 0, 255), -1)
    cv2.circle(image, tuple(int(v) for v in centre), 9, (255, 255, 255), 1, cv2.LINE_AA)
    x0 = int(np.clip(centre[0] - CROP[0] / 2, 0, image.shape[1] - CROP[0]))
    y0 = int(np.clip(centre[1] - CROP[1] / 2, 0, image.shape[0] - CROP[1]))
    return image[y0:y0 + CROP[1], x0:x0 + CROP[0]].copy()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clip")
    args = parser.parse_args()
    clip = next(c for c in json.loads((DEMO / "data" / "clips.json").read_text())["clips"] if c["id"] == args.clip)
    overlay = json.loads((DEMO / "data" / args.clip / "overlay.json").read_text())
    block = overlay["rebuild"]
    detections = {int(f): [x, y] for f, x, y, kind in overlay["ball"] if kind == "detected"}
    video = cv2.VideoCapture(str(DEMO / clip["video"]))
    scale = clip["video_width"] / clip["width"]
    tiles = []
    for frame, kind in moments(block, detections):
        tile = crop_at(video, frame, block, detections, scale)
        cv2.rectangle(tile, (0, 0), (CROP[0], 16), (0, 0, 0), -1)
        cv2.putText(tile, f"{kind} {frame / clip['fps']:.2f} s f{frame}", (3, 12), 0, 0.4, (255, 255, 255), 1,
                    cv2.LINE_AA)
        tiles.append(tile)
    while len(tiles) % COLUMNS:
        tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + COLUMNS]) for i in range(0, len(tiles), COLUMNS)])
    out = DEMO / "qa" / "l" / f"rebuild_on_video_{args.clip}.jpg"
    cv2.imwrite(str(out), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(out, len(tiles))


if __name__ == "__main__":
    main()
