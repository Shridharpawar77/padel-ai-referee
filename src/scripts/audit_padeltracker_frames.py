"""Check how PadelTracker100 frame indices relate to a continuous video.

Uses the label files only, no video. For each match it reports:
  - frame indices missing from the image list;
  - repeated frames: consecutive frames whose ball box did not move, and how
    they are spaced (a fixed spacing of 6 means 25 fps footage converted to
    30 fps by repeating one frame in five);
  - splices: frames where the players jump position, which cannot happen
    within 33 ms of play, so the video was cut and joined there;
  - whether the repeat pattern stays in step within each spliced segment;
  - how many distinct homographies the match has (1 means one fixed camera).

The findings are written up in docs/data_audit_padeltracker100.md.

Usage:
    python src/scripts/audit_padeltracker_frames.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np

from padel import paths

REPO_ROOT = paths.ROOT
LABELS_DIR = REPO_ROOT / "data" / "external" / "padeltracker100" / "labels"
MATCHES = ["2022_BCN_FinalF_1", "2022_BCN_FinalM_1"]

# A ball box whose centre moves less than this between consecutive frames is
# treated as a repeated image. Boxes are given to 0.01 px, and a ball in play
# moves several px per frame. A ball held still before a serve also passes,
# which is why we look at how repeats are spaced, not only how many there are.
STILL_BALL_PX = 0.1

# 25 fps to 30 fps by repeating one source frame in every five gives one
# repeated frame in every six output frames.
REPEAT_PERIOD_FRAMES = 6

# The median player's foot point moves about 2.6 px per frame in these labels
# (99th percentile about 8 px). A median jump above 40 px between two frames is
# not physically possible in 33 ms, so it marks a splice between two clips.
SPLICE_JUMP_PX = 40.0


def frame_index(file_name: str) -> int:
    """Return the frame number in a name like 'frame_000123.PNG' (0-based)."""
    return int(file_name.split("_")[1].split(".")[0])


def load_json(path: Path) -> dict:
    with path.open() as f:
        return json.load(f)


def missing_index_runs(coco: dict) -> list[tuple[int, int]]:
    """Return (first, last) runs of frame indices absent from the image list."""
    present = {frame_index(image["file_name"]) for image in coco["images"]}
    runs: list[tuple[int, int]] = []
    for k in range(max(present) + 1):
        if k in present:
            continue
        if runs and runs[-1][1] == k - 1:
            runs[-1] = (runs[-1][0], k)
        else:
            runs.append((k, k))
    return runs


def ball_centres(coco: dict) -> dict[int, tuple[float, float]]:
    """Map frame index to ball box centre in pixels, for frames with one box."""
    index_of = {image["id"]: frame_index(image["file_name"]) for image in coco["images"]}
    boxes_per_image = Counter(a["image_id"] for a in coco["annotations"])
    centres = {}
    for a in coco["annotations"]:
        if boxes_per_image[a["image_id"]] != 1:
            continue
        x, y, w, h = a["bbox"]
        centres[index_of[a["image_id"]]] = (x + w / 2, y + h / 2)
    return centres


def repeated_frames(centres: dict[int, tuple[float, float]]) -> list[int]:
    """Frames whose ball centre is within STILL_BALL_PX of the previous frame's."""
    repeats = []
    for k in sorted(centres):
        if k - 1 not in centres:
            continue
        dx = centres[k][0] - centres[k - 1][0]
        dy = centres[k][1] - centres[k - 1][1]
        if abs(dx) < STILL_BALL_PX and abs(dy) < STILL_BALL_PX:
            repeats.append(k)
    return repeats


def periodic_repeats(repeats: list[int]) -> list[int]:
    """Keep repeats that have another repeat exactly one period before or after.

    This drops a ball that is simply at rest, which repeats on every frame.
    """
    repeat_set = set(repeats)
    return [
        k for k in repeats
        if k - REPEAT_PERIOD_FRAMES in repeat_set or k + REPEAT_PERIOD_FRAMES in repeat_set
    ]


def foot_points(pose_coco: dict) -> dict[int, np.ndarray]:
    """Map frame index to an (n_players, 2) array of box bottom-centres in pixels."""
    index_of = {image["id"]: frame_index(image["file_name"]) for image in pose_coco["images"]}
    feet: dict[int, list] = {}
    for a in pose_coco["annotations"]:
        x, y, w, h = a["bbox"]
        feet.setdefault(index_of[a["image_id"]], []).append((x + w / 2, y + h))
    return {k: np.array(v) for k, v in feet.items()}


def splice_frames(feet: dict[int, np.ndarray]) -> list[int]:
    """Frames where the median player's foot point jumps over SPLICE_JUMP_PX.

    Each player in frame k is matched to the nearest player in frame k - 1, so
    player order in the file does not matter.
    """
    splices = []
    for k in sorted(feet):
        if k - 1 not in feet:
            continue
        gaps = feet[k][:, None, :] - feet[k - 1][None, :, :]
        nearest = np.sqrt((gaps ** 2).sum(axis=-1)).min(axis=1)
        if np.median(nearest) > SPLICE_JUMP_PX:
            splices.append(k)
    return splices


def phase_agreement(repeats: list[int], splices: list[int], n_frames: int) -> tuple[float, float]:
    """How well one repeat phase (frame index mod 6) explains the repeats.

    Returns (within, whole): the share of repeats matching their own segment's
    most common phase, and the share matching the whole video's most common
    phase. A splice-then-resample edit gives high `within` and low `whole`.
    """
    edges = [0] + splices + [n_frames]
    matched_within = 0
    for start, end in zip(edges, edges[1:]):
        phases = Counter(k % REPEAT_PERIOD_FRAMES for k in repeats if start <= k < end)
        matched_within += max(phases.values(), default=0)
    whole = Counter(k % REPEAT_PERIOD_FRAMES for k in repeats).most_common(1)[0][1]
    return matched_within / len(repeats), whole / len(repeats)


def count_distinct_homographies(path: Path) -> int:
    """Number of distinct H matrices in a *_homography.json file (rounded to 1e-9)."""
    matrices = np.array([entry["H"] for entry in load_json(path)["homography"]])
    return len(np.unique(matrices.reshape(len(matrices), -1).round(9), axis=0))


def report_match(name: str) -> None:
    """Print the frame-mapping evidence for one match."""
    ball = load_json(LABELS_DIR / f"{name}_ball.json")
    n_frames = max(frame_index(image["file_name"]) for image in ball["images"]) + 1
    centres = ball_centres(ball)
    pairs = sum(1 for k in centres if k - 1 in centres)
    repeats = repeated_frames(centres)
    periodic = periodic_repeats(repeats)
    spacing = Counter(b - a for a, b in zip(repeats, repeats[1:]))
    splices = splice_frames(foot_points(load_json(LABELS_DIR / f"{name}_pose.json")))
    within, whole = phase_agreement(periodic, splices, n_frames)

    print(f"== {name}")
    print(f"frame indices 0..{n_frames - 1}, {len(ball['images'])} in the image list")
    print(f"missing index runs: {missing_index_runs(ball)}")
    print(f"ball-still frames: {len(repeats)} of {pairs} consecutive labelled pairs "
          f"({len(repeats) / pairs:.1%}; 1/6 = 16.7%)")
    print(f"most common spacing between ball-still frames: {spacing.most_common(5)}")
    print(f"splices: {len(splices)}, so {len(splices) + 1} segments")
    print(f"splice frames: {splices}")
    print(f"periodic repeats matching their segment's phase: {within:.1%}; "
          f"matching one phase for the whole video: {whole:.1%}")
    print(f"distinct homographies: {count_distinct_homographies(LABELS_DIR / f'{name}_homography.json')}")


def main() -> None:
    for name in MATCHES:
        report_match(name)


if __name__ == "__main__":
    main()
