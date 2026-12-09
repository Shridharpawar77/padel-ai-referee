"""QA for ball tracks, dev shots only: a 720p trail video and crops where the track and rank 1 disagree.

For each shot (default: the 3 longest dev live shots, a fixed rule):
- data/qa/events/ball_track_shot_NNN.mp4: the track's last TRAIL_FRAMES
  positions, detected points filled green, interpolated points hollow
  yellow, and the raw rank-1 candidate as a red cross with its score.
- data/qa/events/ball_track_disagree_shot_NNN.jpg: pairs of crops (left
  around rank 1 in red, right around the track in green) on frames where
  they disagree: "moved" (the track chose another peak), "dropped" (a strong
  rank 1 with no track) and "interpolated".

Usage:
    python src/scripts/qa_ball_tracks.py [--shots 12 20 47]
"""

from __future__ import annotations

import argparse

import cv2
import numpy as np

from padel.io.ball_candidates import read_candidates
from padel.io.ball_tracks import read_track
from padel.io.derived import derived_dir, events_dir, REPO_ROOT, load_shots, shot_name, source_video, video_fps
from padel.io.h264 import H264Writer
from padel.io.video import iter_frames, read_frame
from padel.qa import GREEN, QA_SIZE, RED, YELLOW, caption, crop, longest_dev_shots, montage, to_qa
from padel.splits import split_for_span

QA_DIR = REPO_ROOT / "data" / "qa" / "events"
TRAIL_FRAMES = 20
DISAGREE_PX = 15.0          # further apart than this, the track and rank 1 are on different things
STRONG_RANK1 = 0.5          # a rank-1 peak this strong that the track leaves out is worth a look
PER_KIND = 8                # crops per disagreement kind
CROP_PX = 160
TILE_PX = 240


def draw_frame(image: np.ndarray, frame: int, track: dict, candidates: dict, index_of: dict) -> None:
    """Trail, current position and rank 1 on a 720p frame."""
    i = index_of[frame]
    for j in range(max(0, i - TRAIL_FRAMES), i + 1):
        if np.isnan(track["xy"][j, 0]):
            continue
        centre, radius = to_qa(track["xy"][j]), 6 if j == i else 3
        if track["interpolated"][j]:
            cv2.circle(image, centre, radius + 1, YELLOW, 1, cv2.LINE_AA)
        else:
            cv2.circle(image, centre, radius, GREEN, -1, cv2.LINE_AA)
    peaks = candidates.get(frame, [])
    if peaks:
        x, y = to_qa(peaks[0][:2])
        cv2.drawMarker(image, (x, y), RED, cv2.MARKER_TILTED_CROSS, 14, 2)
        caption(image, f"{peaks[0][2]:.2f}", (x + 8, y - 8), 0.45)


def trail_video(shot: dict, track: dict, candidates: dict) -> None:
    """data/qa/events/ball_track_shot_NNN.mp4 at 720p."""
    index_of = {int(f): i for i, f in enumerate(track["frame"])}
    writer = H264Writer(QA_DIR / f"ball_track_{shot_name(shot['shot_id'], '.mp4')}", QA_SIZE, video_fps())
    for frame, image in iter_frames(source_video(), shot["start_frame"], shot["end_frame"]):
        image = cv2.resize(image, QA_SIZE, interpolation=cv2.INTER_AREA)
        draw_frame(image, frame, track, candidates, index_of)
        caption(image, f"shot {shot['shot_id']} frame {frame}  green track, yellow ring interpolated, red x rank 1")
        writer.write(image)
    writer.close()


def disagreements(track: dict, candidates: dict) -> dict[str, list[int]]:
    """Frames per kind: moved, dropped, interpolated."""
    kinds = {"moved": [], "dropped": [], "interpolated": []}
    for i, frame in enumerate(track["frame"].tolist()):
        peaks, xy = candidates.get(frame, []), track["xy"][i]
        if track["interpolated"][i]:
            kinds["interpolated"].append(frame)
        elif np.isnan(xy[0]):
            if peaks and peaks[0][2] >= STRONG_RANK1:
                kinds["dropped"].append(frame)
        elif peaks and np.hypot(*(np.array(peaks[0][:2]) - xy)) > DISAGREE_PX:
            kinds["moved"].append(frame)
    return kinds


def spread(frames: list[int], count: int) -> list[int]:
    """Up to `count` frames evenly spread over the list."""
    if len(frames) <= count:
        return frames
    return [frames[int(k)] for k in np.linspace(0, len(frames) - 1, count)]


def crop_pair(image: np.ndarray, frame: int, kind: str, rank1, tracked) -> np.ndarray:
    """Left: crop around rank 1 (red ring); right: crop around the track (green ring)."""
    tiles = []
    for point, colour in ((rank1, RED), (tracked, GREEN)):
        if point is None or np.isnan(point[0]):
            tile = np.zeros((TILE_PX, TILE_PX, 3), dtype=np.uint8)
        else:
            tile = cv2.resize(crop(image, point, CROP_PX), (TILE_PX, TILE_PX), interpolation=cv2.INTER_CUBIC)
            cv2.circle(tile, (TILE_PX // 2, TILE_PX // 2), 16, colour, 1, cv2.LINE_AA)
        tiles.append(tile)
    pair = np.hstack(tiles)
    score = f" r1 {rank1[2]:.2f}" if rank1 is not None else ""
    caption(pair, f"{frame} {kind}{score}", (6, 18), 0.5)
    return pair


def disagreement_sheet(shot: dict, track: dict, candidates: dict) -> dict[str, int]:
    """data/qa/events/ball_track_disagree_shot_NNN.jpg; returns the count of each kind."""
    kinds = disagreements(track, candidates)
    index_of = {int(f): i for i, f in enumerate(track["frame"])}
    tiles = []
    for kind, frames in kinds.items():
        for frame in spread(frames, PER_KIND):
            peaks = candidates.get(frame, [])
            tiles.append(crop_pair(read_frame(source_video(), frame), frame, kind,
                                   peaks[0] if peaks else None, track["xy"][index_of[frame]]))
    if tiles:
        cv2.imwrite(str(QA_DIR / f"ball_track_disagree_{shot_name(shot['shot_id'], '.jpg')}"), montage(tiles, 4),
                    [cv2.IMWRITE_JPEG_QUALITY, 85])
    return {kind: len(frames) for kind, frames in kinds.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--shots", type=int, nargs="*")
    args = parser.parse_args()
    track_dir = events_dir() / "ball_tracks" / "wasb_tennis"
    tracked = sorted(int(p.stem.split("_")[1]) for p in track_dir.glob("shot_*.csv"))
    shots = load_shots()
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for shot_id in args.shots or longest_dev_shots(tracked, 3):
        shot = shots[shot_id]
        if split_for_span(shot["start_frame"], shot["end_frame"]) != "dev":
            raise SystemExit(f"shot {shot_id} is not a dev shot; QA for tuning looks at dev shots only")
        track = read_track(track_dir / shot_name(shot_id, ".csv"))
        candidates = read_candidates(derived_dir() / "ball" / "wasb_tennis" / shot_name(shot_id, ".csv"))
        trail_video(shot, track, candidates)
        print(shot_id, disagreement_sheet(shot, track, candidates))


if __name__ == "__main__":
    main()
