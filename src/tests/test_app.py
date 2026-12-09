"""src/scripts/app.py (session M): its routes, a run's page in each state, the hosted mode's limits through real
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


def test_hosted_mode_has_the_youtube_box_and_no_list_of_runs(server, monkeypatch):
    # Session O: hosted mode has the YouTube box too (it had none), with its uploads' 60 s; another site is refused.
    status, body, _ = server("/api/config")
    config = json.loads(body)
    assert status == 200 and config["youtube"] is True and config["max_seconds"] == 60 and config["max_mb"] == 300
    monkeypatch.setattr(app, "fetch_details", lambda link: pytest.fail("another site never reaches yt-dlp"))
    status, body, _ = server("/api/link", json.dumps({"url": "https://x.y/z", "start": "0", "end": "5"}).encode())
    assert status == 400 and "Only a YouTube video link" in json.loads(body)["error"] and app.run_folders() == []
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
    assert "overlay drawn in" not in page                  # no overlay video made: no download offered


def test_the_overlay_videos_download_is_in_advanced_with_its_note(server):
    # Session P: the burned-in video keeps the pipeline's own words, so it is offered in Advanced, not in the banner.
    job = make_run({"state": "done", "ended": time.time()})
    (app.UPLOADS / job / "demo" / "data").mkdir(parents=True)
    (app.UPLOADS / job / "demo" / "data" / "clips.json").write_text(json.dumps({"clips": [{"id": "upload_shot_000"}]}))
    (app.UPLOADS / job / "demo" / "media").mkdir(parents=True)
    (app.UPLOADS / job / "demo" / "media" / "upload_shot_000_overlay.mp4").write_bytes(b"video")
    page = server(f"/run/{job}/")[1].decode()
    link = 'href="media/upload_shot_000_overlay.mp4" download'
    assert page.count(link) == 1 and page.index('<details id="advanced"') < page.index(link)
    assert page.index(link) < page.index("<h3>Full event log</h3>") and "pipeline's own words" in page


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


# ------------------------------------------------------------------ session O: YouTube links in both modes
# yt-dlp is never called: fetch_details is replaced by a fake that returns a video's details as yt-dlp would.

MADRID = "https://www.youtube.com/watch?v=A9ABYEeOxOs"


def fake_details(monkeypatch, duration=446.0, fps=30.0, live=False, title="The Best POINTS in All of Padel HISTORY"):
    """Replace yt-dlp's details call; returns the list of links it was asked about."""
    asked = []

    def details(link):
        asked.append(link)
        return {"title": title, "duration_s": duration, "live": live, "fps": fps}
    monkeypatch.setattr(app, "fetch_details", details)
    return asked


def link(request, url=MADRID, start="", end="", address="1.2.3.4"):
    status, body, _ = request("/api/link", json.dumps({"url": url, "start": start, "end": end}).encode(),
                              {"X-Forwarded-For": address})
    return status, json.loads(body)


@pytest.mark.parametrize("start, end, part", [("", "", (0.0, 45.0)), ("0:20", "", (20.0, 45.0)),
                                              ("", "0:30", (0.0, 30.0))])
def test_empty_times_queue_the_whole_video_or_the_rest_of_it(server, monkeypatch, start, end, part):
    asked = fake_details(monkeypatch, duration=45.0)
    status, answer = link(server, "https://youtu.be/A9ABYEeOxOs?t=3", start, end)
    state = app.read_state(app.UPLOADS / answer["id"])
    assert status == 200 and (state["start_s"], state["end_s"]) == part and state["state"] == "queued"
    assert state["link"] == MADRID == asked[0]                  # rebuilt from the video's id
    assert state["source"] == "The Best POINTS in All of Padel HISTORY"


@pytest.mark.parametrize("mode, words", [(rules.LOCAL, "up to 10 minutes"), (rules.HOSTED, "up to 60 seconds")])
def test_a_video_over_the_limit_is_refused_before_any_download_with_its_length(server, monkeypatch, mode, words):
    app.set_mode(mode)
    fake_details(monkeypatch, duration=6730.0)
    status, answer = link(server)
    assert status == 400 and answer["error"] == f"This video is 1:52:10 long. Pick a part of {words} with Start and End."
    assert app.run_folders() == []                               # nothing queued, so nothing downloaded
    status, details, _ = server(f"/api/link-details?url={MADRID}")
    details = json.loads(details)
    assert status == 200 and details["length_text"] == "1:52:10" and details["within_limit"] is False


def test_the_time_checks_hold_at_submit_whatever_the_page_sent(server, monkeypatch):
    fake_details(monkeypatch, duration=446.0)
    assert "with a colon, for example 2:10 and 2:40" in link(server, start="2.10", end="2.40")[1]["error"]
    assert "is 3 seconds long" in link(server, start="2:10", end="2:13")[1]["error"]
    assert "after the video's end" in link(server, start="7:00", end="7:40")[1]["error"]
    assert app.run_folders() == []


@pytest.mark.parametrize("url", ["https://www.youtube.com/playlist?list=PL1234567890",
                                 "https://www.youtube.com/@premierpadel", "https://vimeo.com/123456"])
def test_a_playlist_a_channel_or_another_site_is_refused_in_hosted_mode(server, monkeypatch, url):
    asked = fake_details(monkeypatch)
    assert link(server, url)[0] == 400
    status, body, _ = server(f"/api/link-details?url={url}")
    assert status == 400 and "Only a YouTube video link" in json.loads(body)["error"] and asked == []


def test_a_live_stream_or_another_frame_rate_is_refused_from_the_details(server, monkeypatch):
    fake_details(monkeypatch, fps=25.0)
    status, body, _ = server(f"/api/link-details?url={MADRID}")
    assert status == 422 and rules.FRAME_RATES_LINE in json.loads(body)["error"]
    assert link(server)[0] == 422 and app.run_folders() == []
    fake_details(monkeypatch, live=True)
    assert "live stream" in link(server)[1]["error"]


def test_youtube_refusing_says_why(server, monkeypatch):
    monkeypatch.setattr(app, "fetch_details", lambda link: "YouTube refused this link: Video unavailable")
    status, body, _ = server(f"/api/link-details?url={MADRID}")
    assert status == 502 and json.loads(body)["error"] == "YouTube refused this link: Video unavailable"


def test_the_details_route_is_rate_limited_per_address(server, monkeypatch):
    app.set_mode(dataclasses.replace(rules.HOSTED, details_per_hour=2))
    monkeypatch.setattr(app, "LOOKUPS", {})
    asked = fake_details(monkeypatch)
    ask = lambda address: server(f"/api/link-details?url={MADRID}", headers={"X-Forwarded-For": address})[0]
    assert [ask("9.9.9.9"), ask("9.9.9.9"), ask("9.9.9.9"), ask("8.8.8.8")] == [200, 200, 429, 200]
    assert len(asked) == 3                                       # the refused look-up never reached yt-dlp


def test_a_youtube_run_counts_like_an_upload(server, monkeypatch, tmp_path):
    fake_details(monkeypatch)
    for _ in range(3):
        assert link(server, start="1:10", end="1:40")[0] == 200
    status, answer = link(server, start="1:10", end="1:40")
    assert status == 429 and "3 runs in the last hour" in answer["error"]
    write_video(tmp_path / "clip.mp4", 2)
    assert upload(server, tmp_path / "clip.mp4")[0] == 429      # an upload from the same address too
    app.set_mode(dataclasses.replace(rules.HOSTED, daily_cap_s=1))
    make_run({"state": "done", "started": time.time() - 100, "ended": time.time() - 10})
    status, answer = link(server, start="1:10", end="1:40", address="5.6.7.8")
    assert status == 503 and answer["error"] == rules.DAILY_CAP_MESSAGE


def test_the_download_runs_in_the_job_with_the_size_cap_and_says_why_it_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "UPLOADS", tmp_path)
    app.set_mode(rules.HOSTED)
    folder = tmp_path / "0123456789abcdef"
    folder.mkdir()
    seen = []

    def run_child(job_folder, args, **popen):
        seen.append(args)
        popen["stdout"].write("ERROR: [youtube] A9ABYEeOxOs: The uploader has not made this video available in "
                              "your country\n")
        return 1
    monkeypatch.setattr(app, "run_child", run_child)
    answer = app.fetch_link(folder, {"link": MADRID, "start_s": 70.0, "end_s": 100.0})
    assert answer == ("The download from YouTube failed: The uploader has not made this video available in your "
                      "country")
    assert seen[0][seen[0].index("--max-filesize") + 1] == str(rules.HOSTED.max_bytes)
    app.set_mode(rules.LOCAL)

