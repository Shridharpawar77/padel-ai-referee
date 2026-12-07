"""scripts/go_live.py's pure parts (session M): the link going onto the demo page and the README, the event
matching against the Mac's run, what it reads from deploy/modal_app.py, a viewer's report, and a wrong link."""

import pytest

from conftest import load_script

go_live = load_script("go_live")


def test_the_link_goes_into_app_js_and_the_readme(tmp_path):
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "app.js").write_text('"use strict";\nconst LIVE_APP_URL = "";\nconst X = 1;\n')
    (tmp_path / "README.md").write_text("# Title\n\n- **Live app:** LIVE_APP_URL (run it on your own clip)\n")
    go_live.set_live_url("https://me--padel-ai-referee-web.modal.run", tmp_path)
    assert 'const LIVE_APP_URL = "https://me--padel-ai-referee-web.modal.run";' in (tmp_path / "demo" / "app.js").read_text()
    readme = (tmp_path / "README.md").read_text()
    assert "- **Live app:** https://me--padel-ai-referee-web.modal.run (run it on your own clip)" in readme
    go_live.set_live_url("https://other.modal.run", tmp_path)                 # a second deploy's link replaces it
    assert "https://other.modal.run (run" in (tmp_path / "README.md").read_text()


def test_a_file_without_the_line_is_refused(tmp_path):
    (tmp_path / "demo").mkdir()
    (tmp_path / "demo" / "app.js").write_text("const X = 1;\n")
    (tmp_path / "README.md").write_text("- **Live app:** LIVE_APP_URL\n")
    with pytest.raises(go_live.NotLive):
        go_live.set_live_url("https://x.modal.run", tmp_path)


def test_events_match_one_to_one_within_two_frames_by_type_and_surface():
    mac = [{"event": "contact", "surface": "floor", "frame": 100, "calls": []},
           {"event": "contact", "surface": "racket", "frame": 120, "calls": []},
           {"event": "serve", "frame": 10, "calls": [{"kind": "serve", "decision": "abstain", "leaning": "legal"}]}]
    live = [{"event": "contact", "surface": "floor", "frame": 102, "calls": []},
            {"event": "contact", "surface": "glass", "frame": 120, "calls": []},     # another surface: no match
            {"event": "serve", "frame": 13, "calls": []}]                           # 3 frames off: no match
    pairs = go_live.match_rows(mac, live)
    assert [(a["frame"], b["frame"]) for a, b in pairs] == [(100, 102)]
    assert go_live.call_summary(mac[2]) == [("serve", "abstain", "legal")]


def test_it_reads_what_modal_app_asks_for():
    resources = go_live.modal_resources()
    assert resources["GPU"] == "L4" and resources["GPU_CPUS"] > 0 and resources["FIT_MEMORY_MB"] > 0


def test_a_viewer_report_fails_on_a_console_error_or_an_empty_panel():
    drawn = {"overlay": 5, "side": 5, "view3d": 5, "video_lit": 5, "event_rows": 3, "scouting_chars": 40,
             "video_ready": 4}
    assert go_live.panels_problem("x", {"errors": [], "result": drawn}) is None
    assert "console" in go_live.panels_problem("x", {"errors": ["boom"], "result": drawn})
    assert "side" in go_live.panels_problem("x", {"errors": [], "result": {**drawn, "side": 0}})
    assert "no report" in go_live.panels_problem("x", None)


def test_a_wrong_link_stops_with_a_plain_message():
    with pytest.raises(go_live.NotLive, match="does not answer as the app"):
        go_live.app_config("http://127.0.0.1:9")                               # nothing listens on port 9
