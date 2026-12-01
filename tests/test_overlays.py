"""Tests for the rally tool's overlays from synthetic files in session A's formats."""

import json
from pathlib import Path

import numpy as np

from padel.labelling.overlays import ShotOverlays, draw_overlays
from padel.labelling.view import FrameView

COURT_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "court.yaml"

# Image px -> court m for a top-down view: x_m = (x_px - 460) / 100, y_m = (1040 - y_px) / 50.
H_TOP_DOWN = [[0.01, 0.0, -4.6], [0.0, -0.02, 20.8], [0.0, 0.0, 1.0]]


def write_shot_files(derived: Path) -> None:
    (derived / "ball" / "wasb_tennis").mkdir(parents=True)
    (derived / "ball" / "wasb_tennis" / "shot_3.csv").write_text("frame,rank,x,y,score\n10,1,500,400,0.9\n")
    (derived / "players").mkdir()
    players = [{"frame": 10, "players": [
        {"track_id": 1, "slot": "near_left", "box": [400, 600, 500, 900], "score": 0.9},
        {"track_id": 2, "slot": "far_right", "box": [1200, 200, 1260, 330], "score": 0.8},
        {"track_id": 3, "slot": None, "box": [0, 0, 50, 50], "score": 0.5}]}]
    (derived / "players" / "shot_3.jsonl").write_text("\n".join(json.dumps(p) for p in players) + "\n")
    (derived / "court").mkdir()
    samples = [{"frame": 0, "H": H_TOP_DOWN, "line_err_px": 9.0, "ok": False},
               {"frame": 10, "H": H_TOP_DOWN, "line_err_px": 2.0, "ok": True}]
    # Session A pads shot ids to 3 digits (shot_003.json); the ball and player files above are unpadded.
    (derived / "court" / "shot_003.json").write_text(json.dumps({"meta": {}, "shot_id": 3, "method": "auto",
                                                                  "samples": samples}))


def test_overlays_load_and_find_the_nearest_slotted_player(tmp_path):
    write_shot_files(tmp_path)
    overlays = ShotOverlays(tmp_path, "wasb_tennis", COURT_CONFIG)
    assert overlays.ball_peaks(3, 10)[0]["x"] == 500.0
    assert overlays.ball_peaks(3, 11) == [] and overlays.ball_peaks(99, 10) == []
    assert overlays.nearest_slot(3, 10, 450, 700) == "near_left"          # inside its box
    assert overlays.nearest_slot(3, 10, 1300, 250) == "far_right"
    # Inside the box of a player with no slot: that player is skipped; near_left is next nearest.
    assert overlays.nearest_slot(3, 10, 25, 25) == "near_left"
    assert overlays.homography(3, 0) is not None                          # the nearest ok sample
    assert overlays.homography(99, 0) is None


def test_court_lines_are_drawn_where_h_puts_them(tmp_path):
    write_shot_files(tmp_path)
    overlays = ShotOverlays(tmp_path, "wasb_tennis", COURT_CONFIG)
    view = FrameView(1920, 1080, 1920)                    # scale 1, so display = source
    display = np.zeros((1080, 1920, 3), np.uint8)
    draw_overlays(display, view, overlays, 3, 10, "court lines")
    # The net (y = 10 m) maps to image row 1040 - 10 * 50 = 540, from x 460 to 1460.
    # (700, 300) is x = 2.4 m, y = 14.8 m: on no court line.
    assert display[540, 700].any() and not display[300, 700].any()
