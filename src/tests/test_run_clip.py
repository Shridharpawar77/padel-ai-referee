"""src/scripts/run_clip.py (session M): no court, no guess; and the stages the app shows."""

import json

import pytest

from conftest import load_script

run_clip = load_script("run_clip")
HEADER = "shot_id,method,median_line_err_px,ok_share,visual_verdict,note\n"


def write_summary(run, ok_shares):
    (run / "derived" / "court").mkdir(parents=True)
    rows = "".join(f"{k},auto,0,{share},,\n" for k, share in enumerate(ok_shares))
    (run / "derived" / "court" / "summary.csv").write_text(HEADER + rows)


@pytest.mark.parametrize("ok_shares, found", [([1.0, 0.9, 0.0], True), ([1.0, 0.0], True), ([0.1, 0.0, 1.0], False),
                                              ([], False)])
def test_the_court_is_found_on_at_least_half_the_live_shots(tmp_path, ok_shares, found):
    write_summary(tmp_path, ok_shares)
    assert run_clip.court_found(tmp_path) is found


def test_no_live_shot_at_all_means_no_court(tmp_path):
    assert run_clip.court_found(tmp_path) is False                 # no summary: the court fit found no live shot


def test_without_a_court_the_run_stops_with_the_plain_message(tmp_path):
    write_summary(tmp_path, [0.0, 0.2])
    with pytest.raises(SystemExit) as stop:
        run_clip.stop_without_court(tmp_path)
    assert stop.value.code == run_clip.NO_COURT_EXIT
    stopped = json.loads((tmp_path / "stopped.json").read_text())
    assert stopped["message"].startswith("This app needs the broadcast camera behind one end of the court.")
    assert stopped["calibrated"] == "0 of 2 live shots"


def test_the_fit_works_on_the_longest_rallies_first():
    # Session S: an app run has a clip for every rally; the whole-rally fit takes the longest first.
    run_fit = load_script("run_fit")
    clips = [{"id": "a", "n_frames": 300}, {"id": "b", "n_frames": 900}, {"id": "c", "n_frames": 300},
             {"id": "d", "n_frames": 600}]
    assert [c["id"] for c in run_fit.fit_order(clips)] == ["b", "d", "a", "c"]


def test_the_stages_end_with_the_page_data_and_the_overlay_video():
    names = run_clip.stage_names()
    assert names[0] == "detect_shots" and names[-3:] == ["demo", "page_data", "overlay_video"]
    assert "fit_court" in names
