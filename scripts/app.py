"""A local app: drop in a video (or give a link), run the frozen pipeline on it, and open its referee page.

Python standard library plus what the venv already has (like scripts/review_server.py). Serves
http://localhost:8003:
- GET  /                   the drop page (upload/index.html, upload/upload.js)
- POST /api/upload         a video's bytes (header X-Filename): saved, checked with ffprobe, then run
- POST /api/link           {"url": ...}: fetched with the venv's yt-dlp, checked, then run
- GET  /api/runs           every run so far, newest first, with its state
- GET  /api/status/<name>  one run: state, the stage it is on, stages done, seconds so far and left
- POST /api/cancel/<name>  stop a queued or running run and everything it started; its folder stays
- GET  /runs/<name>/...    the demo page (demo/index.html, app.js, style.css) on that run's clips
                           (data/uploads/<name>/demo/data/ and media/)

Each run gets its own folder, data/uploads/<name>/ (data/ is gitignored), and
goes through scripts/run_video.py unchanged: the frozen pipeline, with the
rules for a video nobody labelled (its docstring says which). One run at a
time. A link is only for videos you have the right to use.

Usage:
    ~/.venvs/padel-cv/bin/python scripts/app.py      # then open http://localhost:8003
"""

from __future__ import annotations

import csv
import json
import mimetypes
import os
import re
import signal
import subprocess
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from padel.viz.clips import MIN_SELF_CHECK_OK_SHARE

sys.path.insert(0, str(Path(__file__).resolve().parent))   # scripts/ is not a package; reuse two of its scripts
from review_server import byte_range, inside  # noqa: E402  (the review server's file helpers)
from run_video import stages  # noqa: E402  (the pipeline's stages, in order)

REPO = Path(__file__).resolve().parents[1]
UPLOADS = REPO / "data" / "uploads"
PORT = 8003                        # 8001 is the review page; 8002 is kept free (session G's brief)
CHUNK_BYTES = 1 << 20
MAX_SECONDS = 10 * 60              # the brief: at most 10 minutes of video per run
# The pipeline counts its limits in frames at 29.97 fps (gaps, windows, the ball's speed per frame), so a run
# takes 29.97 or 30 fps as is, and 59.94 or 60 fps at every other frame; other rates are refused.
FRAME_RATES = {30000 / 1001: 1, 30.0: 1, 60000 / 1001: 2, 60.0: 2}
RATE_TOLERANCE = 0.05
TARGET_FPS = "30000/1001"
TARGET_SIZE = (1920, 1080)         # pixel thresholds were set on 1080p broadcast footage (CLAUDE.md)
NORMALISE_CRF = 14                 # near lossless: the run reads these pixels, not the original's
# A camera view counts as calibrated when the court fit passes its own check on at least half the live shots.
MIN_CALIBRATED_SHARE = 0.5
# Seconds each stage took per minute of video on this Mac (the Kuwait window, scripts/run_video.py: 1,513 s
# for 3.0 minutes), for the estimate of the time left; scaled by how fast this run's finished stages went.
KUWAIT_STAGE_SECONDS = {"detect_shots": 108.5, "shot_features": 52.5, "prelabel_shots": 5.0, "fit_court": 83.2,
                        "check_court_jumps": 17.4, "players_detect": 463.9, "ball_wasb": 150.2,
                        "players_assign": 496.5, "ball_tracks": 0.6, "cameras": 4.1, "flights": 81.8,
                        "contacts": 1.3, "rallies": 1.1, "identities": 15.1, "scouting": 0.6, "demo": 31.5}
KUWAIT_MINUTES = 5395 / (30000 / 1001) / 60
# Under a second left while a stage still runs means the stage has run past its estimate: the page says
# "finishing this stage" rather than "0 s" (session H).
MIN_LEFT_S = 1.0
CANCEL_GRACE_S = 5.0               # a cancelled run's processes get this long after SIGTERM, then SIGKILL
RUN_LOCK = threading.Lock()
# The process each run is waiting on, by run name. Each is the leader of its own process group, so cancelling
# a run stops it and everything it started (run_video.py's stages, ffmpeg, yt-dlp).
CHILDREN: dict[str, subprocess.Popen] = {}
CHILDREN_LOCK = threading.Lock()


def stage_names() -> list[str]:
    """run_video.py's stages, in order."""
    return [name for name, _ in stages(Path("v"), Path("d"), "p", 1)]


def safe_name(filename: str) -> str:
    """A run folder name from a file name or link: letters, digits and _ only, plus the time it started."""
    stem = re.sub(r"[^A-Za-z0-9]+", "_", Path(filename).stem).strip("_")[:40] or "video"
    return f"{stem}_{time.strftime('%Y%m%d-%H%M%S')}"


def probe(path: Path) -> dict:
    """ffprobe's facts about a video's first video stream: duration (s), frame rate (fps), width, height."""
    out = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:"
         "format=duration", "-of", "json", str(path)], capture_output=True, text=True).stdout or "{}")
    if not out.get("streams"):
        return {}
    stream = out["streams"][0]
    num, den = (int(v) for v in stream["r_frame_rate"].split("/"))
    return {"duration_s": float(out["format"]["duration"]), "fps": num / den if den else 0.0,
            "width": int(stream["width"]), "height": int(stream["height"])}


def refusal(facts: dict) -> str | None:
    """Why a video cannot run (no video, too long, an unsupported frame rate or shape), or None."""
    if not facts:
        return "ffprobe found no video stream in this file."
    if too_long(facts["duration_s"]):
        return too_long(facts["duration_s"])
    if frame_step(facts["fps"]) is None:
        return (f"The video runs at {facts['fps']:.2f} fps; the pipeline counts its limits in frames at 29.97 fps, "
                "so only 29.97, 30, 59.94 or 60 fps footage is accepted.")
    if abs(facts["width"] / facts["height"] - 16 / 9) > 0.02:
        return f"The video is {facts['width']}x{facts['height']}; a 16:9 broadcast picture is needed."
    return None


def too_long(duration_s: float) -> str | None:
    """The refusal for a video over MAX_SECONDS, or None."""
    if duration_s <= MAX_SECONDS:
        return None
    return f"The video is {duration_s / 60:.1f} minutes long; the limit is {MAX_SECONDS // 60}."


def frame_step(fps: float) -> int | None:
    """1 to keep every frame, 2 to keep every other one, None if the rate is not one the pipeline takes."""
    return next((step for rate, step in FRAME_RATES.items() if abs(fps - rate) < RATE_TOLERANCE), None)


def run_child(folder: Path, args: list[str], **popen) -> int:
    """Run one command for a run as the leader of a new process group (so cancel_run can stop it and all it
    starts), wait for it, and return its exit code."""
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
    # while the stopped processes are not yet reaped (seen on this Mac, session H). The group is ours, so no
    # other cause of PermissionError applies.
    except (ProcessLookupError, PermissionError):
        pass


def cancelled(folder: Path) -> bool:
    """Has the run been cancelled from the page?"""
    return read_state(folder).get("state") == "cancelled"


def cancel_run(folder: Path) -> None:
    """Cancel a queued or running run: mark it cancelled (its folder and whatever it wrote stay), then stop the
    process it is waiting on, with its whole process group."""
    write_state(folder, state="cancelled", ended=time.time(),
                message=f"Cancelled. Its folder stays in data/uploads/{folder.name}/.")
    with CHILDREN_LOCK:
        process = CHILDREN.get(folder.name)
    if process is not None:
        stop_group(process)


def normalise(folder: Path, source: Path, out: Path) -> None:
    """Rewrite a video as constant 29.97 fps 1080p H.264 with no audio, so its container's frame count is the
    number of frames it decodes (run_video.py needs that); 59.94 or 60 fps footage keeps every other frame."""
    code = run_child(folder, ["ffmpeg", "-y", "-v", "error", "-i", str(source), "-an", "-vf",
                              f"fps={TARGET_FPS},scale={TARGET_SIZE[0]}:{TARGET_SIZE[1]}", "-c:v", "libx264", "-crf",
                              str(NORMALISE_CRF), "-preset", "veryfast", "-pix_fmt", "yuv420p", str(out)])
    if code != 0 and not cancelled(folder):
        raise subprocess.CalledProcessError(code, "ffmpeg")


def link_duration(url: str) -> float | None:
    """A link's video length (s) from yt-dlp's metadata, without downloading it; None if yt-dlp gives none."""
    out = subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download", "--print", "duration",
                          "--js-runtimes", "node", "--no-playlist", url], check=True, capture_output=True, text=True)
    lines = out.stdout.strip().splitlines()
    return float(lines[-1]) if lines and lines[-1].replace(".", "", 1).isdigit() else None


def fetch_link(url: str, folder: Path) -> Path:
    """Download a link's video (1080p at most, H.264 preferred) with the venv's yt-dlp; returns the file."""
    target = folder / "source_link.mp4"
    with (folder / "fetch.log").open("w") as log:
        code = run_child(folder, [sys.executable, "-m", "yt_dlp", "-f", "bv*[height<=1080]", "-S", "fps,res,vcodec:h264",
                                  "--js-runtimes", "node", "--no-playlist", "--merge-output-format", "mp4", "-o",
                                  str(target), url], stdout=log, stderr=subprocess.STDOUT)
    if code != 0 and not cancelled(folder):
        raise subprocess.CalledProcessError(code, "yt-dlp", stderr=(folder / "fetch.log").read_text())
    return target


def read_state(folder: Path) -> dict:
    """A run's state.json, or {} before it exists."""
    path = folder / "state.json"
    return json.loads(path.read_text()) if path.exists() else {}


def write_state(folder: Path, **state) -> None:
    """Merge fields into a run's state.json."""
    (folder / "state.json").write_text(json.dumps({**read_state(folder), **state}, indent=1) + "\n")


def calibrated_share(summary_csv: Path) -> tuple[int, int]:
    """(live shots whose court fit passes its own check, live shots fitted), from the run's court summary."""
    if not summary_csv.exists():
        return 0, 0
    with summary_csv.open() as f:
        rows = list(csv.DictReader(f))
    return sum(float(r["ok_share"]) >= MIN_SELF_CHECK_OK_SHARE for r in rows), len(rows)


def verdict(folder: Path) -> dict:
    """What a finished run can show: its demo clips, and whether the court fit could calibrate this camera view."""
    clips_path = folder / "demo" / "data" / "clips.json"
    clips = json.loads(clips_path.read_text())["clips"] if clips_path.exists() else []
    good, fitted = calibrated_share(folder / "derived" / "court" / "summary.csv")
    if fitted == 0:
        message = "No live play was found, so nothing could be calibrated or called."
    elif good < MIN_CALIBRATED_SHARE * fitted:
        message = (f"This camera view cannot be calibrated: the court fit passed its own check on only {good} of "
                   f"{fitted} live shots. The pipeline needs an elevated broadcast view from behind a baseline.")
    elif not clips:
        message = "No shot met the page's rule (live play, a court fit that passes its check, at least 6 s)."
    else:
        message = f"{len(clips)} clips ready."
    return {"clips": len(clips), "calibrated": f"{good} of {fitted} live shots", "message": message,
            "page": bool(clips) and good >= MIN_CALIBRATED_SHARE * fitted}


def run_pipeline(folder: Path, video: Path) -> bool:
    """scripts/run_video.py on one video into the run's folder, its output to run.log; True if it finished."""
    with (folder / "run.log").open("w") as log:
        return run_child(folder, [sys.executable, str(REPO / "scripts" / "run_video.py"), "--video", str(video),
                                  "--data", str(folder), "--prefix", "upload_"], stdout=log, stderr=subprocess.STDOUT,
                         cwd=REPO) == 0


def run_job(folder: Path, source: Path | None, url: str | None) -> None:
    """Fetch a link (if given), check the video, rewrite it, run the pipeline; each step is written to state.json.
    Runs wait for each other (one pipeline at a time on this Mac). A cancelled run stops after the step it is on
    (cancel_run stops that step's processes) and keeps its "cancelled" state."""
    with RUN_LOCK:
        if cancelled(folder):                                    # cancelled while it was queued
            return
        write_state(folder, state="running", stage="fetching the link" if url else "checking", started=time.time())
        try:
            duration = link_duration(url) if url else None
            if duration is not None and too_long(duration):          # say so before downloading anything
                write_state(folder, state="refused", message=too_long(duration))
                return
            source = fetch_link(url, folder) if url else source
        except subprocess.CalledProcessError as error:     # yt-dlp refused the link: say so on the page
            write_state(folder, state="refused", message=f"yt-dlp could not fetch the link: {error.stderr[-300:]!r}")
            return
        if cancelled(folder):
            return
        facts = probe(source)
        reason = refusal(facts)
        if reason:
            write_state(folder, state="refused", message=reason, facts=facts)
            return
        write_state(folder, stage="rewriting at 29.97 fps, 1080p", facts=facts)
        normalise(folder, source, folder / "video.mp4")
        if cancelled(folder):
            return
        write_state(folder, stage="pipeline", pipeline_started=time.time(), minutes=facts["duration_s"] / 60)
        finished = run_pipeline(folder, folder / "video.mp4")
        if cancelled(folder):
            return
        outcome = verdict(folder) if finished else {"message": "The pipeline stopped; the end of run.log says why."}
        write_state(folder, state="done" if finished else "failed", ended=time.time(), **outcome)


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


def run_page(name: str) -> bytes:
    """The demo page for one run: demo/index.html with a banner saying whose video this is and what it is not."""
    banner = (f'<p class="banner">Your video (<code>{name}</code>), run on this Mac through the frozen pipeline. '
              "Nobody labelled it, so nothing here is scored; the Results panel further down is Rotterdam's eval, "
              "not this video's.</p>\n  ")
    html = (REPO / "demo" / "index.html").read_text()
    return html.replace('<p id="clip-label"', banner + '<p id="clip-label"', 1).encode()


def run_folder(name: str) -> Path | None:
    """data/uploads/<name>/ if the name is a run folder that exists (no path tricks), else None."""
    folder = UPLOADS / name
    return folder if re.fullmatch(r"[A-Za-z0-9_-]+", name) and folder.is_dir() else None


def new_run(source_name: str, url: str | None = None) -> Path:
    """Make a run's folder (data/uploads/<name>/) with its first state; returns the folder."""
    folder = UPLOADS / safe_name(source_name)
    folder.mkdir(parents=True)
    write_state(folder, state="queued", source=source_name, link=url)
    return folder


def start_job(folder: Path, source: Path | None, url: str | None) -> None:
    """Run run_job in the background (it waits for any run already going)."""
    threading.Thread(target=run_job, args=(folder, source, url), daemon=True).start()


def status(folder: Path) -> dict:
    """A run's state for the page: its state.json plus, while the pipeline runs, its stages and time left."""
    state = read_state(folder)
    log_path = folder / "run_video.json"
    done = json.loads(log_path.read_text())["stages"] if log_path.exists() else {}
    state.update(name=folder.name, stages=stage_names(), done=list(done))
    if state.get("state") == "running" and state.get("stage") == "pipeline":
        now = time.time()
        since_last = now - state["pipeline_started"] - sum(done.values())
        left = seconds_left(state["minutes"], done, since_last)
        state.update(elapsed_s=round(now - state["started"]), left_s=None if left is None else round(left))
    return state


def all_runs() -> list[dict]:
    """Every run folder's status, newest first."""
    folders = [f for f in UPLOADS.iterdir() if f.is_dir()] if UPLOADS.exists() else []
    return [status(f) for f in sorted(folders, key=lambda f: f.stat().st_mtime, reverse=True)]


def mark_interrupted() -> None:
    """At start-up, a run still marked running or queued was cut off when the app last stopped: say so."""
    for run in all_runs():
        if run.get("state") in ("running", "queued"):
            write_state(UPLOADS / run["name"], state="interrupted",
                        message="The app stopped during this run; start it again to retry.")


def make_handler():
    """The request handler class (routes in the module docstring)."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:       # keep the terminal quiet; errors still surface
            pass

        def send_bytes(self, body: bytes, content_type: str, status_code: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status_code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, data, status_code: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_bytes(json.dumps(data).encode(), "application/json", status_code)

        def send_file(self, path: Path) -> None:
            """A file, honouring a Range header (the browser seeks in video by asking for byte ranges)."""
            size = path.stat().st_size
            span = byte_range(self.headers.get("Range"), size)
            first, last = span if span else (0, size - 1)
            self.send_response(HTTPStatus.PARTIAL_CONTENT if span else HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes_type(path))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            if span:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.end_headers()
            with path.open("rb") as f:
                f.seek(first)
                remaining = last - first + 1
                while remaining > 0:
                    chunk = f.read(min(CHUNK_BYTES, remaining))
                    self.wfile.write(chunk)
                    remaining -= len(chunk)

        def do_GET(self) -> None:
            route = self.path.split("?")[0]
            if route in ("/", "/index.html"):
                return self.send_file(REPO / "upload" / "index.html")
            page_file = inside(REPO / "upload", route[len("/upload/"):]) if route.startswith("/upload/") else None
            if page_file:
                return self.send_file(page_file)
            if route == "/api/runs":
                return self.send_json(all_runs())
            if route.startswith("/api/status/") and run_folder(route.split("/")[-1]):
                return self.send_json(status(run_folder(route.split("/")[-1])))
            if route.startswith("/runs/"):
                return self.send_run_file(route[len("/runs/"):])
            self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)

        def send_run_file(self, rest: str) -> None:
            """/runs/<name>/...: the page and its script and style from demo/, the data and media from the run."""
            name, _, path = rest.partition("/")
            folder = run_folder(name)
            if folder is None:
                return self.send_bytes(b"no such run", "text/plain", HTTPStatus.NOT_FOUND)
            if path in ("", "index.html"):
                return self.send_bytes(run_page(name), "text/html; charset=utf-8")
            base = folder / "demo" if path.startswith(("data/", "media/")) else REPO / "demo"
            found = inside(base, path)
            if found is None:
                return self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)
            self.send_file(found)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", 0))
            if self.path.startswith("/api/cancel/") and run_folder(self.path.split("/")[-1]):
                folder = run_folder(self.path.split("/")[-1])
                if read_state(folder).get("state") not in ("queued", "running"):
                    return self.send_json({"error": "this run is not running"}, HTTPStatus.CONFLICT)
                cancel_run(folder)
                return self.send_json(status(folder))
            if self.path == "/api/upload":
                filename = Path(self.headers.get("X-Filename", "video.mp4")).name
                folder = new_run(filename)
                source = folder / ("source" + (Path(filename).suffix.lower() or ".mp4"))
                with source.open("wb") as f:
                    remaining = length
                    while remaining > 0:
                        chunk = self.rfile.read(min(CHUNK_BYTES, remaining))
                        f.write(chunk)
                        remaining -= len(chunk)
                start_job(folder, source, None)
                return self.send_json({"name": folder.name})
            if self.path == "/api/link":
                url = json.loads(self.rfile.read(length))["url"].strip()
                if not re.match(r"https?://", url):
                    return self.send_json({"error": "a link starts with http:// or https://"}, HTTPStatus.BAD_REQUEST)
                folder = new_run(url.rstrip("/").split("/")[-1], url)
                start_job(folder, None, url)
                return self.send_json({"name": folder.name})
            self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)

    return Handler


def mimetypes_type(path: Path) -> str:
    """The Content-Type for a served file."""
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def main() -> None:
    UPLOADS.mkdir(parents=True, exist_ok=True)
    mark_interrupted()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), make_handler())
    print(f"padel referee app: http://localhost:{PORT}  (Ctrl+C to stop; runs go to {UPLOADS})")
    server.serve_forever()


if __name__ == "__main__":
    main()
