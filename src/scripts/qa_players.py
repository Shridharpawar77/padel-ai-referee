"""QA for the player stage: a 720p clip with boxes, slots and skeletons, and a court-plane plot.

Writes data/qa/players_shot_<id>.mp4 (at most 20 s from the shot's start)
and data/qa/players_court_shot_<id>.png (foot points in court metres by
slot). Prints, per slot, the track ids that held it, so ID switches can be
counted and then checked by eye in the clip.

Usage:
    python src/scripts/qa_players.py SHOT_ID [SHOT_ID ...]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from padel import paths
from padel.court.model import model_lines  # noqa: E402
from padel.io.video import iter_frames  # noqa: E402

REPO_ROOT = paths.ROOT
DERIVED = REPO_ROOT / "data" / "derived"
QA_DIR = REPO_ROOT / "data" / "qa"
MAX_CLIP_FRAMES = 600            # plan: QA clips of at most 20 s
OUT_SIZE = (1280, 720)
SCALE = OUT_SIZE[0] / 1920
SLOT_COLOURS = {"near_left": (0, 200, 255), "near_right": (0, 255, 0), "far_left": (255, 0, 255),
                "far_right": (255, 200, 0), None: (200, 200, 200)}      # BGR
# COCO skeleton (keypoint index pairs) for drawing.
SKELETON = [(5, 7), (7, 9), (6, 8), (8, 10), (5, 6), (5, 11), (6, 12), (11, 12),
            (11, 13), (13, 15), (12, 14), (14, 16), (0, 5), (0, 6)]
KEYPOINT_MIN_SCORE = 0.3         # only draw limbs whose two ends are this confident


def draw_player(image: np.ndarray, player: dict) -> None:
    """Box, slot and track label, skeleton and foot point of one player, on a 720p image."""
    colour = SLOT_COLOURS[player["slot"]]
    x1, y1, x2, y2 = (int(v * SCALE) for v in player["box"])
    cv2.rectangle(image, (x1, y1), (x2, y2), colour, 2)
    cv2.putText(image, f"{player['slot'] or 'no slot'} #{player['track_id']}", (x1, y1 - 6),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1)
    kpts = np.array(player["kpts"])
    for a, b in SKELETON:
        if min(kpts[a, 2], kpts[b, 2]) >= KEYPOINT_MIN_SCORE:
            cv2.line(image, tuple(int(v * SCALE) for v in kpts[a, :2]), tuple(int(v * SCALE) for v in kpts[b, :2]),
                     colour, 1)
    cv2.circle(image, tuple(int(v * SCALE) for v in player["foot_px"]), 4, (0, 0, 255), -1)


def write_clip(shot_id: int, lines: list[dict], video: Path) -> None:
    """720p clip of up to MAX_CLIP_FRAMES frames with every player drawn."""
    by_frame = {line["frame"]: line["players"] for line in lines[:MAX_CLIP_FRAMES]}
    writer = cv2.VideoWriter(str(QA_DIR / f"players_shot_{shot_id:03d}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"),
                             30000 / 1001, OUT_SIZE)
    for index, frame in iter_frames(video, min(by_frame), max(by_frame) + 1):
        image = cv2.resize(frame, OUT_SIZE, interpolation=cv2.INTER_AREA)
        for player in by_frame[index]:
            draw_player(image, player)
        cv2.putText(image, f"shot {shot_id} frame {index}", (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        writer.write(image)
    writer.release()


def plot_court(shot_id: int, lines: list[dict]) -> None:
    """Foot points in court metres, coloured by slot, over the court lines."""
    fig, ax = plt.subplots(figsize=(4, 7))
    for start, end in model_lines().values():
        ax.plot([start[0], end[0]], [start[1], end[1]], color="0.4", linewidth=1)
    for slot, colour in SLOT_COLOURS.items():
        points = np.array([p["foot_m"] for line in lines for p in line["players"]
                           if p["slot"] == slot and p["foot_m"] is not None])
        if len(points):
            ax.scatter(points[:, 0], points[:, 1], s=2, color=np.array(colour[::-1]) / 255, label=str(slot))
    ax.set_xlim(-1.5, 11.5)
    ax.set_ylim(-1.5, 21.5)
    ax.set_aspect("equal")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m), near wall at 0")
    ax.set_title(f"shot {shot_id}: foot points by slot")
    ax.legend(loc="upper right", fontsize=7, markerscale=4)
    fig.tight_layout()
    fig.savefig(QA_DIR / f"players_court_shot_{shot_id:03d}.png", dpi=120)
    plt.close(fig)


def tracks_per_slot(lines: list[dict]) -> dict[str, dict[int, int]]:
    """For each slot, how many frames each track id held it: more than one id hints at an ID switch."""
    holders: dict[str, Counter] = {}
    for line in lines:
        for p in line["players"]:
            holders.setdefault(str(p["slot"]), Counter())[p["track_id"]] += 1
    return {slot: dict(counter) for slot, counter in sorted(holders.items())}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("shot_ids", type=int, nargs="+")
    args = parser.parse_args()
    video = REPO_ROOT / json.loads((DERIVED / "shots.json").read_text())["video"]
    for shot_id in args.shot_ids:
        lines = [json.loads(line) for line in
                 (DERIVED / "players" / f"shot_{shot_id:03d}.jsonl").read_text().splitlines()]
        write_clip(shot_id, lines, video)
        plot_court(shot_id, lines)
        print(f"shot {shot_id}: tracks per slot {tracks_per_slot(lines)}")


if __name__ == "__main__":
    main()
