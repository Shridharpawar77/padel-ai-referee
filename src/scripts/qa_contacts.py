"""QA for contacts, dev shots only: a strip of crops per candidate and a 720p video with the contacts marked.

For each shot (default: the 3 longest dev live shots, the same rule as the ball QA):
- data/qa/events/contacts_shot_NNN.jpg: per candidate, crops of the frame
  3 before, the candidate frame and 3 after (200 px around the ball), with
  the frame, type, side, turn angle and notes.
- data/qa/events/contacts_shot_NNN.mp4: the ball track, and each contact's
  type written at its position for 15 frames.

Usage:
    python src/scripts/qa_contacts.py [--shots 30 32 80]
"""

from __future__ import annotations

import argparse
import json

import cv2
import numpy as np

from padel.io.ball_tracks import read_track
from padel.io.derived import events_dir, REPO_ROOT, load_shots, shot_name, source_video, video_fps
from padel.io.h264 import H264Writer
from padel.io.video import iter_frames, read_frame
from padel.qa import (CYAN, GREEN, MAGENTA, ORANGE, QA_SIZE, RED, WHITE, YELLOW, caption, crop, longest_dev_shots,
                      montage, to_qa)
from padel.splits import split_for_span

QA_DIR = REPO_ROOT / "data" / "qa" / "events"
TYPE_COLOURS = {"racket": GREEN, "floor": YELLOW, "glass": CYAN, "mesh": MAGENTA, "net": WHITE, "player": ORANGE,
                "other": RED}
CROP_PX = 200
OFFSETS = (-3, 0, 3)          # frames around the candidate shown in its strip
SHOW_FRAMES = 15              # a contact's label stays on the video for half a second


def strip(candidate: dict) -> np.ndarray:
    """Three crops (before, at, after) side by side, captioned."""
    tiles = []
    for offset in OFFSETS:
        frame = read_frame(source_video(), candidate["frame"] + offset)
        tile = crop(frame, candidate["ball_px"], CROP_PX)
        if offset == 0:
            cv2.circle(tile, (CROP_PX // 2, CROP_PX // 2), 14, TYPE_COLOURS[candidate["type"]], 2, cv2.LINE_AA)
        tiles.append(tile)
    row = np.hstack(tiles)
    caption(row, f"{candidate['frame']} {candidate['type']} {candidate['side'] or ''} "
                 f"turn {candidate['turn_deg']:.0f}", (4, 16), 0.45)
    if candidate["notes"]:
        caption(row, "; ".join(candidate["notes"])[:60], (4, CROP_PX - 8), 0.4)
    return row


def contact_video(shot: dict, found: list[dict], track: dict) -> None:
    """data/qa/events/contacts_shot_NNN.mp4."""
    index_of = {int(f): i for i, f in enumerate(track["frame"])}
    writer = H264Writer(QA_DIR / f"contacts_{shot_name(shot['shot_id'], '.mp4')}", QA_SIZE, video_fps())
    for frame, image in iter_frames(source_video(), shot["start_frame"], shot["end_frame"]):
        image = cv2.resize(image, QA_SIZE, interpolation=cv2.INTER_AREA)
        xy = track["xy"][index_of[frame]]
        if not np.isnan(xy[0]):
            cv2.circle(image, to_qa(xy), 4, GREEN if not track["interpolated"][index_of[frame]] else YELLOW, -1)
        for c in found:
            if 0 <= frame - c["frame"] < SHOW_FRAMES:
                x, y = to_qa(c["ball_px"])
                cv2.circle(image, (x, y), 12, TYPE_COLOURS[c["type"]], 2, cv2.LINE_AA)
                caption(image, f"{c['type']} {c['frame']}", (x + 14, y - 10), 0.5)
        caption(image, f"shot {shot['shot_id']} frame {frame}")
        writer.write(image)
    writer.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    args = parser.parse_args()
    contact_dir = events_dir() / "contacts"
    available = sorted(int(p.stem.split("_")[1]) for p in contact_dir.glob("shot_*.json"))
    shots = load_shots()
    for shot_id in args.shots or longest_dev_shots(available, 3):
        shot = shots[shot_id]
        if split_for_span(shot["start_frame"], shot["end_frame"]) != "dev":
            raise SystemExit(f"shot {shot_id} is not a dev shot; QA for tuning looks at dev shots only")
        found = json.loads((contact_dir / shot_name(shot_id, ".json")).read_text())["contacts"]
        rows = [strip(c) for c in found]
        for start in range(0, len(rows), 24):        # one sheet per 24 candidates keeps images readable
            sheet = montage(rows[start:start + 24], 2)
            cv2.imwrite(str(QA_DIR / f"contacts_{shot_name(shot_id, '')}_{start // 24}.jpg"), sheet,
                        [cv2.IMWRITE_JPEG_QUALITY, 85])
        contact_video(shot, found, read_track(events_dir() / "ball_tracks" / "wasb_tennis" / shot_name(shot_id, ".csv")))
        print(shot_id, len(found), "candidates")


if __name__ == "__main__":
    main()
