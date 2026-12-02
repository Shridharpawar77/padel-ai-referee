"""Tests for the demo data tools in demo/tools/ (pure parts only; cutting video needs ffmpeg and the source)."""

import importlib.util
import json
from pathlib import Path

DEMO_TOOLS = Path(__file__).resolve().parents[1] / "demo" / "tools"


def load_tool(name: str):
    """Import demo/tools/<name>.py (not a package)."""
    spec = importlib.util.spec_from_file_location(name, DEMO_TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_overlay_keeps_the_ball_only_above_the_threshold():
    tool = load_tool("export_clip")
    candidates = {100: [{"rank": 1, "x": 10.0, "y": 20.0, "score": 0.8}], 101: [{"rank": 1, "x": 5.0, "y": 5.0, "score": 0.3}]}
    players = {100: [{"slot": "near_left", "box": [1, 2, 3, 4], "foot_m": [2.0, 3.0]}]}
    frames = tool.overlay_frames(candidates, players, 100, 103, threshold=0.5)
    assert [f["frame"] for f in frames] == [100, 101, 102]
    assert frames[0]["ball"] == [10.0, 20.0] and frames[1]["ball"] is None and frames[2]["ball"] is None
    assert frames[0]["players"] == [{"slot": "near_left", "box": [1, 2, 3, 4], "court_m": [2.0, 3.0]}]


def test_add_clip_replaces_by_id(tmp_path):
    tool = load_tool("export_clip")
    path = tmp_path / "clips.json"
    tool.add_clip(path, {"id": "a", "title": "one"})
    tool.add_clip(path, {"id": "b", "title": "two"})
    tool.add_clip(path, {"id": "a", "title": "one again"})
    assert [(c["id"], c["title"]) for c in json.loads(path.read_text())["clips"]] == [("b", "two"), ("a", "one again")]


def test_sample_events_are_a_valid_rally_log():
    from padel.io.event_log import RallyLog
    data = json.loads((DEMO_TOOLS.parent / "data" / "sample" / "events.json").read_text())
    log = RallyLog.from_json(json.dumps(data["rallies"][0]))
    assert log.validate() == []
