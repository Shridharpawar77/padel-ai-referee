"""scripts/app.py's checks on a video, its run folders and its time estimate (no pipeline run, no server)."""

import json

import pytest

from conftest import load_script

app = load_script("app")


def facts(duration_s=60.0, fps=30000 / 1001, width=1920, height=1080):
    return {"duration_s": duration_s, "fps": fps, "width": width, "height": height}


def test_a_broadcast_video_under_ten_minutes_is_accepted():
    assert app.refusal(facts()) is None
    assert app.refusal(facts(fps=60.0, width=1280, height=720)) is None       # 720p60 is rewritten to 1080p29.97


@pytest.mark.parametrize("bad, words", [({}, "no video stream"), (facts(duration_s=601), "limit is 10"),
                                        (facts(fps=25.0), "25.00 fps"), (facts(width=1440, height=1080), "16:9")])
def test_what_is_refused_and_why(bad, words):
    assert words in app.refusal(bad)


def test_frame_steps_keep_29_97_fps():
    assert app.frame_step(29.97) == 1 and app.frame_step(30.0) == 1
    assert app.frame_step(59.94) == 2 and app.frame_step(50.0) is None


def test_run_names_are_safe_folder_names():
    name = app.safe_name("../My Rally (final).MOV")
    assert name.startswith("My_Rally_final_") and "/" not in name and "." not in name
    assert app.run_folder("../../etc") is None


def test_time_left_follows_the_kuwait_pace_until_stages_finish():
    total = sum(app.KUWAIT_STAGE_SECONDS.values())
    assert app.seconds_left(app.KUWAIT_MINUTES, {}, 0.0) == pytest.approx(total)
    # a run twice as slow as Kuwait on its first stages is expected to stay twice as slow
    first = {"detect_shots": 2 * app.KUWAIT_STAGE_SECONDS["detect_shots"]}
    rest = total - app.KUWAIT_STAGE_SECONDS["detect_shots"]
    assert app.seconds_left(app.KUWAIT_MINUTES, first, 0.0) == pytest.approx(2 * rest)


def test_a_view_the_court_fit_cannot_calibrate_gets_no_page(tmp_path):
    (tmp_path / "derived" / "court").mkdir(parents=True)
    (tmp_path / "derived" / "court" / "summary.csv").write_text(
        "shot_id,method,median_line_err_px,ok_share,visual_verdict,note\n1,auto,0,0.1,,\n2,auto,0,0.0,,\n3,auto,0,1.0,,\n")
    (tmp_path / "demo" / "data").mkdir(parents=True)
    (tmp_path / "demo" / "data" / "clips.json").write_text(json.dumps({"clips": [{"id": "upload_shot_003"}]}))
    outcome = app.verdict(tmp_path)
    assert outcome["page"] is False and "cannot be calibrated" in outcome["message"]
    assert outcome["calibrated"] == "1 of 3 live shots"


def test_the_run_page_says_whose_video_it_is():
    html = app.run_page("my_clip_20261204-010000").decode()
    assert "Your video (<code>my_clip_20261204-010000</code>)" in html and 'id="clip-label"' in html
