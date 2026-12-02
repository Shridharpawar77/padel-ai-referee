"""scripts/run_video.py's plan of stages, and its refusal to write into the frozen data/ folder."""

from pathlib import Path

import pytest

from conftest import load_script

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_every_stage_exists_and_points_at_the_runs_data_folder(tmp_path):
    plan = load_script("run_video").stages(tmp_path / "clip.mp4", tmp_path / "run", "other_", 4)
    for name, command in plan:
        assert (REPO_ROOT / "scripts" / command[0]).exists(), name
        assert str(tmp_path / "run") in command, name
    commands = dict(plan)
    assert "--no-click-references" in commands["fit_court"] and "--no-verdicts" in commands["cameras"]
    assert commands["demo"][-3:] == ["--prefix", "other_", "--unseen"]
    assert [name for name, _ in plan][0] == "detect_shots" and [name for name, _ in plan][-1] == "demo"


def test_it_refuses_the_frozen_data_folder(monkeypatch):
    monkeypatch.setattr("sys.argv", ["run_video.py", "--video", "x.mp4", "--data", str(REPO_ROOT / "data"),
                                     "--prefix", "x_"])
    with pytest.raises(SystemExit, match="frozen Rotterdam run"):
        load_script("run_video").main()


def test_a_video_outside_the_repo_is_named_by_its_absolute_path(tmp_path):
    video_name = load_script("detect_shots").video_name
    assert video_name(REPO_ROOT / "data" / "raw" / "MO6ZyevAtdU.mp4") == "data/raw/MO6ZyevAtdU.mp4"
    assert video_name(tmp_path / "clip.mp4") == str((tmp_path / "clip.mp4").resolve())
