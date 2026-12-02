"""Readers for session A's per-shot derived files, shared by the events stages.

Layout (shared data contract, docs/overnight_report.md):
- data/derived/shots.json: every shot's span (end_frame exclusive) and the fps.
- data/derived/shot_prelabels.json: the zero-shot pre-label and p_live per shot.
- data/derived/court/shot_NNN.json: a homography (image px -> court m) every
  10 frames, each with an `ok` flag (visual verdicts already applied).
- data/derived/players/shot_NNN.jsonl: one line per frame, the 4 players
  with slot, box, foot point and 17 COCO keypoints.
- data/derived/ball/<model>/shot_NNN.csv: up to 3 heatmap peaks per frame.

Per-shot files are named with a zero-padded shot id (CLAUDE.md).
"""

from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import numpy as np

from padel.court.camera import Camera

REPO_ROOT = Path(__file__).resolve().parents[3]
DERIVED = REPO_ROOT / "data" / "derived"
EVENTS_DIR = DERIVED / "events"
# Session A's rule for candidate live shots until reviewed shot labels exist:
# pre-label live, or p_live at least 0.3 (a low bar, so few live shots are lost).
LIVE_MIN_P = 0.3
# Court and camera samples are every 10 frames; use one up to 1 s away (session
# A's rule for players: the main camera moves little in that time).
MAX_SAMPLE_GAP_FRAMES = 30


def shot_name(shot_id: int, suffix: str) -> str:
    """shot_002.csv for (2, ".csv")."""
    return f"shot_{shot_id:03d}{suffix}"


def load_shots(path: Path = DERIVED / "shots.json") -> dict[int, dict]:
    """{shot_id: shot} from shots.json (start_frame, end_frame exclusive, start_s, end_s)."""
    return {shot["shot_id"]: shot for shot in json.loads(Path(path).read_text())["shots"]}


def video_fps(path: Path = DERIVED / "shots.json") -> Fraction:
    """The source video's exact frame rate, as recorded in shots.json ("30000/1001")."""
    return Fraction(json.loads(Path(path).read_text())["fps"])


def source_video(path: Path = DERIVED / "shots.json") -> Path:
    """Absolute path of the source video named in shots.json."""
    return REPO_ROOT / json.loads(Path(path).read_text())["video"]


def candidate_live_shot_ids(path: Path = DERIVED / "shot_prelabels.json") -> list[int]:
    """Shots whose pre-label is live or whose p_live is at least LIVE_MIN_P (session A's rule)."""
    prelabels = json.loads(Path(path).read_text())["shots"]
    return sorted(p["shot_id"] for p in prelabels if p["prelabel"] == "live" or p["p_live"] >= LIVE_MIN_P)


def load_court_samples(shot_id: int, court_dir: Path = DERIVED / "court") -> tuple[np.ndarray, list[np.ndarray]]:
    """Frames and homographies (image px -> court m) of a shot's ok court samples; empty if none."""
    path = court_dir / shot_name(shot_id, ".json")
    samples = json.loads(path.read_text())["samples"] if path.exists() else []
    good = [s for s in samples if s["ok"]]
    return np.array([s["frame"] for s in good], dtype=int), [np.array(s["H"], dtype=float) for s in good]


def load_cameras(shot_id: int, camera_dir: Path = EVENTS_DIR / "camera") -> tuple[np.ndarray, list[Camera]]:
    """Frames and cameras of a shot's ok camera samples (scripts/build_cameras.py); empty if none."""
    path = camera_dir / shot_name(shot_id, ".json")
    samples = json.loads(path.read_text())["samples"] if path.exists() else []
    good = [s for s in samples if s["ok"]]
    cameras = [Camera(s["f_px"], np.array(s["R"]), np.array(s["t"])) for s in good]
    return np.array([s["frame"] for s in good], dtype=int), cameras


def nearest_sample(frame: int, frames: np.ndarray, items: list, max_gap: int = MAX_SAMPLE_GAP_FRAMES):
    """The item of the sample nearest a frame, if it is at most max_gap frames away; else None."""
    if len(frames) == 0:
        return None
    k = int(np.argmin(np.abs(frames - frame)))
    return items[k] if abs(int(frames[k]) - frame) <= max_gap else None


def load_players(shot_id: int, players_dir: Path = DERIVED / "players") -> dict[int, list[dict]]:
    """{frame: [player, ...]} from a shot's player file; empty if the file is missing."""
    path = players_dir / shot_name(shot_id, ".jsonl")
    if not path.exists():
        return {}
    entries = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return {entry["frame"]: entry["players"] for entry in entries}
