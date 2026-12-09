"""The web app's rules, apart from its server (session M): the two modes and their limits, the upload checks, the
YouTube download's arguments, the queue, the rate limit, the daily cap and the clean-up. src/scripts/app.py serves them.
Session O: YouTube links in both modes, the link's details (title, length, frame rate) before any download, and empty
times meaning the video's start and end.

The queue, the rate limit and the daily cap are read from the runs' own states (each run folder's state.json), not
kept in the server's memory: on Modal the web container sleeps when idle and the jobs run on other containers, so
the run folders on the Volume are the only record that outlives a container.

Every number here is about the app (how long, how big, how many, how often), not about the referee's results.
"""

from __future__ import annotations

import calendar
import hashlib
import json
import re
import secrets
import subprocess
import sys
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

# A part shorter than the page's shortest clip (a live-play shot of 6 s) can never give a result (session N).
from padel.viz.clips import MIN_CLIP_SECONDS


@dataclass(frozen=True)
class Mode:
    """What one mode of the app allows."""
    name: str
    host: str                      # the address the server listens on
    port: int
    max_seconds: float             # the longest video accepted (s)
    max_bytes: int | None          # the largest upload accepted (bytes); None: no limit
    youtube: bool                  # the YouTube box (both modes since session O; for videos you have the right to use)
    max_waiting: int | None        # jobs that may wait behind the running one; None: no limit
    jobs_per_hour: int | None      # jobs one address may start in any hour; None: no limit
    keep_hours: float | None       # an upload and its results are deleted this long after its job ends; None: kept
    list_runs: bool                # the home page lists earlier runs (never in hosted mode: they are other people's)
    daily_cap_s: float | None      # processing time all jobs may use per UTC day (s); None: no cap
    details_per_hour: int | None = None   # YouTube detail look-ups one address may make in any hour; None: no limit
    youtube_only: bool = False     # links: only a YouTube video (hosted); else any http(s) link yt-dlp reads (local)


# On this Mac, as the earlier app (session G): up to 10 minutes, no size limit, runs kept in data/uploads/.
LOCAL = Mode("local", "127.0.0.1", 8003, 10 * 60, None, True, None, None, None, True, None)
# A public page that runs the pipeline on strangers' files (the brief's limits): 60 s and 300 MB per clip (a
# minute of 1080p broadcast is 20 to 150 MB), one job at a time with at most 5 waiting, 3 jobs per address per
# hour, 2 hours of processing per UTC day across everyone (the GPU's bill), and everything deleted 24 hours after
# its job ends. The port is $PORT on the host (7860 by default: a Hugging Face Space's).
# Session O: YouTube links too, with the same 60 s (a 10-minute part would take 70 to 100 minutes on the L4, past the
# job's 30-minute limit and most of the day's 2 hours), only YouTube video links, and at most 30 detail look-ups per
# address an hour (each one is a yt-dlp call on the web container; a person checks a few links, not dozens).
HOSTED = Mode("hosted", "0.0.0.0", 7860, 60, 300 * 1000 * 1000, True, 5, 3, 24, False, 2 * 3600,
              details_per_hour=30, youtube_only=True)
MODES = {"local": LOCAL, "hosted": HOSTED}
DAILY_CAP_MESSAGE = ("The app has done its share of work for today. Please come back tomorrow, or open a "
                     "sample.")

VIDEO_SUFFIXES = (".mp4", ".mov", ".mkv")
# The pipeline counts its limits in frames at 29.97 fps (gaps, windows, the ball's speed per frame), so a run
# takes 29.97 or 30 fps as is, and 59.94 or 60 fps at every other frame; other rates are refused (session G).
FRAME_RATES = {30000 / 1001: 1, 30.0: 1, 60000 / 1001: 2, 60.0: 2}
RATE_TOLERANCE = 0.05
WIDE_ASPECT, ASPECT_TOLERANCE = 16 / 9, 0.02
RATE_WINDOW_S = 3600.0             # "3 jobs an hour": counted over the last hour, not per clock hour
YOUTUBE_FORMAT = "bv*[height<=1080]"          # the pipeline's thresholds were set on 1080p broadcast video
YOUTUBE_SORT = "fps,res,vcodec:h264"
# Session O. A YouTube video's id: 11 letters, digits, "-" or "_". The link yt-dlp gets is rebuilt from it, so
# nothing else the user typed (a playlist, a start time, tracking parameters) reaches yt-dlp.
YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com")
DETAILS_TIMEOUT_S = 45             # the details call runs in a web request (Modal ends one at 150 s)
SOCKET_TIMEOUT_S = 20              # yt-dlp gives up on a silent connection after this long
# A part cut from a link can run a fraction of a second past the times asked (yt-dlp cuts at whole frames, and its
# container rounds up): the downloaded part is checked against the limit with this much slack.
SECTION_SLACK_S = 1.0
FRAME_RATES_LINE = ("Broadcast footage at 30 or 60 frames per second (29.97 and 59.94 included). Other frame rates "
                    "aren't supported yet.")   # session N's line, as the upload page says it
ONLY_YOUTUBE = ("Only a YouTube video link works here: youtube.com/watch?v=..., youtu.be/... or "
                "youtube.com/shorts/...; playlists, channels and other sites don't.")


def probe(path: Path) -> dict:
    """ffprobe's facts about a file's first video stream: duration (s), frame rate (fps), width, height (px), and
    the file's size (bytes); {} if ffprobe finds no video stream (not a video, or a broken one)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,r_frame_rate:format=duration,size", "-of", "json", str(path)],
                         capture_output=True, text=True).stdout
    data = json.loads(out or "{}")
    if not data.get("streams") or "duration" not in data.get("format", {}):
        return {}
    stream = data["streams"][0]
    num, den = (int(v) for v in stream["r_frame_rate"].split("/"))
    return {"duration_s": float(data["format"]["duration"]), "fps": num / den if den else 0.0,
            "width": int(stream["width"]), "height": int(stream["height"]), "bytes": int(data["format"]["size"])}


def frame_step(fps: float) -> int | None:
    """1 to keep every frame, 2 to keep every other one, None if the rate is not one the pipeline takes."""
    return next((step for rate, step in FRAME_RATES.items() if abs(fps - rate) < RATE_TOLERANCE), None)


def too_long(duration_s: float, mode: Mode, slack_s: float = 0.0) -> str | None:
    """The refusal for a video over the mode's length limit (plus slack_s), or None."""
    if duration_s <= mode.max_seconds + slack_s:
        return None
    limit = f"{mode.max_seconds:.0f} seconds" if mode.max_seconds < 120 else f"{mode.max_seconds / 60:.0f} minutes"
    length = f"{duration_s:.0f} seconds" if duration_s < 120 else f"{duration_s / 60:.1f} minutes"
    return f"This clip is {length} long; the limit here is {limit}."


def too_big(size_bytes: int, mode: Mode) -> str | None:
    """The refusal for an upload over the mode's size limit, or None."""
    if mode.max_bytes is None or size_bytes <= mode.max_bytes:
        return None
    return f"This file is {size_bytes / 1e6:.0f} MB; the limit here is {mode.max_bytes / 1e6:.0f} MB."


def refusal(facts: dict, mode: Mode, slack_s: float = 0.0) -> str | None:
    """Why a video cannot run (not a video, too long, too big, an unsupported frame rate or shape), or None. slack_s:
    seconds a part cut from a link may run past the limit (SECTION_SLACK_S)."""
    if not facts:
        return "This file is not a video I can read (ffprobe found no video stream in it)."
    reason = too_long(facts["duration_s"], mode, slack_s) or too_big(facts.get("bytes", 0), mode)
    if reason:
        return reason
    if frame_step(facts["fps"]) is None:
        return (f"The video runs at {facts['fps']:.2f} fps; the pipeline counts its limits in frames at 29.97 fps, "
                "so only 29.97, 30, 59.94 or 60 fps footage is accepted.")
    if abs(facts["width"] / facts["height"] - WIDE_ASPECT) > ASPECT_TOLERANCE:
        return f"The video is {facts['width']}x{facts['height']}; a 16:9 broadcast picture is needed."
    return None


def upload_suffix(filename: str) -> str | None:
    """The upload's suffix if it is one the app takes (.mp4, .mov or .mkv, any case), else None. Only this fixed
    suffix is kept from the user's file name; the name itself never reaches a path."""
    match = re.search(r"\.[A-Za-z0-9]+$", filename or "")
    suffix = match.group(0).lower() if match else ""
    return suffix if suffix in VIDEO_SUFFIXES else None


def parse_time(text: str) -> float | None:
    """Seconds from "75", "1:15" or "0:01:15" (h:mm:ss, whole seconds), or None if it is none of those. A dot is
    not read (session N): "2.10" meant 2 minutes 10 seconds to the person who typed it, and the app had read it as
    2.1 seconds and fetched a third of a second from the video's start."""
    if not re.fullmatch(r"\d{1,6}|(\d{1,3}:)?\d{1,2}:\d{2}", (text or "").strip()):
        return None
    seconds = 0.0
    for part in text.strip().split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def length_text(seconds: float) -> str:
    """A video's length as a clock: "7:26", or "1:52:10" past an hour (whole seconds)."""
    whole = round(seconds)
    hours, rest = divmod(whole, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


def limit_text(mode: Mode) -> str:
    """The mode's length limit in words: "60 seconds" or "10 minutes"."""
    return f"{mode.max_seconds:.0f} seconds" if mode.max_seconds < 120 else f"{mode.max_seconds / 60:.0f} minutes"


def youtube_section(start_text: str, end_text: str, mode: Mode,
                    duration_s: float | None = None) -> tuple[float, float] | str:
    """(start, end) in seconds for the part of a link to download, or the reason it cannot be used. With the video's
    length (duration_s, from its details), an empty start means the video's start and an empty end its end (session
    O); without it, both times are needed."""
    if "." in f"{start_text}{end_text}":
        return "Write the times with a colon, for example 2:10 and 2:40 (minutes:seconds); a dot is not read as one."
    start_text, end_text = (start_text or "").strip(), (end_text or "").strip()
    known = duration_s is not None
    start = 0.0 if known and not start_text else parse_time(start_text)
    end = duration_s if known and not end_text else parse_time(end_text)
    if start is None or end is None:
        return "Give the start and the end as minutes:seconds, for example 1:00 and 1:20."
    if known and start >= duration_s:
        return f"The start ({length_text(start)}) is after the video's end ({length_text(duration_s)})."
    if known and end > duration_s + SECTION_SLACK_S:
        return f"The end ({length_text(end)}) is after the video's end ({length_text(duration_s)})."
    if end <= start:
        return "The end must come after the start."
    if end - start < MIN_CLIP_SECONDS:
        return (f"This part is {end - start:.0f} seconds long; the page needs a live-play shot of at least "
                f"{MIN_CLIP_SECONDS:.0f} seconds, so ask for a longer part.")
    if known and (not start_text or not end_text) and end - start > mode.max_seconds:
        return (f"This video is {length_text(duration_s)} long. Pick a part of up to {limit_text(mode)} with Start "
                "and End.")
    return too_long(end - start, mode) or (start, end)


def youtube_video_id(url: str) -> str | None:
    """The video id of a YouTube video link (youtube.com/watch?v=..., youtu.be/..., youtube.com/shorts/...), or None
    for anything else (a playlist, a channel, another site)."""
    parts = urllib.parse.urlsplit((url or "").strip())
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https"):
        return None
    if host == "youtu.be":
        candidate = parts.path.strip("/")
    elif host in YOUTUBE_HOSTS and parts.path == "/watch":
        candidate = urllib.parse.parse_qs(parts.query).get("v", [""])[0]
    elif host in YOUTUBE_HOSTS and parts.path.startswith("/shorts/"):
        candidate = parts.path[len("/shorts/"):].strip("/")
    else:
        return None
    return candidate if YOUTUBE_ID.fullmatch(candidate) else None


def link_to_fetch(url: str, mode: Mode) -> tuple[str | None, str | None]:
    """(the link yt-dlp gets, None), or (None, why not). A YouTube video link is rebuilt from its id; in a mode that
    takes only YouTube (hosted) anything else is refused; on this Mac any other plain http(s) link goes as it is."""
    video_id = youtube_video_id(url)
    if video_id:
        return f"https://www.youtube.com/watch?v={video_id}", None
    if mode.youtube_only:
        return None, ONLY_YOUTUBE
    return (url, None) if is_web_link(url) else (None, "A link starts with http:// or https://.")


def ytdlp_base(url: str) -> list[str]:
    """What every yt-dlp call starts with: no config files, no playlist, YouTube's extractor alone for a YouTube
    link, a time limit on a silent connection, 1080p at most, and node for YouTube's JavaScript. Never cookies, an
    account or a proxy."""
    args = [sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist", "--socket-timeout",
            str(SOCKET_TIMEOUT_S), "-f", YOUTUBE_FORMAT, "-S", YOUTUBE_SORT, "--js-runtimes", "node"]
    return args + (["--use-extractors", "youtube"] if youtube_video_id(url) else [])


def youtube_args(url: str, start: float, end: float, target: Path, max_bytes: int | None = None) -> list[str]:
    """The yt-dlp command (an argument list, never a shell string) that downloads only start..end (s) of a
    link, as 1080p at most, into target; max_bytes caps the download (hosted mode). "--" ends the options, so a link
    can never be read as one."""
    cap = ["--max-filesize", str(max_bytes)] if max_bytes else []
    return ytdlp_base(url) + cap + ["--download-sections", f"*{start:.2f}-{end:.2f}", "--merge-output-format", "mp4",
                                    "-o", str(target), "--", url]


def details_args(url: str) -> list[str]:
    """The yt-dlp command that reads a link's details (title, length, the format it would fetch) without
    downloading."""
    return ytdlp_base(url) + ["--dump-single-json", "--skip-download", "--no-warnings", "--", url]


def parse_details(text: str) -> dict:
    """The details the app uses from yt-dlp's JSON: title, duration_s (None if unknown), live (a live or upcoming
    stream), fps of the format it would fetch (None if unknown)."""
    data = json.loads(text)
    fps = data.get("fps")
    return {"title": str(data.get("title") or ""), "duration_s": data.get("duration"),
            "live": bool(data.get("is_live")) or data.get("live_status") in ("is_live", "is_upcoming"),
            "fps": float(fps) if fps else None}


def details_refusal(details: dict, mode: Mode) -> str | None:
    """Why a link's video cannot run, from its details alone (before any download): a live stream, an unknown
    length, or a frame rate the pipeline does not take; None if it can."""
    if details["live"]:
        return "This is a live stream; the app runs on recorded videos. Try again once it is saved as a video."
    if details["duration_s"] is None:
        return "YouTube did not give this video's length, so its limits can't be checked before the download."
    if details["fps"] is not None and frame_step(details["fps"]) is None:
        return f"This video runs at {details['fps']:g} frames per second. {FRAME_RATES_LINE}"
    return None


def ytdlp_error(log: str) -> str:
    """yt-dlp's reason for a failure: its last "ERROR: [site] id: reason" line's reason, else the log's end."""
    errors = [line.split(": ", 2)[-1] for line in log.splitlines() if line.startswith("ERROR:")]
    return errors[-1] if errors else log.strip()[-300:]


def is_web_link(url: str) -> bool:
    """Does the text look like one http(s) link (no spaces, no shell or option tricks)?"""
    return bool(re.fullmatch(r"https?://[^\s\"'<>]+", url or ""))


def waiting(states: list[dict]) -> list[str]:
    """The ids of the jobs waiting their turn, first in first: every state "queued", by the time it was queued.
    Each state carries its run's "id"."""
    queued = [s for s in states if s.get("state") == "queued"]
    return [s["id"] for s in sorted(queued, key=lambda s: (s.get("queued_at", 0.0), s["id"]))]


def queue_position(states: list[dict], job_id: str) -> int | None:
    """1 for the next job to run, 2 for the one after it, ...; None if the job is not waiting."""
    ids = waiting(states)
    return ids.index(job_id) + 1 if job_id in ids else None


def queue_full(states: list[dict], mode: Mode) -> bool:
    """Are max_waiting jobs already waiting (never, without a limit)?"""
    return mode.max_waiting is not None and len(waiting(states)) >= mode.max_waiting


def jobs_this_hour(states: list[dict], address_key: str, now: float) -> int:
    """How many jobs this address (its key: address_key) had accepted over the last RATE_WINDOW_S seconds."""
    return sum(1 for s in states if s.get("address") == address_key
               and now - s.get("queued_at", 0.0) < RATE_WINDOW_S)


def rate_limited(states: list[dict], address_key: str, now: float, mode: Mode) -> bool:
    """Has this address started the mode's jobs_per_hour already (never, without a limit)?"""
    return mode.jobs_per_hour is not None and jobs_this_hour(states, address_key, now) >= mode.jobs_per_hour


def utc_day_start(now: float) -> float:
    """The epoch second at which the UTC day holding `now` began (the daily cap counts per UTC day)."""
    day = time.gmtime(now)
    return float(calendar.timegm((day.tm_year, day.tm_mon, day.tm_mday, 0, 0, 0)))


def processing_today(states: list[dict], now: float) -> float:
    """Seconds of processing every job used in the current UTC day: each job's time from "started" (it left the
    queue) to "ended" (or now, while it runs), the part of it inside today. The whole-rally fit afterwards runs on
    CPUs only and is not counted: the cap is about the GPU's time."""
    day_start = utc_day_start(now)
    used = 0.0
    for state in states:
        if state.get("started") is None:
            continue
        end = state.get("ended") or now
        used += max(0.0, min(end, now) - max(state["started"], day_start))
    return used


def over_daily_cap(states: list[dict], now: float, mode: Mode) -> bool:
    """Has today's processing reached the mode's daily cap (never, without a cap)? A job accepted just before the
    cap is reached still runs to its end, so a day can go over by at most one job's time."""
    return mode.daily_cap_s is not None and processing_today(states, now) >= mode.daily_cap_s


def address_key(address: str, salt: bytes) -> str:
    """What a run's state keeps of the address that sent it, for the rate limit: a salted hash (16 hex
    characters), not the address itself. The salt is a random secret kept beside the runs, so the key cannot be
    turned back into an address by trying every IPv4 address."""
    return hashlib.sha256(salt + address.encode()).hexdigest()[:16]


def client_address(peer: str, forwarded_for: str | None) -> str:
    """The address a request came from. Behind a host's proxy (Modal, Render, a Hugging Face Space) the socket's
    peer is the proxy, which appends the client's address to X-Forwarded-For; its last entry is the one the
    proxy added (earlier entries come from the client and could be anything)."""
    if forwarded_for and forwarded_for.strip():
        return forwarded_for.split(",")[-1].strip()
    return peer


def expired(state: dict, now: float, keep_hours: float | None) -> bool:
    """Should a run's folder be deleted? Yes when the mode deletes runs and its job ended over keep_hours ago.
    A queued or running job (no end yet) is never deleted, unless it was created over twice keep_hours ago: a job
    cut off without an end (its container stopped) must not stay forever."""
    if keep_hours is None:
        return False
    if state.get("ended") is None:
        return now - state.get("created", now) > 2 * keep_hours * 3600
    return now - state["ended"] > keep_hours * 3600


def new_job_id() -> str:
    """A random job id: 16 hex characters (64 bits), so nobody can guess another person's run."""
    return secrets.token_hex(8)


JOB_ID = re.compile(r"[0-9a-f]{16}|[A-Za-z0-9_-]{1,80}")   # new ids, and the earlier app's run names (local)
