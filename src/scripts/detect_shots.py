"""Find shot boundaries in the source video and save a contact sheet per shot.

A cut is where TransNetV2's transition probability is above 0.5, or where
one frame jumps far from the one before (padel.shots.boundaries: the second
rule catches the same-camera jump cuts and hard cuts TransNetV2 missed here).

Outputs (gitignored, under data/derived/):
    shots.json                   {meta, video, fps, n_frames, shots: [...]}, end_frame exclusive;
                                 each shot also has cut_rule (which rule found the cut before it)
    shot_transition_probs.npy    TransNetV2's per-frame transition probability (reused if present)
    frame_diffs.npy              per-frame grey difference to the previous frame (reused if present)
    shot_sheets/shot_<id>.jpg    6 evenly spaced frames of each shot, 320x180 each

Usage:
    python src/scripts/detect_shots.py [--video data/raw/MO6ZyevAtdU.mp4]
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from padel import paths
from padel.io.derived import add_data_argument, derived_dir, set_data_dir
from padel.io.meta import make_meta, model_entry
from padel.io.video import frame_to_seconds, iter_frames, video_info
from padel.shots import boundaries

REPO_ROOT = paths.ROOT
DEFAULT_VIDEO = REPO_ROOT / "data" / "raw" / "MO6ZyevAtdU.mp4"
SHEET_FRAMES = 6            # thumbnails per contact sheet, first to last frame of the shot
SHEET_COLUMNS = 3
THUMB_SIZE = (320, 180)     # width, height in pixels
CAPTION_HEIGHT = 28         # pixels


def video_name(video: Path) -> str:
    """The video as shots.json names it: relative to the repo when inside it, else absolute.

    padel.io.derived.source_video joins it to the repo root, which leaves an absolute path as it is.
    """
    video = video.resolve()
    return str(video.relative_to(REPO_ROOT)) if video.is_relative_to(REPO_ROOT) else str(video)


def build_shots(found: list[dict], fps) -> list[dict]:
    """Shot records in the contract format, numbered in time order from 0, plus cut_rule."""
    return [{"shot_id": i, "start_frame": s["start_frame"], "end_frame": s["end_frame"],
             "start_s": round(frame_to_seconds(s["start_frame"], fps), 3),
             "end_s": round(frame_to_seconds(s["end_frame"], fps), 3), "cut_rule": s["cut_rule"]}
            for i, s in enumerate(found)]


def transition_probabilities(video: Path, n_frames: int) -> tuple[np.ndarray, float | None]:
    """TransNetV2 probabilities from the cache, or computed now (with the seconds it took)."""
    cache = derived_dir() / "shot_transition_probs.npy"
    if cache.exists():
        return np.load(cache), None
    started = time.time()
    small = boundaries.read_small_frames(video)
    if len(small) != n_frames:
        raise RuntimeError(f"ffmpeg gave {len(small)} frames, the container says {n_frames}")
    probabilities = boundaries.transition_probabilities(small)
    np.save(cache, probabilities)
    return probabilities, time.time() - started


def frame_differences(video: Path) -> np.ndarray:
    """Per-frame grey differences from the cache, or computed now."""
    cache = derived_dir() / "frame_diffs.npy"
    if not cache.exists():
        np.save(cache, boundaries.frame_differences(video))
    return np.load(cache)


def sheet_frame_indices(shot: dict) -> list[int]:
    """SHEET_FRAMES frame indices spread evenly from the shot's first to last frame."""
    last = shot["end_frame"] - 1
    return sorted({int(round(f)) for f in np.linspace(shot["start_frame"], last, SHEET_FRAMES)})


def collect_thumbnails(video: Path, wanted: set[int]) -> dict[int, np.ndarray]:
    """One sequential pass over the video, keeping a THUMB_SIZE copy of each wanted frame."""
    thumbs = {}
    for index, frame in iter_frames(video, 0, max(wanted) + 1):
        if index in wanted:
            thumbs[index] = cv2.resize(frame, THUMB_SIZE, interpolation=cv2.INTER_AREA)
    return thumbs


def contact_sheet(shot: dict, thumbs: dict[int, np.ndarray]) -> np.ndarray:
    """A grid of the shot's thumbnails with a caption bar (shot id, frames, seconds, cut rule)."""
    tiles = [thumbs[i].copy() for i in sheet_frame_indices(shot)]
    for index, tile in zip(sheet_frame_indices(shot), tiles):
        cv2.putText(tile, str(index), (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    blank = np.zeros_like(tiles[0])
    while len(tiles) % SHEET_COLUMNS:
        tiles.append(blank)
    rows = [np.hstack(tiles[r:r + SHEET_COLUMNS]) for r in range(0, len(tiles), SHEET_COLUMNS)]
    grid = np.vstack(rows)
    caption = np.zeros((CAPTION_HEIGHT, grid.shape[1], 3), np.uint8)
    text = (f"shot {shot['shot_id']}  frames {shot['start_frame']}-{shot['end_frame'] - 1}  "
            f"{shot['start_s']:.1f}-{shot['end_s']:.1f} s  ({shot['end_s'] - shot['start_s']:.1f} s)  "
            f"cut: {shot['cut_rule']}")
    cv2.putText(caption, text, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
    return np.vstack([caption, grid])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    add_data_argument(parser)
    args = parser.parse_args()
    set_data_dir(args.data)

    info = video_info(args.video)
    derived_dir().mkdir(parents=True, exist_ok=True)
    probabilities, seconds = transition_probabilities(args.video, info.n_frames)
    differences = frame_differences(args.video)
    shots = build_shots(boundaries.shots_from_both_rules(probabilities, differences), info.fps)

    rules = {"transnetv2_threshold": boundaries.TRANSITION_THRESHOLD,
             "spike_min_grey": boundaries.SPIKE_MIN_GREY, "quiet_side_ratio": boundaries.QUIET_SIDE_RATIO,
             "busy_side_ratio": boundaries.BUSY_SIDE_RATIO,
             "spike_context_frames": boundaries.SPIKE_CONTEXT_FRAMES, "diff_size": boundaries.DIFF_SIZE}
    meta = make_meta([model_entry("TransNetV2 (transnetv2-pytorch port)", "1.0.5", boundaries.weights_path())],
                     cut_rules=rules, device="cpu",
                     transnetv2_seconds=None if seconds is None else round(seconds, 1))
    result = {"meta": meta, "video": video_name(args.video),
              "fps": f"{info.fps.numerator}/{info.fps.denominator}", "n_frames": info.n_frames, "shots": shots}
    (derived_dir() / "shots.json").write_text(json.dumps(result, indent=1) + "\n")

    lengths = [s["end_s"] - s["start_s"] for s in shots]
    by_rule = {r: sum(s["cut_rule"] == r for s in shots) for r in ("transnetv2", "diff_spike", "both")}
    in_no_shot = info.n_frames - sum(s["end_frame"] - s["start_frame"] for s in shots)
    print(f"{len(shots)} shots; cuts by rule {by_rule}; shortest {min(lengths):.2f} s, "
          f"longest {max(lengths):.1f} s; {in_no_shot} frames in no shot")

    sheet_dir = derived_dir() / "shot_sheets"
    sheet_dir.mkdir(exist_ok=True)
    thumbs = collect_thumbnails(args.video, {i for s in shots for i in sheet_frame_indices(s)})
    for shot in shots:
        cv2.imwrite(str(sheet_dir / f"shot_{shot['shot_id']:03d}.jpg"), contact_sheet(shot, thumbs))


if __name__ == "__main__":
    main()
