"""Check the live app from this Mac, then put its link on the demo page (session M, item 4).

Run it after deploying (docs/GO_LIVE.md, step 3):
    ~/.venvs/padel-cv/bin/python src/scripts/go_live.py https://<workspace>--padel-ai-referee-web.modal.run
    ~/.venvs/padel-cv/bin/python src/scripts/go_live.py <link> --dry-run    # checks only: no file in the repo changes

The checks, from this Mac (HTTP requests, and headless Chrome through the app's own pages):
1. the link answers as the app in hosted mode, with the YouTube box and its 60-second limit (session O; another site
   is refused); and it asks the app for one YouTube video's details (no download) and says in one line whether
   YouTube answers the hosted app, a line that never stops it (YouTube often blocks cloud servers);
2. the home page and two samples open with no console error, and every panel of the viewer draws, the video too;
3. an upload over 60 seconds is refused before anything runs;
4. the 22.8 s cut of dev 80 (data/app_test/dev80_src24402.mp4, the demo clip's 683 frames), uploaded through the
   home page, runs to its results (up to 30 minutes, printing each stage): every panel draws, the JSON event log
   downloads, and its events match this Mac's run of the same cut (data/app_test/go_live_reference.json): the share
   within 2 frames, and whether the calls are the same (a GPU and the Mac can differ a little);
5. the address the rate limit counts is the one the host's proxy reports, not a header the client sets (a warning
   only: Modal's documentation does not say which header carries it).
Then it prints each stage's time beside the Mac's, the run's cost at Modal's prices for what src/deploy/modal_app.py
asks for, and from them a 60 s clip's time and cost.

Only if every check passes (and not in a dry run): LIVE_APP_URL in src/demo/app.js and the README's "Live app:" line
become the link, dist/site/ is exported again (the previous one kept beside it as dist/site_before_live*), the new
site is loaded in headless Chrome (no console error, every panel draws, "Try it on your own clip" opens the link),
and src/demo/app.js and README.md are committed. What it found goes to docs/go_live_report.md (in a dry run:
data/go_live/report_dry_run.md), and its last line is "Live: <link>" or "Not live yet: <the check that failed>".
"""

from __future__ import annotations

import argparse
import ast
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from padel import paths

REPO = paths.ROOT
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_server import byte_range  # noqa: E402  (Range requests: the viewer's video seeks)

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CLIP = REPO / "data" / "app_test" / "dev80_src24402.mp4"
REFERENCE = REPO / "data" / "app_test" / "go_live_reference.json"   # this Mac's run of CLIP, through the app
REPORT = REPO / "docs" / "go_live_report.md"
DRY_REPORT = REPO / "data" / "go_live" / "report_dry_run.md"
QA = REPO / "data" / "go_live"                  # stills of what Chrome saw
SAMPLES_TO_OPEN = 2
LONG_CLIP_S = 61                                # just over hosted mode's 60 s
RUN_TIMEOUT_S = 30 * 60                         # Modal's limit per job (src/deploy/modal_app.py)
POLL_S = 10
WITHIN_FRAMES = 2                               # the brief's matching window for events
MIN_MATCH_SHARE = 0.9                           # events matched within 2 frames: below this the check fails
LOG_EVENTS = ("contact", "serve", "rally_start", "rally_end", "outcome")
HOSTED_LINK_LIMIT_S = 60                        # session O: hosted mode's YouTube parts, as its uploads
YOUTUBE_CHECK = "https://www.youtube.com/watch?v=A9ABYEeOxOs"   # the Madrid point's video (session N): details only
# Modal's prices (modal.com/pricing, 2026-12-07): per second.
PRICE_L4_S, PRICE_CORE_S, PRICE_GIB_S = 0.000206, 0.0000131, 0.00000222
# This Mac on MPS (docs/final_report_M.md, item 1): a 60 s Rotterdam clip took 505.4 s through src/scripts/run_clip.py.
MAC_60S_CLIP_S = 505.4
CHROME_FLAGS = ["--headless=new", "--mute-audio", "--window-size=1440,1700", "--disable-web-security",
                "--disable-site-isolation-trials", "--disable-features=IsolateOrigins,site-per-process",
                "--autoplay-policy=no-user-gesture-required"]


class NotLive(Exception):
    """A check that failed, in plain words."""


# ------------------------------------------------------------------ HTTP

def request(url: str, data: bytes | None = None, headers: dict | None = None, timeout: float = 120):
    """(status, body bytes, headers) of one request; HTTP errors are answers too."""
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, response.read(), dict(response.headers)
    except urllib.error.HTTPError as error:
        return error.code, error.read(), dict(error.headers)


def get_json(url: str) -> dict:
    status, body, _ = request(url)
    if status != 200:
        raise NotLive(f"{url} answered HTTP {status}")
    return json.loads(body)


def app_config(link: str) -> dict:
    """The app's /api/config, or NotLive if the link does not answer as the app."""
    try:
        config = get_json(f"{link}/api/config")
    except (urllib.error.URLError, OSError, ValueError, NotLive) as error:
        raise NotLive(f"the link does not answer as the app ({type(error).__name__}: {error})") from None
    if config.get("mode") != "hosted":
        raise NotLive(f"the app answers in {config.get('mode')!r} mode, not hosted")
    return config


def check_routes(link: str, config: dict) -> list[str]:
    """The YouTube box with hosted mode's 60 s, another site refused by its route before anything runs, at least two
    samples; returns lines for the report."""
    if config.get("youtube") is not True or config.get("max_seconds") != HOSTED_LINK_LIMIT_S:
        raise NotLive(f"the hosted app does not offer the YouTube box with its {HOSTED_LINK_LIMIT_S}-second limit")
    status, body, _ = request(f"{link}/api/link", json.dumps({"url": "https://example.com/video", "start": "0:00",
                                                              "end": "0:10"}).encode())
    if status != 400 or "Only a YouTube video link" not in json.loads(body or b"{}").get("error", ""):
        raise NotLive(f"the link route did not refuse another site (HTTP {status})")
    if len(config.get("samples", [])) < SAMPLES_TO_OPEN:
        raise NotLive(f"the app lists {len(config.get('samples', []))} samples (dist/site/ missing from the image?)")
    return [f"Hosted mode with the YouTube box ({config['max_seconds']:.0f} s; another site refused: HTTP 400), "
            f"{len(config['samples'])} samples, limits {config['max_seconds']:.0f} s and {config['max_mb']:.0f} MB, "
            f"closed for today: {config['closed_for_today']}."]


def youtube_line(link: str) -> str:
    """Whether YouTube answers the hosted app: the app's details of YOUTUBE_CHECK (no download), in one line. Never a
    failed check: YouTube often blocks cloud servers, and uploads work either way."""
    url = f"{link}/api/link-details?url={urllib.parse.quote(YOUTUBE_CHECK, safe='')}"
    try:
        status, body, _ = request(url, timeout=120)
        answer = json.loads(body or b"{}")
    except (urllib.error.URLError, OSError, ValueError) as error:
        return f"YouTube refused the hosted app: {type(error).__name__}: {error}"
    if status == 200 and answer.get("title") is not None:
        return "YouTube from the hosted app: works"
    return f"YouTube refused the hosted app: {answer.get('error') or f'HTTP {status}'}"


def check_address(link: str) -> list[str]:
    """Does the rate limit's key follow a header the client could set? A warning, never a failure."""
    plain = get_json(f"{link}/api/address")
    spoofed = get_json_with(f"{link}/api/address", {"X-Forwarded-For": "203.0.113.9"})
    if plain["from"] == "socket":
        return ["Warning: the host's proxy passes no X-Forwarded-For, so every visitor counts as one address "
                "(the rate limit of 3 jobs an hour is then shared by everyone)."]
    if plain["key"] != spoofed["key"]:
        return ["Warning: the rate limit's address follows an X-Forwarded-For header the client sends, so a "
                "visitor could dodge the 3-jobs-an-hour limit (the daily cap still holds)."]
    return ["The rate limit counts the address the host's proxy reports (a forged X-Forwarded-For changes nothing)."]


def get_json_with(url: str, headers: dict) -> dict:
    status, body, _ = request(url, headers=headers)
    return json.loads(body) if status == 200 else {}


def check_long_upload(link: str) -> list[str]:
    """An upload over 60 seconds (a synthetic grey video) is refused, with no job made."""
    with tempfile.TemporaryDirectory(prefix="go_live_") as folder:
        path = Path(folder) / "long.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        f"color=c=gray:s=640x360:r=30000/1001:d={LONG_CLIP_S}", "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", str(path)], check=True)
        started = time.time()
        status, body, _ = request(f"{link}/api/upload", path.read_bytes(), {"X-Filename": "long.mp4"})
    answer = json.loads(body or b"{}")
    if status == 200 or "id" in answer or "60 seconds" not in answer.get("error", ""):
        raise NotLive(f"a {LONG_CLIP_S} s upload was not refused as too long (HTTP {status}: {answer})")
    return [f"A {LONG_CLIP_S} s upload is refused in {time.time() - started:.1f} s, before anything runs: "
            f"“{answer['error']}”"]


# ------------------------------------------------------------------ headless Chrome through the app's pages

PROBE = r"""<!doctype html><html><body>
<iframe id="f" style="width:1400px;height:1600px;border:0"></iframe>
<script>
const CONFIG = __CONFIG__;
const f = document.getElementById("f");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const post = (path, body) => fetch(path, { method: "POST", body: JSON.stringify(body) });
let errors = [];
// Every page the frame loads (a reload too) gets the error watchers.
f.addEventListener("load", () => {
  const w = f.contentWindow;
  w.addEventListener("error", (e) => errors.push(String(e.message)));
  w.addEventListener("unhandledrejection", (e) => errors.push(String(e.reason)));
  const original = w.console.error;
  w.console.error = (...a) => { errors.push(a.map(String).join(" ")); original.apply(w.console, a); };
});
function open(url) {
  return new Promise((resolve) => { f.addEventListener("load", resolve, { once: true }); f.src = url; });
}
function inked(canvas) {
  if (!canvas || !canvas.width) return 0;
  const data = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
  let n = 0;
  for (let i = 3; i < data.length; i += 4) { if (data[i] > 0) n += 1; }
  return n;
}
function lit(video) {             // pixels of the video's frame brighter than near-black: the picture drew
  const c = document.createElement("canvas");
  c.width = 320; c.height = 180;
  c.getContext("2d").drawImage(video, 0, 0, 320, 180);
  const data = c.getContext("2d").getImageData(0, 0, 320, 180).data;
  let n = 0;
  for (let i = 0; i < data.length; i += 4) { if (data[i] + data[i + 1] + data[i + 2] > 48) n += 1; }
  return n;
}
// The viewer's panels once it has settled: drawn pixels per canvas, rows, text, and the video's state.
async function panels(name) {
  await wait(6000);
  const w = f.contentWindow, doc = f.contentDocument;
  const toggle = doc.getElementById("view3d-toggle");
  if (toggle && doc.getElementById("view3d-panel").hidden) toggle.click();
  const v = doc.getElementById("video");
  v.pause();
  const frame = Math.round(w.eval("state.clip.n_frames") * 0.4);
  for (let k = 0; k < 8 && w.eval("state.frame") !== frame; k += 1) { w.seekToFrame(frame); await wait(1200); }
  await wait(800);
  const shot = doc.createElement("canvas");
  shot.width = 1280; shot.height = 720;
  shot.getContext("2d").drawImage(v, 0, 0, 1280, 720);
  shot.getContext("2d").drawImage(doc.getElementById("overlay"), 0, 0, 1280, 720);
  await post("/shot", { name, image: shot.toDataURL("image/jpeg", 0.85) });
  return { overlay: inked(doc.getElementById("overlay")), side: inked(doc.getElementById("sideview")),
           view3d: inked(doc.getElementById("view3d")), video_lit: lit(v),
           event_rows: doc.querySelectorAll("#events tbody tr").length,
           scouting_chars: (doc.getElementById("scouting") || { textContent: "" }).textContent.trim().length,
           video_ready: v.readyState, frame_reached: w.eval("state.frame") === frame,
           live_link: (doc.querySelector("#live-app a") || { href: null }).href };
}
async function home(task) {
  await open(task.url);
  await wait(2500);
  const doc = f.contentDocument;
  const shown = (id) => doc.getElementById(id).getClientRects().length > 0;   // laid out on the page, not only unhidden
  return { youtube_form_shown: shown("link-form"), samples: doc.querySelectorAll("#samples li").length,
           title: doc.title };
}
async function upload(task) {
  await open(task.url);
  await wait(2500);
  const blob = await (await fetch("/clip.mp4")).blob();
  f.contentWindow.sendFile(new File([blob], task.name, { type: "video/mp4" }));
  const started = Date.now();
  let id = null;
  while ((Date.now() - started) / 1000 < task.timeout_s) {
    await wait(3000);
    const path = f.contentWindow.location.pathname;
    if (!id && path.startsWith("/run/")) { id = path.split("/")[2]; await post("/started", { id }); }
    const doc = f.contentDocument;
    if (id && doc.getElementById("overlay")) return { id, panels: await panels("results") };
    const message = doc.getElementById("run-message") || doc.getElementById("upload-message");
    if (message && /error/.test(message.className) && message.textContent) return { id, ended: message.textContent };
  }
  return { id, ended: "timed out" };
}
(async () => {
  for (const task of CONFIG.tasks) {
    errors = [];
    let result;
    if (task.kind === "home") result = await home(task);
    else if (task.kind === "upload") result = await upload(task);
    else { await open(task.url); result = await panels(task.name); }
    await post("/report", { name: task.name, result, errors });
  }
  await post("/report", { name: "finished" });
})();
</script></body></html>"""


def probe_handler(page: bytes, clip: Path | None, reports: dict, started: threading.Event, out: Path):
    """The local server's handler: the probe page, the clip to upload, and the probe's reports and stills."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

        def do_GET(self) -> None:
            if self.path not in ("/probe.html", "/clip.mp4") or (self.path == "/clip.mp4" and clip is None):
                self.send_response(404)                   # a favicon, say
                self.end_headers()
                return
            body = page if self.path == "/probe.html" else clip.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html" if self.path == "/probe.html" else "video/mp4")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/shot":
                out.mkdir(parents=True, exist_ok=True)
                (out / f"{body['name']}.jpg").write_bytes(base64.b64decode(body["image"].split(",", 1)[1]))
            elif self.path == "/started":
                reports["upload_id"] = body["id"]
                started.set()
            else:
                reports[body["name"]] = body
            self.send_response(204)
            self.end_headers()

    return Handler


def run_probe(tasks: list[dict], clip: Path | None, out: Path, on_started=None, timeout_s: float = 600) -> dict:
    """Run the tasks in headless Chrome, one after the other in one frame; returns each task's report by name.
    on_started(job_id) runs in this thread while an upload's run goes on (to print its stages)."""
    reports, started = {}, threading.Event()
    page = PROBE.replace("__CONFIG__", json.dumps({"tasks": tasks})).encode()
    server = ThreadingHTTPServer(("127.0.0.1", 0), probe_handler(page, clip, reports, started, out))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="go_live_chrome_") as profile:
        chrome = subprocess.Popen([CHROME, *CHROME_FLAGS, f"--user-data-dir={profile}",
                                   f"http://127.0.0.1:{server.server_port}/probe.html"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + timeout_s
        try:
            while "finished" not in reports and time.time() < deadline and chrome.poll() is None:
                if started.is_set() and on_started is not None:
                    on_started(reports["upload_id"])
                    on_started = None
                time.sleep(1)
        finally:                                  # a failed check must not leave Chrome or the server running
            chrome.terminate()
            chrome.wait(timeout=30)
            server.shutdown()
    return reports


def panels_problem(name: str, report: dict | None) -> str | None:
    """Why a viewer's report fails (a console error, or a panel that drew nothing), or None."""
    if report is None:
        return f"{name}: Chrome sent no report (the page did not finish loading)"
    if report["errors"]:
        return f"{name}: console errors {report['errors'][:3]}"
    panels = report["result"] if "overlay" in report["result"] else report["result"].get("panels", {})
    empty = [key for key in ("overlay", "side", "view3d", "video_lit", "event_rows", "scouting_chars")
             if not panels.get(key)]
    if empty or panels.get("video_ready", 0) < 2:
        return f"{name}: panels that drew nothing: {empty or ['video']}"
    return None


# ------------------------------------------------------------------ the run on the cut of dev 80

def follow(link: str, job_id: str) -> dict:
    """Poll the run's status, printing each new stage, until it ends or RUN_TIMEOUT_S; returns its last status."""
    seen, started, where = set(), time.time(), None
    print(f"  the run: {link}/run/{job_id}/", flush=True)
    while time.time() - started < RUN_TIMEOUT_S:
        status = get_json(f"{link}/api/status/{job_id}")
        if "state" not in status:
            print("  status without a state:", str(status)[:200], flush=True)
        now = status.get("state", "waiting") if status.get("state", "waiting") != "running" else status.get("stage")
        if now != where:                          # waiting, the rewrite, the pipeline, its end
            print(f"  {time.time() - started:5.0f} s  {now}", flush=True)
            where = now
        for name in status.get("done", []):
            if name not in seen:
                seen.add(name)
                print(f"  {time.time() - started:5.0f} s  done: {name} ({status['stage_seconds'][name]} s)",
                      flush=True)
        if status.get("state", "waiting") not in ("waiting", "queued", "running"):   # no state yet: keep waiting
            return {**status, "followed_s": round(time.time() - started)}
        time.sleep(POLL_S)
    return get_json(f"{link}/api/status/{job_id}")


def log_rows(events: dict) -> list[dict]:
    """The rally log's rows of a clip's events.json (not the play before the log, session L)."""
    return [r for r in events["rows"] if r["event"] in LOG_EVENTS and not r.get("before_log")]


def call_summary(row: dict) -> list[tuple]:
    """What a row's calls decide (kind, decision, leaning), without their confidences, which may differ a little."""
    return [(c["kind"], c["decision"], c.get("leaning")) for c in row["calls"]]


def match_rows(reference: list[dict], live: list[dict]) -> list[tuple[dict, dict]]:
    """Greedy one-to-one pairs of the same event and surface within WITHIN_FRAMES frames."""
    used, pairs = set(), []
    for ref in reference:
        best = None
        for k, row in enumerate(live):
            gap = abs(row["frame"] - ref["frame"])
            same = (row["event"], row.get("surface")) == (ref["event"], ref.get("surface"))
            if k not in used and same and gap <= WITHIN_FRAMES and (best is None or gap < best[1]):
                best = (k, gap)
        if best:
            used.add(best[0])
            pairs.append((ref, live[best[0]]))
    return pairs


def compare_events(link: str, job_id: str, reference_run: Path) -> tuple[list[str], bool]:
    """The live run's events against this Mac's run of the same cut, clip by clip: report lines, and whether
    MIN_MATCH_SHARE of the Mac's events matched within 2 frames."""
    live_clips = get_json(f"{link}/run/{job_id}/data/clips.json")["clips"]
    mac_clips = json.loads((reference_run / "demo" / "data" / "clips.json").read_text())["clips"]
    lines, total, matched = [], 0, 0
    for mac in mac_clips:
        live = next((c for c in live_clips if c["source_start_frame"] == mac["source_start_frame"]), None)
        if live is None:
            lines.append(f"Clip {mac['id']}: not in the live run.")
            total += 1
            continue
        mac_rows = log_rows(json.loads((reference_run / "demo" / "data" / mac["id"] / "events.json").read_text()))
        live_rows = log_rows(get_json(f"{link}/run/{job_id}/data/{live['id']}/events.json"))
        pairs = match_rows(mac_rows, live_rows)
        with_calls = [(a, b) for a, b in pairs if a["calls"] or b["calls"]]
        same_calls = sum(1 for a, b in with_calls if call_summary(a) == call_summary(b))
        with_calls = len(with_calls)
        lines.append(f"Clip {mac['id']}: {len(pairs)} of the Mac's {len(mac_rows)} log events matched within "
                     f"{WITHIN_FRAMES} frames ({len(live_rows)} live); calls the same on {same_calls} of "
                     f"{with_calls} matched events with calls.")
        total, matched = total + len(mac_rows), matched + len(pairs)
    return lines, total > 0 and matched / total >= MIN_MATCH_SHARE


def check_download(link: str, job_id: str) -> list[str]:
    status, body, headers = request(f"{link}/run/{job_id}/event_log.json")
    if status != 200 or "attachment" not in headers.get("Content-Disposition", ""):
        raise NotLive(f"the JSON event log did not download (HTTP {status})")
    shots = json.loads(body)["shots"]
    return [f"The JSON event log downloads: {len(body) / 1e3:.0f} kB, {len(shots)} rally log(s)."]


def check_pages_and_run(link: str, config: dict, clip: Path, reference_run: Path) -> tuple[list[str], dict]:
    """Chrome: the home page, two samples, then the cut of dev 80 uploaded through the home page and followed to its
    results; then the JSON download and the events against the Mac's. Returns report lines and the run's status."""
    samples = config["samples"][:SAMPLES_TO_OPEN]
    tasks = ([{"kind": "home", "name": "home", "url": f"{link}/"}]
             + [{"kind": "viewer", "name": f"sample_{s}", "url": f"{link}/samples/{s}/"} for s in samples]
             + [{"kind": "upload", "name": clip.name, "url": f"{link}/", "timeout_s": RUN_TIMEOUT_S}])
    lines, final = [], {}
    print(f"Chrome: the home page, samples {samples}, then the upload of {clip.name} (up to "
          f"{RUN_TIMEOUT_S // 60} minutes)", flush=True)
    reports = run_probe(tasks, clip, QA, lambda job: final.update(follow(link, job)), RUN_TIMEOUT_S + 600)
    check_home(reports.get("home"))
    lines.append(f"The home page opens with no console error, the YouTube box, and "
                 f"{reports['home']['result']['samples']} samples.")
    for sample in samples:
        problem = panels_problem(f"sample {sample}", reports.get(f"sample_{sample}"))
        if problem:
            raise NotLive(problem)
    lines.append(f"Samples {', '.join(samples)} open with no console error; every panel draws, the video too.")
    upload = reports.get(clip.name)
    if upload is None or not upload["result"].get("id") or "panels" not in upload["result"]:
        raise NotLive(f"the upload of {clip.name}: {upload and upload['result']}")
    problem = panels_problem(f"the results of {clip.name}", upload)
    if problem:
        raise NotLive(problem)
    job = upload["result"]["id"]
    lines.append(f"{clip.name}, uploaded through the home page, ran to its results (run {job}, "
                 f"{final.get('followed_s', '?')} s from the upload to the end, the wait for a container included); "
                 "every panel draws, the video too, with no console error.")
    lines += check_download(link, job)
    event_lines, close_enough = compare_events(link, job, reference_run)
    lines += event_lines
    if not close_enough:
        raise NotLive(f"the events of {clip.name} match the Mac's run under {MIN_MATCH_SHARE:.0%} within "
                      f"{WITHIN_FRAMES} frames")
    return lines, final or get_json(f"{link}/api/status/{job}")


def check_home(home: dict | None) -> None:
    """The home page: no console error, and the YouTube box laid out (session O: hosted mode has it too)."""
    if home is None or home["errors"] or not home["result"].get("youtube_form_shown"):
        raise NotLive(f"the home page: {home and (home['errors'] or home['result'])}")


# ------------------------------------------------------------------ time and cost

def modal_resources() -> dict:
    """The constants src/deploy/modal_app.py sets (GPU, cores, memory), read from its source: it imports `modal`, which
    this venv does not have."""
    values = {}
    for node in ast.parse((paths.DEPLOY / "modal_app.py").read_text()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                values[node.targets[0].id] = ast.literal_eval(node.value)
            except ValueError:                   # an expression, not a plain literal: not one of the constants used
                pass
    return values


def timing_and_cost(status: dict, reference_run: Path) -> list[str]:
    """Each stage's time beside the Mac's, the run's cost at Modal's prices, and a 60 s clip's time and cost."""
    mac = json.loads((reference_run / "run_video.json").read_text())["stages"]
    live = status["stage_seconds"]
    lines = ["| Stage | Live (s) | This Mac (s) |", "| --- | ---: | ---: |"]
    lines += [f"| {name} | {live.get(name, '-')} | {mac.get(name, '-')} |" for name in mac]
    lines.append(f"| **all stages** | **{sum(live.values()):.0f}** | **{sum(mac.values()):.0f}** |")
    r = modal_resources()
    job_s = status["ended"] - status["started"]
    job_rate = PRICE_L4_S + r["GPU_CPUS"] * PRICE_CORE_S + r["GPU_MEMORY_MB"] / 1024 * PRICE_GIB_S
    fit_rate = r["FIT_CPUS"] * PRICE_CORE_S + r["FIT_MEMORY_MB"] / 1024 * PRICE_GIB_S
    fit_s = sum(c.get("seconds", 0) for c in ((status.get("fit") or {}).get("clips") or {}).values())
    scale = MAC_60S_CLIP_S / sum(mac.values())
    lines += ["", f"The job on the {r['GPU']} ({r['GPU_CPUS']:.0f} cores, {r['GPU_MEMORY_MB'] / 1024:.0f} GiB): "
              f"{job_s:.0f} s from leaving the queue to its end (the rewrite and the pipeline; the container's "
              f"start-up is billed too and not measured here): **${job_s * job_rate:.3f}** at "
              f"${job_rate:.6f} a second.",
              f"The whole-rally fit afterwards ({r['FIT_CPUS']:.0f} cores, {r['FIT_MEMORY_MB'] / 1024:.0f} GiB, no "
              f"GPU): {fit_s:.0f} s so far, ${fit_s * fit_rate:.3f}; at most 15 minutes per clip, "
              f"${900 * fit_rate:.3f}.",
              f"A 60 s clip: this Mac took {MAC_60S_CLIP_S:.0f} s against {sum(mac.values()):.0f} s for this cut, "
              f"so about {scale:.1f} times as long: **about {job_s * scale / 60:.0f} minutes and "
              f"${job_s * scale * job_rate:.2f}** for the job, plus up to ${900 * fit_rate:.2f} per clip for the fit."]
    return lines


# ------------------------------------------------------------------ the demo page gets the link

def set_live_url(link: str, repo: Path = REPO) -> None:
    """LIVE_APP_URL in src/demo/app.js and the README's "Live app:" line become the link."""
    edits = ((repo / "src" / "demo" / "app.js", r'^const LIVE_APP_URL = ".*";', f'const LIVE_APP_URL = "{link}";'),
             (repo / "README.md", r"^(- \*\*Live app:\*\* )\S+", rf"\g<1>{link}"))
    for path, pattern, replacement in edits:
        text, count = re.subn(pattern, replacement, path.read_text(), count=1, flags=re.M)
        if count != 1:
            raise NotLive(f"{path.name} has no line to put the link in")
        path.write_text(text)


def site_handler(root: Path):
    """A handler serving a folder with Range requests (the viewer's video seeks)."""
    kinds = {".js": "text/javascript", ".mp4": "video/mp4", ".json": "application/json", ".css": "text/css"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

        def do_GET(self) -> None:
            path = root / (self.path.split("?")[0].lstrip("/") or "index.html")
            if ".." in self.path or not path.is_file():
                self.send_response(404)
                self.end_headers()
                return
            data = path.read_bytes()
            span = byte_range(self.headers.get("Range"), len(data))
            first, last = span if span else (0, len(data) - 1)
            self.send_response(206 if span else 200)
            self.send_header("Content-Type", kinds.get(path.suffix, "text/html"))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            if span:
                self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
            self.end_headers()
            self.wfile.write(data[first:last + 1])

    return Handler


def check_site(site: Path, link: str) -> list[str]:
    """The new export in Chrome: no console error, every panel draws, and its "Try it on your own clip" line
    links to the live app, which answers."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), site_handler(site))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # Session O: the site's root is the front page; its first clip opens the viewer (#clip=<id>).
    first = json.loads((site / "data" / "clips.json").read_text())["clips"][0]["id"]
    reports = run_probe([{"kind": "viewer", "name": "site",
                          "url": f"http://127.0.0.1:{server.server_port}/#clip={first}"}], None, QA)
    server.shutdown()
    problem = panels_problem("the new demo page", reports.get("site"))
    if problem:
        raise NotLive(problem)
    href = (reports["site"]["result"].get("live_link") or "").rstrip("/")
    if href != link or request(link)[0] != 200:
        raise NotLive(f"the demo page's “Try it on your own clip” links to {href!r}, not to the live app")
    return [f"The re-exported demo page opens with no console error, every panel draws, and “Try it on your own "
            "clip” opens the live app."]


def publish(link: str) -> list[str]:
    """Put the link on the demo page, export the site beside the old one, check it, swap it in, commit."""
    set_live_url(link)
    new = REPO / "dist" / "site_live_new"
    shutil.rmtree(new, ignore_errors=True)
    subprocess.run([sys.executable, "src/scripts/export_site.py", "--out", str(new.relative_to(REPO))], cwd=REPO,
                   check=True)
    lines = check_site(new, link)
    kept = next(REPO / "dist" / f"site_before_live_{k}" for k in range(1, 1000)
                if not (REPO / "dist" / f"site_before_live_{k}").exists())
    (REPO / "dist" / "site").rename(kept)
    new.rename(REPO / "dist" / "site")
    subprocess.run(["git", "commit", "-m", f"Live app: {link} (src/scripts/go_live.py: every check passed); the demo "
                    "page links to it", "--", "src/demo/app.js", "README.md"], cwd=REPO, check=True)
    return lines + [f"dist/site/ re-exported (the previous one kept as {kept.relative_to(REPO)}); src/demo/app.js and "
                    "README.md committed. Upload dist/site/ to Cloudflare Pages again (docs/GO_LIVE.md, step 4)."]


# ------------------------------------------------------------------ the report

def write_report(path: Path, link: str, verdict: str, sections: dict[str, list[str]], dry_run: bool) -> None:
    """The report: what each check found, then the verdict line."""
    when = time.strftime("%Y-%m-%d %H:%M %Z")
    parts = [f"# Going live: {link}", "", f"{when}, by src/scripts/go_live.py" + (" (dry run)." if dry_run else ".")]
    for title, lines in sections.items():
        if lines:
            parts += ["", f"## {title}", ""] + lines
    parts += ["", verdict]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n")


def run_checks(link: str, dry_run: bool, sections: dict[str, list[str]]) -> str:
    """Every check in order (the first failure stops them), then the publishing; returns the verdict line."""
    reference = json.loads(REFERENCE.read_text())
    clip, reference_run = REPO / reference["clip"], REPO / reference["run"]
    try:
        if not re.fullmatch(r"https?://[^\s\"'<>\\]+", link):
            raise NotLive(f"{link!r} is not a web link (it should start with https://)")
        config = app_config(link)
        sections["YouTube"].append(youtube_line(link))
        sections["Checks"] += check_routes(link, config) + check_address(link) + check_long_upload(link)
        lines, status = check_pages_and_run(link, config, clip, reference_run)
        sections["Checks"] += lines
        sections["Time and cost"] += timing_and_cost(status, reference_run)
        if not dry_run:
            sections["The demo page"] += publish(link)
    except NotLive as failure:
        return f"Not live yet: {failure}"
    return f"Live: {link}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("link", help="the live app's link, as `modal deploy` printed it")
    parser.add_argument("--dry-run", action="store_true", help="the checks only: change no file in the repo")
    args = parser.parse_args()
    link = args.link.strip().rstrip("/")
    sections = {"Checks": [], "Time and cost": [], "The demo page": [], "YouTube": []}
    verdict = run_checks(link, args.dry_run, sections)
    report = DRY_REPORT if args.dry_run else REPORT
    write_report(report, link, verdict, sections, args.dry_run)
    for title, lines in sections.items():
        if lines:
            print(f"\n{title}:", *lines, sep="\n")
    print(f"\nReport: {report.relative_to(REPO)}")
    print(verdict)
    if not verdict.startswith("Live:"):
        sys.exit(1)                               # so a script that runs this can tell


if __name__ == "__main__":
    main()
