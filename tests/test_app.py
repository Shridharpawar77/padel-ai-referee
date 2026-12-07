"""scripts/app.py (session M): its routes, a run's page in each state, the hosted mode's limits through real
requests, cancel, the time left and the clean-up. A throwaway server on a free port, with no worker thread, so
queued jobs stay queued; no pipeline runs."""

import dataclasses
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import cv2
import numpy as np
import pytest

from conftest import load_script
from padel import app_rules as rules

app = load_script("app")


def write_video(path, seconds: float, size=(640, 360)) -> None:
    """A small 16:9 test video at 29.97 fps (flat grey frames)."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30000 / 1001, size)
    for _ in range(round(seconds * 30000 / 1001)):
        writer.write(np.full((size[1], size[0], 3), 128, np.uint8))
    writer.release()


@pytest.fixture
def server(tmp_path, monkeypatch):
    """The app in hosted mode on a free port, its runs under tmp_path; yields a request function."""
    monkeypatch.setattr(app, "UPLOADS", tmp_path / "uploads")
    (tmp_path / "uploads").mkdir()
    app.set_mode(rules.HOSTED)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), app.make_handler())
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def request(path, data=None, headers=None):
        req = urllib.request.Request(f"http://127.0.0.1:{httpd.server_port}{path}", data=data, headers=headers or {},
                                     method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(req) as response:
                return response.status, response.read(), dict(response.headers)
        except urllib.error.HTTPError as error:
            return error.code, error.read(), dict(error.headers)

    yield request
    httpd.shutdown()
    app.set_mode(rules.LOCAL)


def upload(request, path, name="rally.mp4", address="1.2.3.4"):
    status, body, _ = request("/api/upload", path.read_bytes(), {"X-Filename": name, "X-Forwarded-For": address})
    return status, json.loads(body)


def test_hosted_mode_has_no_youtube_box_and_no_list_of_runs(server):
    status, body, _ = server("/api/config")
    config = json.loads(body)
    assert status == 200 and config["youtube"] is False and config["max_seconds"] == 60 and config["max_mb"] == 300
    assert server("/api/link", json.dumps({"url": "https://x.y/z", "start": "0", "end": "5"}).encode())[0] == 404
    assert json.loads(server("/api/runs")[1]) == []


def test_an_upload_over_60_seconds_is_refused_before_anything_runs(server, tmp_path):
    write_video(tmp_path / "long.mp4", 61)
    status, answer = upload(server, tmp_path / "long.mp4")
    assert status == 422 and "limit here is 60 seconds" in answer["error"]
    assert app.run_folders() == []                                    # nothing kept, nothing queued


def test_not_a_video_and_not_an_mp4_mov_or_mkv_are_refused(server, tmp_path):
    (tmp_path / "fake.mp4").write_bytes(b"not a video at all")
    status, answer = upload(server, tmp_path / "fake.mp4")
    assert status == 422 and "not a video" in answer["error"]
    write_video(tmp_path / "ok.mp4", 2)
    status, answer = upload(server, tmp_path / "ok.mp4", name="ok.avi")
    assert status == 415 and "mp4, mov or mkv" in answer["error"]
    assert app.run_folders() == []


def test_a_second_upload_waits_its_turn_and_a_fourth_from_one_address_is_refused(server, tmp_path):
    write_video(tmp_path / "clip.mp4", 2)
    ids = [upload(server, tmp_path / "clip.mp4")[1]["id"] for _ in range(3)]
    assert [rules.queue_position(app.all_states(), i) for i in ids] == [1, 2, 3]
    state = json.loads(server(f"/api/status/{ids[1]}")[1])
    assert state["state"] == "queued" and state["queue_position"] == 2
    status, answer = upload(server, tmp_path / "clip.mp4")
    assert status == 429 and "3 runs in the last hour" in answer["error"]
    assert upload(server, tmp_path / "clip.mp4", address="5.6.7.8")[0] == 200     # another address may


def test_the_queue_holds_five_waiting_jobs(server, tmp_path):
    write_video(tmp_path / "clip.mp4", 2)
    for k in range(5):
        assert upload(server, tmp_path / "clip.mp4", address=f"10.0.0.{k}")[0] == 200
    status, answer = upload(server, tmp_path / "clip.mp4", address="10.0.0.9")
    assert status == 503 and "already waiting" in answer["error"]


def test_with_todays_cap_reached_a_new_job_is_refused_and_the_samples_still_open(server, tmp_path, monkeypatch):
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    (site / "data" / "clips.json").write_text(json.dumps({"clips": [{"id": "shot_080", "title": "dev 80"}]}))
    (site / "index.html").write_text("<p>the demo's viewer</p>")
    monkeypatch.setattr(app, "SAMPLES", site)
    app.set_mode(dataclasses.replace(rules.HOSTED, daily_cap_s=60))
    make_run({"state": "done", "started": time.time() - 100, "ended": time.time() - 10})   # 90 s used today
    assert json.loads(server("/api/config")[1])["closed_for_today"] is True
    write_video(tmp_path / "clip.mp4", 2)
    status, answer = upload(server, tmp_path / "clip.mp4")
    assert status == 503 and answer["error"] == rules.DAILY_CAP_MESSAGE
    assert server("/samples/shot_080/")[0] == 200 and server("/samples/shot_080/data/clips.json")[0] == 200


def test_the_rate_limit_keeps_a_key_not_the_address(server, tmp_path):
    write_video(tmp_path / "clip.mp4", 2)
    job = upload(server, tmp_path / "clip.mp4", address="9.8.7.6")[1]["id"]
    saved = (app.UPLOADS / job / "state.json").read_text()
    assert "9.8.7.6" not in saved and json.loads(saved)["address"]
    assert "address" not in json.loads(server(f"/api/status/{job}")[1])          # nor is the key shown
    answer = json.loads(server("/api/address", headers={"X-Forwarded-For": "9.8.7.6"})[1])
    assert answer["from"] == "X-Forwarded-For" and answer["key"] == json.loads(saved)["address"]
    assert json.loads(server("/api/address")[1])["from"] == "socket"


def test_a_job_that_has_not_ended_is_checked_when_asked_about(server, monkeypatch):
    asked = []
    monkeypatch.setattr(app, "check_job", lambda folder, state: asked.append(folder.name))
    job = make_run({"state": "running", "stage": "rewriting at 29.97 fps, 1080p", "started": time.time()})
    server(f"/api/status/{job}")
    assert asked == [job]


def make_run(state: dict, source="My <b>rally</b>.mp4") -> str:
    folder = app.new_job(source)
    app.write_state(folder, **state)
    return folder.name


def test_a_run_page_shows_progress_until_done_then_the_viewer(server):
    job = make_run({"state": "running", "stage": "rewriting at 29.97 fps, 1080p", "started": time.time()})
    status, _, headers = server(f"/run/{job}")
    assert status == 200                   # urllib follows the redirect to /run/<id>/
    assert b"Cancel this run" in server(f"/run/{job}/")[1]
    app.write_state(app.UPLOADS / job, state="done", ended=time.time())
    (app.UPLOADS / job / "demo" / "data").mkdir(parents=True)
    (app.UPLOADS / job / "demo" / "data" / "clips.json").write_text(json.dumps({"clips": [{"id": "upload_shot_000"}]}))
    page = server(f"/run/{job}/")[1].decode()
    assert 'id="clip-label"' in page and "Download the JSON event log" in page
    assert "My &lt;b&gt;rally&lt;/b&gt;.mp4" in page and "<b>rally</b>" not in page     # the user's name, escaped
    assert "deleted 24 hours after the run" in page


@pytest.mark.parametrize("state, words", [
    ({"state": "no_court", "message": "This app needs the broadcast camera behind one end of the court."}, "behind"),
    ({"state": "failed", "message": "The run failed at the stage “detecting the ball” (ball_wasb)."}, "ball_wasb"),
    ({"state": "cancelled", "message": "Cancelled."}, "Cancelled")])
def test_a_run_that_ended_without_results_says_why(server, state, words):
    job = make_run(state)
    answer = json.loads(server(f"/api/status/{job}")[1])
    assert answer["state"] == state["state"] and words in answer["message"]
    assert b"Cancel this run" in server(f"/run/{job}/")[1]          # the progress page, which shows the message


def test_no_path_tricks_reach_a_file(server):
    assert server("/run/..%2F..%2Fetc/")[0] == 404
    assert server("/api/status/../../etc")[0] == 404
    assert server("/run/0123456789abcdef/")[0] == 404                 # a well-formed id that does not exist
    assert server("/samples/not_a_clip/")[0] == 404


def test_the_failed_stage_is_the_first_one_not_done(tmp_path):
    (tmp_path / "run_video.json").write_text(json.dumps({"stages": {"detect_shots": 1.0, "shot_features": 2.0}}))
    assert app.failed_stage(tmp_path) == "prelabel_shots"


def test_time_left_follows_the_kuwait_pace_until_stages_finish():
    total = sum(app.KUWAIT_STAGE_SECONDS.values())
    assert app.seconds_left(app.KUWAIT_MINUTES, {}, 0.0) == pytest.approx(total)
    # a run twice as slow as Kuwait on its first stages is expected to stay twice as slow
    first = {"detect_shots": 2 * app.KUWAIT_STAGE_SECONDS["detect_shots"]}
    rest = total - app.KUWAIT_STAGE_SECONDS["detect_shots"]
    assert app.seconds_left(app.KUWAIT_MINUTES, first, 0.0) == pytest.approx(2 * rest)


def test_time_left_never_reads_zero_while_a_stage_runs():
    last_name = app.stage_names()[-1]
    every_stage_but_the_last = {n: s for n, s in app.KUWAIT_STAGE_SECONDS.items() if n != last_name}
    last = app.KUWAIT_STAGE_SECONDS[last_name]
    assert app.seconds_left(app.KUWAIT_MINUTES, every_stage_but_the_last, last - 3) == pytest.approx(3)
    # the last stage has run past its estimate: no number, the page says "finishing this stage"
    assert app.seconds_left(app.KUWAIT_MINUTES, every_stage_but_the_last, last - 0.5) is None
    assert app.seconds_left(app.KUWAIT_MINUTES, every_stage_but_the_last, last + 60) is None


def test_cancel_stops_the_job_and_everything_it_started(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "UPLOADS", tmp_path)
    folder = tmp_path / "0123456789abcdef"
    folder.mkdir()
    app.write_state(folder, state="running")
    pids = tmp_path / "pids.txt"
    # a parent that starts a child, like run_clip.py starting a stage; both write their pid, then wait
    script = f"sleep 30 & echo $! >> {pids}; echo $$ >> {pids}; wait"
    thread = threading.Thread(target=app.run_child, args=(folder, ["sh", "-c", script]))
    thread.start()
    while not pids.exists() or len(pids.read_text().split()) < 2:
        time.sleep(0.05)
    app.cancel_job(folder)
    thread.join(timeout=10)
    assert not thread.is_alive() and app.read_state(folder)["state"] == "cancelled"
    for pid in pids.read_text().split():
        with pytest.raises(ProcessLookupError):
            os.kill(int(pid), 0)                                  # signal 0: does the process still exist?


def test_clean_up_deletes_only_runs_that_ended_over_24_hours_ago(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "UPLOADS", tmp_path)
    app.set_mode(rules.HOSTED)
    now = time.time()
    old, recent, running = (make_run(s) for s in ({"state": "done", "ended": now - 25 * 3600},
                                                  {"state": "done", "ended": now - 3600}, {"state": "running"}))
    assert app.clean_up(now) == [old]
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([recent, running])
    app.set_mode(rules.LOCAL)
    assert app.clean_up(now + 100 * 3600) == []                   # this Mac keeps its runs
