"""Optional overlays for the rally tool, drawn from session A's per-shot outputs when they exist.

- ball candidates: data/derived/ball/<model>/shot_<id>.csv (rank 1-3 peaks)
- players:         data/derived/players/shot_<id>.jsonl (boxes and slots)
- court lines:     data/derived/court/shot_<id>.json (H from image px to court m)

Files are read on first use and kept per shot. A missing file just means no
overlay. The rally tool only draws these on dev frames: on eval frames the
labels must not lean on the models they will be used to score.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import yaml

from padel.evaluation.ball import read_candidates
from padel.labelling.view import CYAN, GREEN, ORANGE, RED, FrameView, put_text

PEAK_COLOURS = {1: RED, 2: ORANGE, 3: CYAN}
PEAK_RADIUS_PX = 7


class ShotOverlays:
    """A's per-shot outputs, loaded lazily and cached by shot id."""

    def __init__(self, derived_dir: Path, ball_model: str, court_config: Path):
        self.derived_dir, self.ball_model = Path(derived_dir), ball_model
        court = yaml.safe_load(Path(court_config).read_text())
        self.court_lines_m = [(court["landmarks"][line["from"]], court["landmarks"][line["to"]])
                              for line in court["lines"].values()]
        self.cache: dict[tuple[str, int], object] = {}

    def load(self, kind: str, shot_id: int):
        """The parsed file of one kind for one shot, or None if it does not exist."""
        key = (kind, shot_id)
        if key not in self.cache:
            folders = {"ball": (self.derived_dir / "ball" / self.ball_model, ".csv"),
                       "players": (self.derived_dir / "players", ".jsonl"),
                       "court": (self.derived_dir / "court", ".json")}
            path = shot_file(*folders[kind], shot_id)
            self.cache[key] = None if path is None else parse(kind, path)
        return self.cache[key]

    def ball_peaks(self, shot_id: int, frame: int) -> list[dict]:
        """Up to 3 ball candidates on a frame."""
        candidates = self.load("ball", shot_id)
        return candidates.get(frame, []) if candidates else []

    def players(self, shot_id: int, frame: int) -> list[dict]:
        """Tracked players on a frame: box, slot, foot_px..."""
        by_frame = self.load("players", shot_id)
        return by_frame.get(frame, []) if by_frame else []

    def homography(self, shot_id: int, frame: int) -> np.ndarray | None:
        """H (image px -> court m) from the ok sample nearest the frame, or None."""
        court = self.load("court", shot_id)
        samples = [s for s in court["samples"] if s["ok"]] if court else []
        if not samples:
            return None
        return np.array(min(samples, key=lambda s: abs(s["frame"] - frame))["H"], dtype=float)

    def nearest_slot(self, shot_id: int, frame: int, x: float, y: float) -> str | None:
        """Slot of the player whose box is nearest (x, y) px; inside a box counts as distance 0."""
        def distance(player: dict) -> float:
            x1, y1, x2, y2 = player["box"]
            return float(np.hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)))
        slotted = [p for p in self.players(shot_id, frame) if p.get("slot")]
        return min(slotted, key=distance)["slot"] if slotted else None


def shot_file(folder: Path, suffix: str, shot_id: int) -> Path | None:
    """A per-shot file: shot_002.csv (session A pads ids to 3 digits) or shot_2.csv; None if neither exists."""
    for name in (f"shot_{shot_id:03d}{suffix}", f"shot_{shot_id}{suffix}"):
        if (folder / name).exists():
            return folder / name
    return None


def parse(kind: str, path: Path):
    """Read one of A's files: candidates by frame, players by frame, or the court JSON."""
    if kind == "ball":
        return read_candidates([path])
    if kind == "players":
        lines = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        return {entry["frame"]: entry["players"] for entry in lines}
    return json.loads(path.read_text())


def draw_overlays(display: np.ndarray, view: FrameView, overlays: ShotOverlays, shot_id: int, frame: int,
                  which: str) -> None:
    """Draw the chosen overlay ("ball candidates", "players", "court lines" or "all") on the display."""
    if which in ("ball candidates", "all"):
        for peak in overlays.ball_peaks(shot_id, frame):
            cv2.circle(display, view.to_display(peak["x"], peak["y"]), PEAK_RADIUS_PX,
                       PEAK_COLOURS.get(peak["rank"], CYAN), 1, cv2.LINE_AA)
    if which in ("players", "all"):
        for player in overlays.players(shot_id, frame):
            x1, y1, x2, y2 = player["box"]
            cv2.rectangle(display, view.to_display(x1, y1), view.to_display(x2, y2), GREEN, 1)
            put_text(display, str(player.get("slot") or "?"), view.to_display(x1, y1 - 4), GREEN)
    if which in ("court lines", "all"):
        homography = overlays.homography(shot_id, frame)
        if homography is not None:
            draw_court_lines(display, view, homography, overlays.court_lines_m)


def draw_court_lines(display: np.ndarray, view: FrameView, homography: np.ndarray,
                     lines_m: list[tuple[list, list]]) -> None:
    """Project the court model's lines into the image with the inverse of H and draw them."""
    to_image = np.linalg.inv(homography)
    for start, end in lines_m:
        points = cv2.perspectiveTransform(np.array([[start, end]], dtype=float), to_image)[0]
        cv2.line(display, view.to_display(*points[0]), view.to_display(*points[1]), CYAN, 1, cv2.LINE_AA)
