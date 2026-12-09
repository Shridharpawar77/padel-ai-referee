"""The AI referee as a web app (session M, built on session G's local app): upload a clip or give a YouTube link
(with a start and an end, or none for the whole video) and get the demo's referee page for it.

Two modes from the same code (their limits: padel.app_rules):
- local (the default): http://localhost:8003 on this Mac; uploads and links up to 10 minutes, links fetched with the
  venv's yt-dlp (only for videos you have the right to use), every run kept in data/uploads/<id>/;
- hosted: a public page: uploads and YouTube video links (session O) of 60 s at most (uploads 300 MB), one job at a
  time with at most 5 waiting, 3 jobs per address per hour, 2 hours of processing per UTC day across everyone, every
  upload and result deleted 24 hours after its job ends; port $PORT (7860 by default).

Routes:
- GET  /                         the home page (src/upload/index.html and src/upload/home.js)
- GET  /api/config               the mode, its limits and whether today's cap is reached, for the home page
- GET  /api/address              where this request's address came from (the proxy's header or the socket) and
                                 its salted key: lets src/scripts/go_live.py check the rate limit's address on a host
- GET  /api/runs                 earlier runs, newest first (local mode only)
- POST /api/upload               a video's bytes (header X-Filename: only its suffix is used), checked, then queued
- GET  /api/link-details?url=   a link's video: title, length, frame rate and whether it fits the limit, from yt-dlp
                                 without downloading (session O; rate-limited per address in hosted mode)
- POST /api/link                 {"url", "start", "end"}: checked again against the video's details (empty times: the
                                 video's start and end), then queued; the job downloads the part with yt-dlp
- GET  /api/status/<id>          a run: state, stage, stages done, time so far and left, place in the queue, fit
- POST /api/cancel/<id>          stop a queued or running job and everything it started
- GET  /run/<id>/                the run's own page: its progress, then the demo's viewer on its clips
- GET  /run/<id>/event_log.json  the run's rally logs, as a download
- GET  /samples/<clip>/          one of the demo's clips in the demo's viewer (the exported site, dist/site/)

The run folders are the app's only record: each run's state.json says whether it waits, runs or ended, and the
queue, the rate limit and the daily cap are read from them (padel.app_rules). A job: check the upload with ffprobe
in a temporary folder (nothing is kept from a refused upload), rewrite it at a constant 29.97 fps in 1080p, run
src/scripts/run_clip.py (the frozen pipeline and the page's data), then start the whole-rally fit in the background
(src/scripts/run_fit.py). Here one worker thread runs the jobs, oldest first; src/deploy/modal_app.py swaps the hooks
below so that each job runs on a GPU container and the fit on a CPU container, with the run folders on a Volume.

Usage:
    ~/.venvs/padel-cv/bin/python src/scripts/app.py                    # then open http://localhost:8003
    ~/.venvs/padel-cv/bin/python src/scripts/app.py --mode hosted       # port $PORT, or 7860
"""

from __future__ import annotations

import argparse
import dataclasses
import html
import json
import mimetypes
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from padel import paths
from padel import app_rules as rules

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package; reuse two of its scripts
from review_server import byte_range, inside  # noqa: E402  (the review server's file helpers)
from run_clip import NO_COURT_EXIT, stage_names  # noqa: E402  (the entry point's stages)

REPO = paths.ROOT
UPLOADS = REPO / "data" / "uploads"
SAMPLES = REPO / "dist" / "site"           # the exported demo page: the 8 clips' precomputed data and videos
CHUNK_BYTES = 1 << 20
TARGET_FPS = "30000/1001"
TARGET_SIZE = (1920, 1080)                 # pixel thresholds were set on 1080p broadcast footage (CLAUDE.md)
# The rewrite is lossless (x264 -qp 0, as the Kuwait window's): the pipeline reads the upload's own decoded pixels,
# as the demo read its source's. A lossy rewrite (CRF 14, the earlier app's) was one encode too many: on a 20 s
# Rotterdam cut it moved pixels by 0.65 grey levels on average and the court's cold fit then failed on the one
# frame it had passed on, so the run stopped with "no court" (session M, decisions.md). About 270 MB a minute of
# 1080p; the rewrite is deleted when its job ends (the upload is kept until the run is).
NORMALISE_QP = 0
CLEAN_EVERY_S = 600                        # hosted mode looks for expired runs every 10 minutes
WORKER_IDLE_S = 2.0                        # with nothing queued, the worker looks again this often (or when woken)
# Seconds each stage took per minute of video on this Mac (the Kuwait window, src/scripts/run_video.py: 1,513 s
# for 3.0 minutes), for the estimate of the time left; scaled by how fast this run's finished stages went.
# Session M's two stages, at the same scale (seconds per Kuwait's 3.0 minutes) from dev 80's 22.8 s on this Mac:
# page_data 0.9 s, overlay_video 4.0 s (docs/final_report_M.md, item 1).
KUWAIT_STAGE_SECONDS = {"detect_shots": 108.5, "shot_features": 52.5, "prelabel_shots": 5.0, "fit_court": 83.2,
                        "check_court_jumps": 17.4, "players_detect": 463.9, "ball_wasb": 150.2,
                        "players_assign": 496.5, "ball_tracks": 0.6, "cameras": 4.1, "flights": 81.8,
                        "contacts": 1.3, "rallies": 1.1, "identities": 15.1, "scouting": 0.6, "demo": 31.5,
                        "page_data": 7.1, "overlay_video": 31.6}
KUWAIT_MINUTES = 5395 / (30000 / 1001) / 60
# Under a second left while a stage still runs means the stage has run past its estimate: the page says
# "finishing this stage" rather than "0 s" (session H).
MIN_LEFT_S = 1.0
CANCEL_GRACE_S = 5.0                       # a cancelled job's processes get this long after SIGTERM, then SIGKILL
STAGE_WORDS = {"detect_shots": "finding the camera cuts", "shot_features": "describing each shot",
               "prelabel_shots": "picking the live-play shots", "fit_court": "finding the court lines",
               "check_court_jumps": "checking the court fit", "players_detect": "detecting the players",
               "ball_wasb": "detecting the ball", "players_assign": "tracking the four players and their poses",
               "ball_tracks": "linking the ball's track", "cameras": "fitting the camera",
               "flights": "fitting the ball's flights", "contacts": "finding bounces and hits",
               "rallies": "the rally log and its calls", "identities": "naming the players",
               "scouting": "scouting the players", "demo": "cutting the clips for the page",
               "page_data": "the page's views", "overlay_video": "the video with the overlay"}
WAITING_STATES = ("queued", "running")     # a job in one of these has not ended

MODE = rules.LOCAL                         # set by main()
STATE_LOCK = threading.Lock()
# One admission at a time: the queue, rate-limit and cap checks and the new run's "queued" state are one step, so
# two uploads at once cannot both take the queue's last place. (On Modal one web container takes every request.)
ADMIT_LOCK = threading.Lock()
WAKE = threading.Event()                   # set when a job is queued, so the worker does not wait WORKER_IDLE_S
# The process each job is waiting on, by job id. Each leads its own process group, so cancelling a job stops it and
# everything it started (run_clip.py's stages, ffmpeg, yt-dlp).
CHILDREN: dict[str, subprocess.Popen] = {}
CHILDREN_LOCK = threading.Lock()
# Session O: when each address (its salted key) looked up a link's details, for the mode's details_per_hour. Kept in
# this process's memory: a look-up starts no job and costs only a yt-dlp call, so a count that starts again when the
# web container sleeps (after minutes without a request) is enough; the runs themselves are counted from the run
# folders like uploads.
LOOKUPS: dict[str, list[float]] = {}
LOOKUPS_LOCK = threading.Lock()


# ------------------------------------------------------------------ hooks for a host with shared storage
# On this Mac and in the Docker image the run folders are on a local disk and one worker thread runs the jobs.
# src/deploy/modal_app.py replaces these functions: there the run folders are on a Modal Volume, each job runs on a GPU
# container and the whole-rally fit on a CPU container.

def after_write() -> None:
    """Called after every state write (Modal: commit the Volume, so other containers see it)."""


def before_read() -> None:
    """Called before a request reads a run (Modal: reload the Volume, to see other containers' writes)."""


def submit_job(folder: Path) -> None:
    """A job was queued: wake the worker thread (Modal: start the job on the GPU function)."""
    WAKE.set()


def check_job(folder: Path, state: dict) -> None:
    """Asked about a job that has not ended (Modal: if its GPU call ended without writing its end, say it failed).
    Here the worker thread writes every end itself."""


def local_copy(path: Path) -> Path:
    """The file to stream for a run's file (Modal: a copy on the web container's own disk, so no Volume file stays
    open while a browser streams it: Modal cannot reload a Volume with files open)."""
    return path


# ------------------------------------------------------------------ run folders and their state

def read_state(folder: Path) -> dict:
    """A run's state.json, or {} before it exists."""
    path = folder / "state.json"
    return json.loads(path.read_text()) if path.exists() else {}


def write_state(folder: Path, **fields) -> None:
    """Merge fields into a run's state.json (one writer at a time: the worker and a cancel can race)."""
    with STATE_LOCK:
        temporary = folder / "state.json.tmp"
        temporary.write_text(json.dumps({**read_state(folder), **fields}, indent=1) + "\n")
        temporary.replace(folder / "state.json")
        after_write()


def run_folders() -> list[Path]:
    """Every run folder (hidden files beside them, such as the address salt, are not runs)."""
    if not UPLOADS.exists():
        return []
    return [f for f in UPLOADS.iterdir() if f.is_dir() and rules.JOB_ID.fullmatch(f.name)]


def all_states() -> list[dict]:
    """Every run's state, each with its "id": what the queue, the rate limit and the daily cap are read from."""
    return [{**read_state(folder), "id": folder.name} for folder in run_folders()]


def run_folder(job_id: str) -> Path | None:
    """data/uploads/<id>/ if the id is a well-formed id of a run that exists (no path tricks), else None."""
    if not rules.JOB_ID.fullmatch(job_id or ""):
        return None
    folder = UPLOADS / job_id
    return folder if folder.is_dir() else None


def new_job(source: str, **fields) -> Path:
    """A new run folder under a random id, with its first state; source is what the user called it (shown on the
    page, escaped, never used in a path)."""
    folder = UPLOADS / rules.new_job_id()
    folder.mkdir(parents=True)
    write_state(folder, state="new", created=time.time(), source=source, **fields)
    return folder


def cancelled(folder: Path) -> bool:
    """Has the job been cancelled from the page?"""
    return read_state(folder).get("state") == "cancelled"


def address_salt() -> bytes:
    """The random secret the rate limit's address keys are made with, kept beside the runs (made once)."""
    path = UPLOADS / ".address_salt"
    if not path.exists():
        UPLOADS.mkdir(parents=True, exist_ok=True)
        path.write_bytes(secrets.token_bytes(16))
        after_write()
    return path.read_bytes()


# ------------------------------------------------------------------ processes

def run_child(folder: Path, args: list[str], **popen) -> int:
    """Run one command (an argument list) for a job as the leader of a new process group, so cancel_job can stop
    it and all it starts; wait for it and return its exit code."""
    process = subprocess.Popen(args, start_new_session=True, **popen)
    with CHILDREN_LOCK:
        CHILDREN[folder.name] = process
    if cancelled(folder):                  # cancelled between the last check and the start: stop it at once
        stop_group(process)
    process.wait()
    with CHILDREN_LOCK:
        CHILDREN.pop(folder.name, None)
    return process.returncode


def stop_group(process: subprocess.Popen) -> None:
    """Stop a process and every process in its group: SIGTERM, then SIGKILL to whatever is left after
    CANCEL_GRACE_S (a stage busy in native code may not stop at once)."""
    os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=CANCEL_GRACE_S)
    except subprocess.TimeoutExpired:      # the leader ignored SIGTERM: SIGKILL below stops it
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    # Every process in the group has already stopped: Linux says ProcessLookupError; macOS says PermissionError
    # while the stopped processes are not yet reaped (seen on this Mac, session H).
    except (ProcessLookupError, PermissionError):
        pass


def stop_job(folder: Path) -> None:
    """Stop the process a job is waiting on, with its whole group (src/deploy/modal_app.py swaps this: there it cancels
    the job's GPU call)."""
    with CHILDREN_LOCK:
        process = CHILDREN.get(folder.name)
    if process is not None:
        stop_group(process)


def cancel_job(folder: Path) -> None:
    """Cancel a queued or running job: mark it cancelled (which takes it out of the queue), stop what it runs."""
    write_state(folder, state="cancelled", ended=time.time(), message="Cancelled.")
    stop_job(folder)


# ------------------------------------------------------------------ one job

def fetch_link(folder: Path, state: dict) -> Path | str:
    """Download the link's chosen part with the venv's yt-dlp (in the job, never in a web request); the file, or why
    it failed in plain words (yt-dlp's own reason, for example a video not available in this country)."""
    target = folder / "source_link.mp4"
    with (folder / "fetch.log").open("w") as log:
        code = run_child(folder, rules.youtube_args(state["link"], state["start_s"], state["end_s"], target,
                                                    MODE.max_bytes), stdout=log, stderr=subprocess.STDOUT)
    if code != 0 or not target.exists():
        site = "YouTube" if rules.youtube_video_id(state["link"]) else "the video's site"
        return f"The download from {site} failed: {rules.ytdlp_error((folder / 'fetch.log').read_text())}"
    return target


def fetch_details(link: str) -> dict | str:
    """A link's details from yt-dlp, without downloading (padel.app_rules.parse_details), or why it failed in plain
    words. The tests replace this function, so no test calls YouTube."""
    try:
        done = subprocess.run(rules.details_args(link), capture_output=True, text=True,
                              timeout=rules.DETAILS_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return f"YouTube did not answer within {rules.DETAILS_TIMEOUT_S} seconds; please try again."
    if done.returncode != 0:
        return "YouTube refused this link: " + rules.ytdlp_error(done.stdout + done.stderr)
    return rules.parse_details(done.stdout)


def normalise(folder: Path, source: Path, out: Path) -> int:
    """Rewrite a video as constant 29.97 fps 1080p lossless H.264 with no audio, so its container's frame count is
    the number of frames it decodes (run_video.py needs that); 59.94 or 60 fps footage keeps every other frame. A
    29.97 fps 1080p upload keeps its decoded pixels exactly."""
    return run_child(folder, ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-an", "-vf",
                              f"fps={TARGET_FPS},scale={TARGET_SIZE[0]}:{TARGET_SIZE[1]}", "-c:v", "libx264", "-qp",
                              str(NORMALISE_QP), "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)])


def run_pipeline(folder: Path) -> int:
    """src/scripts/run_clip.py on the job's video into its folder, output to run.log; its exit code."""
    with (folder / "run.log").open("w") as log:
        return run_child(folder, [sys.executable, str(paths.SCRIPTS / "run_clip.py"), "--video",
                                  str(folder / "video.mp4"), "--out", str(folder)],
                         stdout=log, stderr=subprocess.STDOUT, cwd=REPO)


def start_fit(folder: Path) -> None:
    """Start the whole-rally fit in the background (src/scripts/run_fit.py), its own process group; it writes
    fit_state.json (src/deploy/modal_app.py swaps this for a CPU container)."""
    with (folder / "fit.log").open("w") as log:
        subprocess.Popen([sys.executable, str(paths.SCRIPTS / "run_fit.py"), "--run", str(folder)],
                         cwd=REPO, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)


def prepare(folder: Path, state: dict) -> str | None:
    """Fetch a link (local mode), check the video, rewrite it: None when video.mp4 is ready, else why not."""
    source = folder / state["file"] if state.get("file") else None
    if state.get("link"):
        write_state(folder, stage="fetching the link")
        source = fetch_link(folder, state)
        if isinstance(source, str):
            return source
        reason = rules.refusal(rules.probe(source), MODE, rules.SECTION_SLACK_S)
        if reason:
            return reason
    write_state(folder, stage="rewriting at 29.97 fps, 1080p")
    if normalise(folder, source, folder / "video.mp4") != 0 and not cancelled(folder):
        return "ffmpeg could not rewrite this video."
    return None


def finish(folder: Path, code: int) -> None:
    """The job's outcome from run_clip.py's exit code, in plain words; on success the fit starts."""
    if code == NO_COURT_EXIT:
        stopped = json.loads((folder / "stopped.json").read_text())
        write_state(folder, state="no_court", ended=time.time(), message=stopped["message"])
        return
    if code != 0:
        stage = failed_stage(folder)
        where = f" at the stage “{STAGE_WORDS.get(stage, stage)}” ({stage})" if stage else ""
        write_state(folder, state="failed", ended=time.time(), failed_stage=stage,
                    message=f"The run failed{where}." + ("" if MODE.name == "hosted" else
                                                          f" The end of {folder / 'run.log'} says why."))
        return
    clips = json.loads((folder / "demo" / "data" / "clips.json").read_text())["clips"]
    if not clips:
        write_state(folder, state="no_clip", ended=time.time(), message=(
            "No shot had a rally log for the page: live play from the broadcast camera, its court found."))
        return
    write_state(folder, state="done", ended=time.time(), clips=len(clips), fit="running")
    start_fit(folder)


def failed_stage(folder: Path) -> str | None:
    """The first stage run_clip.py did not finish, from its stage log."""
    log_path = folder / "run_video.json"
    done = json.loads(log_path.read_text())["stages"] if log_path.exists() else {}
    return next((name for name in stage_names() if name not in done), None)


def run_job(job_id: str) -> None:
    """One job, start to end; each step is written to state.json. A cancelled job stops after the step it is on
    (cancel_job stops that step's processes) and keeps its "cancelled" state. The lossless rewrite is deleted
    when the job ends, whatever its end: nothing after the pipeline reads it."""
    folder = UPLOADS / job_id
    state = read_state(folder)
    if state.get("state") != "queued":                 # cancelled while it waited
        return
    try:
        run_steps(folder, state)
    finally:
        (folder / "video.mp4").unlink(missing_ok=True)


def run_steps(folder: Path, state: dict) -> None:
    """The job's steps: fetch or check, rewrite, the pipeline, its outcome."""
    write_state(folder, state="running", started=time.time())
    problem = prepare(folder, state)
    if cancelled(folder):
        return
    if problem:
        write_state(folder, state="refused", ended=time.time(), message=problem)
        return
    write_state(folder, stage="pipeline", pipeline_started=time.time())
    code = run_pipeline(folder)
    if not cancelled(folder):
        finish(folder, code)


def next_job() -> str | None:
    """The job that has waited longest, or None."""
    ids = rules.waiting(all_states())
    return ids[0] if ids else None


def worker() -> None:
    """Run the queued jobs one at a time, oldest first, for as long as the app runs."""
    while True:
        job_id = next_job()
        if job_id is None:
            WAKE.wait(WORKER_IDLE_S)
            WAKE.clear()
            continue
        try:
            run_job(job_id)
        # One job's unexpected error must not stop the queue for everyone else: the job says it failed.
        except Exception as error:  # noqa: BLE001
            if not cancelled(UPLOADS / job_id):
                write_state(UPLOADS / job_id, state="failed", ended=time.time(),
                            message=f"The run failed: {type(error).__name__}.")


# ------------------------------------------------------------------ status

def seconds_left(minutes: float, done: dict[str, float], since_last: float) -> float | None:
    """Estimated seconds left in the pipeline: the Kuwait run's per-minute stage times for the stages not done,
    scaled by how this run's finished stages compared with theirs, less the time already in the current stage.
    None when that is under MIN_LEFT_S: a stage is still running past its estimate, so no honest number exists
    (the page says "finishing this stage")."""
    expected = {name: KUWAIT_STAGE_SECONDS[name] / KUWAIT_MINUTES * minutes for name in stage_names()}
    done_expected = sum(expected[name] for name in done)
    pace = sum(done.values()) / done_expected if done_expected > 10 else 1.0
    left = pace * sum(seconds for name, seconds in expected.items() if name not in done) - since_last
    return left if left >= MIN_LEFT_S else None


def fit_status(folder: Path) -> dict | None:
    """The whole-rally fit's progress (src/scripts/run_fit.py's fit_state.json), or None before it starts."""
    path = folder / "fit_state.json"
    return json.loads(path.read_text()) if path.exists() else None


def status(folder: Path) -> dict:
    """A run's state for the page: state.json, its stages, the place in the queue, the time so far and left."""
    state = read_state(folder)
    if state.get("state") in WAITING_STATES:
        check_job(folder, state)
        state = read_state(folder)
    log_path = folder / "run_video.json"
    done = json.loads(log_path.read_text())["stages"] if log_path.exists() else {}
    state.update(id=folder.name, stages=[[name, STAGE_WORDS[name]] for name in stage_names()], done=list(done),
                 stage_seconds=done, queue_position=rules.queue_position(all_states(), folder.name),
                 fit=fit_status(folder), mode=MODE.name)
    state.pop("address", None)             # the rate limit's key stays on the server
    if state.get("state") == "running" and state.get("stage") == "pipeline":
        now = time.time()
        since_last = now - state["pipeline_started"] - sum(done.values())
        left = seconds_left(state["minutes"], done, since_last)
        state.update(elapsed_s=round(now - state["started"]), left_s=None if left is None else round(left))
    return state


def all_runs() -> list[dict]:
    """Every run folder's status, newest first (local mode's list of earlier runs)."""
    return [status(f) for f in sorted(run_folders(), key=lambda f: f.stat().st_mtime, reverse=True)]


def mark_interrupted() -> None:
    """At start-up, when this process runs the jobs: a job still marked running or queued was cut off when the app
    last stopped, so say so. (On Modal the jobs run on their own containers and this is not called.)"""
    for folder in run_folders():
        state = read_state(folder)
        if state.get("state") in ("new", *WAITING_STATES):
            write_state(folder, state="interrupted", ended=time.time(),
                        message="The app stopped during this run; please send the clip again.")


def clean_up(now: float) -> list[str]:
    """Delete every run folder whose job ended more than the mode's keep_hours ago; returns their ids."""
    gone = []
    for folder in run_folders():
        if rules.expired(read_state(folder), now, MODE.keep_hours):
            shutil.rmtree(folder)
            gone.append(folder.name)
    return gone


def cleaner() -> None:
    """Hosted mode: clean up every CLEAN_EVERY_S seconds, for as long as the app runs."""
    while True:
        clean_up(time.time())
        time.sleep(CLEAN_EVERY_S)


# ------------------------------------------------------------------ pages

# Session P: the video with the overlay drawn in (run_clip.overlay_videos, the demo renderer's drawing) keeps the
# pipeline's own words, unlike the viewer's plain words on the video, so its download sits in the viewer's Advanced
# section, with a note, just before the full event log (index.html's heading, once).
FULL_LOG_HEADING = "<h3>Full event log</h3>"
OVERLAY_DOWNLOADS = ('<h3>The video with the overlay drawn in</h3>\n      <p class="fine" id="overlay-downloads">'
                     "Download: {videos}. It is drawn with the pipeline's own words, as in the full event log below "
                     '("Hit · team_A_left", "abstained 0.57, leans IN"), not the plain words of the video above.</p>\n'
                     "      ")


# Session Q: the run's banner sits at the top of the viewer, above the run's match (the scoreboard and its rallies).
MATCH_VIEW = '<section id="match-view"'


def run_view_page(folder: Path) -> bytes:
    """The demo's viewer (src/demo/index.html) for a finished run, with a banner: whose clip, the downloads, the fit."""
    state = read_state(folder)
    privacy = (f" This clip and its results are deleted {MODE.keep_hours:.0f} hours after the run."
               if MODE.keep_hours else "")
    clips = json.loads((folder / "demo" / "data" / "clips.json").read_text())["clips"]
    videos = " ".join(f'<a href="media/{html.escape(c["id"])}_overlay.mp4" download>rally {k}</a>'
                      for k, c in enumerate(clips, start=1)
                      if (folder / "demo" / "media" / f"{c['id']}_overlay.mp4").exists())
    # Session Q: shorter, and without the line about the results panel, which left the page.
    banner = (f'<div class="banner app-run"><p>Your clip (<code>{html.escape(state.get("source") or "")}</code>): '
              f"nobody labelled it, so nothing here is scored.{privacy} "
              '<a href="event_log.json" download>Download the JSON event log</a> · <a href="/">Home</a></p>\n'
              f'<p id="fit-status" data-id="{folder.name}"></p></div>\n'
              '<script src="/upload/run_view.js"></script>\n    ')
    page = (paths.DEMO / "index.html").read_text().replace(MATCH_VIEW, banner + MATCH_VIEW, 1)
    if videos:
        page = page.replace(FULL_LOG_HEADING, OVERLAY_DOWNLOADS.format(videos=videos) + FULL_LOG_HEADING, 1)
    return page.encode()


def sample_ids() -> list[str]:
    """The demo clips the exported site has."""
    path = SAMPLES / "data" / "clips.json"
    return [clip["id"] for clip in json.loads(path.read_text())["clips"]] if path.exists() else []


def sample_clips_first(clip_id: str) -> bytes:
    """The site's clips.json with one clip moved to the front, so the viewer opens on it."""
    doc = json.loads((SAMPLES / "data" / "clips.json").read_text())
    doc["clips"].sort(key=lambda clip: clip["id"] != clip_id)
    return json.dumps(doc).encode()


def config() -> dict:
    """What the home page needs to know about the mode, and whether today's processing cap is reached."""
    return {"mode": MODE.name, "max_seconds": MODE.max_seconds,
            "max_mb": None if MODE.max_bytes is None else MODE.max_bytes / 1e6, "youtube": MODE.youtube,
            "keep_hours": MODE.keep_hours, "list_runs": MODE.list_runs, "max_waiting": MODE.max_waiting,
            "jobs_per_hour": MODE.jobs_per_hour, "samples": sample_ids(), "youtube_only": MODE.youtube_only,
            "limit_text": rules.limit_text(MODE),
            "closed_for_today": rules.over_daily_cap(all_states(), time.time(), MODE),
            "closed_message": rules.DAILY_CAP_MESSAGE}


# ------------------------------------------------------------------ requests

def accept_upload(handler, address: str) -> tuple[dict, HTTPStatus]:
    """The upload route: refuse what the mode does not allow before reading the body, save the bytes in a
    temporary folder, check them with ffprobe, then queue the job. A refused upload leaves nothing behind.
    Returns the answer and its HTTP status."""
    length = int(handler.headers.get("Content-Length") or -1)
    name = handler.headers.get("X-Filename", "")
    suffix = rules.upload_suffix(name)
    early = upload_refusal(length, suffix) or busy(address)
    if early:
        return {"error": early[0]}, early[1]
    with tempfile.TemporaryDirectory(prefix="padel_upload_") as incoming:
        saved = Path(incoming) / ("source" + suffix)
        if save_body(handler, saved, length) < length:
            return {"error": "The upload was cut off before the end; please try again."}, HTTPStatus.BAD_REQUEST
        facts = rules.probe(saved)
        reason = rules.refusal(facts, MODE)
        if reason:
            return {"error": reason}, HTTPStatus.UNPROCESSABLE_ENTITY
        return queue_job(Path(name).name[:200], address, saved, file=saved.name, facts=facts,
                         minutes=facts["duration_s"] / 60)


def upload_refusal(length: int, suffix: str | None) -> tuple[str, HTTPStatus] | None:
    """Why an upload is refused from its headers alone (no length, not mp4/mov/mkv, too big), or None."""
    if length < 0:
        return "Please send the file with its length (Content-Length).", HTTPStatus.LENGTH_REQUIRED
    if suffix is None:
        return "Please upload an mp4, mov or mkv video.", HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    if rules.too_big(length, MODE):
        return rules.too_big(length, MODE), HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    return None


def busy(address: str) -> tuple[str, HTTPStatus] | None:
    """Why the app cannot take a job from this address now (today's cap reached, queue full, too many jobs this
    hour), or None. Jobs that have not ended are checked first (on Modal: a GPU call that died without a word)."""
    for state in all_states():
        if state.get("state") in WAITING_STATES:
            check_job(UPLOADS / state["id"], state)
    states, now = all_states(), time.time()
    if rules.over_daily_cap(states, now, MODE):
        return rules.DAILY_CAP_MESSAGE, HTTPStatus.SERVICE_UNAVAILABLE
    if rules.queue_full(states, MODE):
        return (f"{MODE.max_waiting} clips are already waiting; please try again in a few minutes.",
                HTTPStatus.SERVICE_UNAVAILABLE)
    if rules.rate_limited(states, rules.address_key(address, address_salt()), now, MODE):
        return (f"You have started {MODE.jobs_per_hour} runs in the last hour, the limit here; please try again "
                "later.", HTTPStatus.TOO_MANY_REQUESTS)
    return None


def save_body(handler, path: Path, length: int) -> int:
    """Copy the request's body (length bytes) to a file, a chunk at a time; returns the bytes received."""
    received = 0
    with path.open("wb") as f:
        while received < length:
            chunk = handler.rfile.read(min(CHUNK_BYTES, length - received))
            if not chunk:                            # the browser stopped sending
                break
            f.write(chunk)
            received += len(chunk)
    return received


def queue_job(source: str, address: str, video: Path | None, **fields) -> tuple[dict, HTTPStatus]:
    """Check the limits again (other uploads may have come in meanwhile), then make the run's folder, move the
    checked video into it, mark it queued with the address's key and hand it to submit_job."""
    with ADMIT_LOCK:
        refused = busy(address)
        if refused:
            return {"error": refused[0]}, refused[1]
        folder = new_job(source, **fields)
        if video is not None:
            shutil.move(str(video), str(folder / video.name))
        write_state(folder, state="queued", queued_at=time.time(),
                    address=rules.address_key(address, address_salt()))
    submit_job(folder)
    return {"id": folder.name}, HTTPStatus.OK


def may_look_up(address: str) -> bool:
    """Count one detail look-up for this address; False (and not counted) when it has made the mode's
    details_per_hour in the last hour."""
    if MODE.details_per_hour is None:
        return True
    key, now = rules.address_key(address, address_salt()), time.time()
    with LOOKUPS_LOCK:
        recent = [t for t in LOOKUPS.get(key, []) if now - t < rules.RATE_WINDOW_S]
        allowed = len(recent) < MODE.details_per_hour
        LOOKUPS[key] = recent + ([now] if allowed else [])
    return allowed


def checked_details(url: str, address: str) -> tuple[str, dict] | tuple[dict, HTTPStatus]:
    """The link rebuilt and its video's details, both checked: (link, details), or (refusal answer, HTTP status)."""
    link, reason = rules.link_to_fetch(url, MODE)
    if reason:
        return {"error": reason}, HTTPStatus.BAD_REQUEST
    if not may_look_up(address):
        return ({"error": f"This address has looked up {MODE.details_per_hour} links in the last hour, the limit "
                          "here; please try again later."}, HTTPStatus.TOO_MANY_REQUESTS)
    details = fetch_details(link)
    if isinstance(details, str):
        return {"error": details}, HTTPStatus.BAD_GATEWAY
    refused = rules.details_refusal(details, MODE)
    if refused:
        return {"error": refused, **details_answer(details)}, HTTPStatus.UNPROCESSABLE_ENTITY
    return link, details


def details_answer(details: dict) -> dict:
    """What the page shows about a link's video: its title (escaped by the page), length, and the mode's limit."""
    duration = details["duration_s"]
    return {"title": details["title"], "duration_s": duration, "fps": details["fps"],
            "length_text": None if duration is None else rules.length_text(duration),
            "limit_s": MODE.max_seconds, "limit_text": rules.limit_text(MODE),
            "within_limit": duration is not None and duration <= MODE.max_seconds}


def link_details(url: str, address: str) -> tuple[dict, HTTPStatus]:
    """The details route (session O): the link's video, checked, without downloading anything."""
    checked = checked_details(url, address)
    if isinstance(checked[0], dict):
        return checked
    return details_answer(checked[1]), HTTPStatus.OK


def accept_link(body: dict, address: str) -> tuple[dict, HTTPStatus]:
    """The link route: check everything again, whatever the page sent (the link, the video's details, the part with
    its length from the details), then queue the job; the download runs in the job. Empty times: the video's start
    and end (session O)."""
    early = busy(address)                  # a full queue or a used-up hour needs no call to YouTube
    if early:
        return {"error": early[0]}, early[1]
    checked = checked_details(str(body.get("url", "")).strip(), address)
    if isinstance(checked[0], dict):
        return checked
    link, details = checked
    section = rules.youtube_section(str(body.get("start", "")), str(body.get("end", "")), MODE, details["duration_s"])
    if isinstance(section, str):
        return {"error": section}, HTTPStatus.BAD_REQUEST
    start, end = section
    return queue_job(details["title"][:200] or link, address, None, link=link, start_s=start, end_s=end,
                     minutes=(end - start) / 60)


def make_handler():
    """The request handler class (routes in the module docstring)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:       # keep the terminal quiet; errors still surface
            pass

        def address(self) -> str:
            return rules.client_address(self.client_address[0], self.headers.get("X-Forwarded-For"))

        def send_bytes(self, body: bytes, content_type: str, status_code: HTTPStatus = HTTPStatus.OK,
                       extra: dict | None = None) -> None:
            self.send_response(status_code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, data, status_code: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_bytes(json.dumps(data).encode(), "application/json", status_code)

        def not_found(self) -> None:
            self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)

        def redirect(self, location: str) -> None:
            self.send_bytes(b"", "text/plain", HTTPStatus.MOVED_PERMANENTLY, {"Location": location})

        def send_file(self, path: Path, extra: dict | None = None) -> None:
            """A file, honouring a Range header (the browser seeks in video by asking for byte ranges)."""
            size = path.stat().st_size
            span = byte_range(self.headers.get("Range"), size)
            first, last = span if span else (0, size - 1)
            self.send_response(HTTPStatus.PARTIAL_CONTENT if span else HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            if span:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.end_headers()
            with path.open("rb") as f:
                f.seek(first)
                remaining = last - first + 1
                while remaining > 0:
                    chunk = f.read(min(CHUNK_BYTES, remaining))
                    try:
                        self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):   # the browser stopped reading: it seeks or left
                        return
                    remaining -= len(chunk)

        def do_GET(self) -> None:
            route = self.path.split("?")[0]
            # A run's state, page and data may have changed on another container; its videos never change, and a
            # browser asks for a video in many small ranges, so those requests skip the reload.
            if route.startswith(("/api/", "/run/", "/runs/")) and "/media/" not in route:
                before_read()
            if route in ("/", "/index.html"):
                return self.send_file(paths.UPLOAD / "index.html")
            if route.startswith("/upload/"):
                found = inside(paths.UPLOAD, route[len("/upload/"):])
                return self.send_file(found) if found else self.not_found()
            if route == "/api/config":
                return self.send_json(config())
            if route == "/api/address":
                forwarded = bool((self.headers.get("X-Forwarded-For") or "").strip())
                return self.send_json({"from": "X-Forwarded-For" if forwarded else "socket",
                                       "key": rules.address_key(self.address(), address_salt())})
            if route == "/api/runs":
                return self.send_json(all_runs() if MODE.list_runs else [])
            if route == "/api/link-details" and MODE.youtube:
                url = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("url", [""])[0]
                return self.send_json(*link_details(url, self.address()))
            if route.startswith("/api/status/"):
                folder = run_folder(route[len("/api/status/"):])
                return self.send_json(status(folder)) if folder else self.not_found()
            if route.startswith(("/run/", "/runs/")):
                return self.send_run_file(route.split("/", 2)[2])
            if route.startswith("/samples/"):
                return self.send_sample_file(route[len("/samples/"):])
            self.not_found()

        def send_run_file(self, rest: str) -> None:
            """/run/<id>/...: the progress page or the viewer, its script and style from src/demo/, the run's data."""
            job_id, slash, path = rest.partition("/")
            folder = run_folder(job_id)
            if folder is None:
                return self.not_found()
            if not slash:                            # /run/<id>: the page's relative links need the slash
                return self.redirect(f"/run/{job_id}/")
            if path in ("", "index.html"):
                if read_state(folder).get("state") == "done":
                    return self.send_bytes(run_view_page(folder), "text/html; charset=utf-8")
                return self.send_file(paths.UPLOAD / "run.html")
            if path == "event_log.json" and (folder / "event_log.json").exists():
                return self.send_file(folder / "event_log.json", {
                    "Content-Disposition": f'attachment; filename="padel_event_log_{job_id}.json"'})
            if path.startswith(("data/", "media/")):
                found = inside(folder / "demo", path)
                return self.send_file(local_copy(found) if path.startswith("media/") else found) if found \
                    else self.not_found()
            found = inside(paths.DEMO, path)
            return self.send_file(found) if found else self.not_found()

        def send_sample_file(self, rest: str) -> None:
            """/samples/clips.json, and /samples/<clip>/...: the exported site, opening on that clip."""
            if rest == "clips.json":                 # a copy without the exported site has no samples
                found = SAMPLES / "data" / "clips.json"
                return self.send_file(found) if found.exists() else self.not_found()
            clip_id, slash, path = rest.partition("/")
            if clip_id not in sample_ids():
                return self.not_found()
            if not slash:
                return self.redirect(f"/samples/{clip_id}/")
            if path == "data/clips.json":
                return self.send_bytes(sample_clips_first(clip_id), "application/json")
            found = inside(SAMPLES, path or "index.html")
            return self.send_file(found) if found else self.not_found()

        def do_POST(self) -> None:
            route = self.path.split("?")[0]
            before_read()
            if route.startswith("/api/cancel/"):
                folder = run_folder(route[len("/api/cancel/"):])
                if folder is None:
                    return self.not_found()
                if read_state(folder).get("state") not in WAITING_STATES:
                    return self.send_json({"error": "This run is not running."}, HTTPStatus.CONFLICT)
                cancel_job(folder)
                return self.send_json(status(folder))
            if route == "/api/upload":
                return self.send_json(*accept_upload(self, self.address()))
            if route == "/api/link" and MODE.youtube:
                length = int(self.headers.get("Content-Length") or 0)
                return self.send_json(*accept_link(json.loads(self.rfile.read(length) or b"{}"), self.address()))
            self.not_found()

    return Handler


def set_runs_folder(folder: Path) -> None:
    """Put run folders somewhere else: the tests' data/app_test/, or a Modal Volume (src/deploy/modal_app.py)."""
    global UPLOADS
    UPLOADS = folder


def set_mode(mode: rules.Mode) -> None:
    """Use a mode's limits."""
    global MODE
    MODE = mode


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mode", choices=sorted(rules.MODES), default="local")
    parser.add_argument("--port", type=int, help="default: 8003 in local mode, $PORT or 7860 in hosted mode")
    parser.add_argument("--runs", type=Path, default=UPLOADS, help="where run folders go (default data/uploads/)")
    parser.add_argument("--daily-cap-minutes", type=float,
                        help="hosted mode: the day's processing limit (default 120); set it low only to test the "
                             "refusal")
    args = parser.parse_args()
    set_runs_folder(args.runs.resolve())
    mode = rules.MODES[args.mode]
    if args.daily_cap_minutes is not None and mode.daily_cap_s is not None:
        mode = dataclasses.replace(mode, daily_cap_s=args.daily_cap_minutes * 60)
    set_mode(mode)
    serve(args.port or (int(os.environ.get("PORT", MODE.port)) if MODE.name == "hosted" else MODE.port))


def serve(port: int, run_jobs_here: bool = True) -> None:
    """Serve until stopped, with the worker thread and (if the mode deletes runs) the cleaner thread when
    run_jobs_here. src/deploy/modal_app.py passes False: there the jobs run on GPU containers and a scheduled
    function cleans the Volume."""
    UPLOADS.mkdir(parents=True, exist_ok=True)
    if run_jobs_here:
        mark_interrupted()
        threading.Thread(target=worker, daemon=True).start()
        if MODE.keep_hours is not None:
            threading.Thread(target=cleaner, daemon=True).start()
    server = ThreadingHTTPServer((MODE.host, port), make_handler())
    server.daemon_threads = True
    print(f"padel referee app ({MODE.name} mode): http://localhost:{port}  (Ctrl+C to stop; runs go to {UPLOADS})",
          flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
