"""One video in, the demo page's files out (session M): the web app's entry point, a thin wrapper around
src/scripts/run_video.py.

1. src/scripts/run_video.py's stages, in its order: the frozen pipeline with its rules for a video nobody labelled (its
   docstring says which), ending with build_demo.py's clips (overlay.json, events.json, scouting.json, and the 720p
   clip encoded for the web with its index at the front, padel.viz.media.cut_clip). Session S: a clip for every
   rally with a log (build_demo.py --every-rally), where run_video.py keeps the demo's rule (the 3 longest).
2. No court, no guess: the court fit runs with its fallback on (fit_court.py --court-fallback, session N: a second
   try only on shots the frozen fit found no court on, never with a looser bound; session P: every frozen sample is
   first checked line by line, and one with a painted line off paint counts as not ok); right after it, the run stops
   (exit code 3, <out>/stopped.json, a message saying what failed) if the fit passed its own check on fewer than
   half the live shots, or there were none.
3. The page's display data for each clip, made the way the demo's 8 clips got theirs (refresh_display.refresh_clip:
   version 1.1's calls, the clean ball, the side view's checked flights, the 3D view's court and cameras, the
   serve block with session L's own-bounce line, and the events from frame 1), and <out>/event_log.json: every
   rally log of the run as the pipeline wrote it (version 1.1's calls), for the page's download button.

The whole-rally fit (session K's side view) takes minutes to an hour per clip, so it is not run here:
src/scripts/run_fit.py runs it afterwards, with a time limit, while the results are already open.

Why a wrapper and not more stages in run_video.py: run_video.py is what the Kuwait run and the earlier app ran,
with its timing on record; the court stop and the page data are the app's, and display only.

Usage:
    python src/scripts/run_clip.py --video data/app_test/dev80_src24402.mp4 --out data/app_test/runs/dev80 \\
        [--prefix upload_] [--from page_data]
The video must be a constant-rate file whose container frame count is the number of frames it decodes
(src/scripts/app.py rewrites every upload that way first).
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path

from padel.viz.clips import MIN_SELF_CHECK_OK_SHARE

sys.path.insert(0, str(Path(__file__).resolve().parent))   # src/scripts/ is not a package; reuse run_video.py's stages
from run_video import DEFAULT_FLIGHT_WORKERS, REPO_ROOT, run_stage, stages  # noqa: E402

# The court counts as found when its fit passes its own check on at least half the live shots (the earlier app's
# rule for a camera view it can calibrate, session G).
MIN_CALIBRATED_SHARE = 0.5
NO_COURT_EXIT = 3
# The refusal's first sentence, then what failed (no_court_message), in plain words (session N).
NO_COURT_FIRST = "This app needs the broadcast camera behind one end of the court."
NO_LIVE_SHOT = "I couldn't find a live-play shot from the broadcast camera in this video."
NO_COURT_SEEN = "I couldn't find a padel court in its live-play shots: no court floor with lines I could fit."
NOT_CLOSE_ENOUGH = ("I found court lines, but couldn't match them to a padel court closely enough: the match held "
                    "on {frames:.0%} of the frames in {good} of {fitted} live-play shots, and {shots:.0%} of the "
                    "shots need it.")
PAGE_STAGE = "page_data"
OVERLAY_STAGE = "overlay_video"
COURT_STAGE = "fit_court"          # the stage after which the court check runs
DEMO_STAGE = "demo"                # run_video.py's page builder (build_demo.py)
OVERLAY_CRF = 23                   # x264's default quality: the download is for watching, not for measuring


def stage_names() -> list[str]:
    """Every stage of a run, in order: run_video.py's, then the page data and the overlay video."""
    return [name for name, _ in stages(Path("v"), Path("d"), "p", 1)] + [PAGE_STAGE, OVERLAY_STAGE]


def clip_stages(video: Path, out: Path, prefix: str, workers: int) -> list[tuple[str, list[str]]]:
    """The run's stages: run_video.py's with the court fallback on (the app's runs only) and, session S, a clip page
    for every rally (build_demo.py --every-rally: before, the 3 longest), then the page data and the overlay video
    (run here, no script)."""
    runs = [(name, command + ["--every-rally"] if name == DEMO_STAGE else command)
            for name, command in stages(video, out, prefix, workers, court_fallback=True)]
    return runs + [(PAGE_STAGE, []), (OVERLAY_STAGE, [])]


def calibrated_share(summary_csv: Path) -> tuple[int, int]:
    """(live shots whose court fit passes its own check, live shots fitted), from a run's court summary."""
    if not summary_csv.exists():
        return 0, 0
    with summary_csv.open() as f:
        rows = list(csv.DictReader(f))
    return sum(float(r["ok_share"]) >= MIN_SELF_CHECK_OK_SHARE for r in rows), len(rows)


def court_found(out: Path) -> bool:
    """Is there a live shot, and did the court fit pass its own check on at least MIN_CALIBRATED_SHARE of them?"""
    good, fitted = calibrated_share(out / "derived" / "court" / "summary.csv")
    return fitted > 0 and good >= MIN_CALIBRATED_SHARE * fitted


def write_event_log(out: Path) -> int:
    """<out>/event_log.json: every rally log the run wrote (derived/events/rallies/), as written; returns how many
    shots have one."""
    rallies = {path.stem: json.loads(path.read_text())
               for path in sorted((out / "derived" / "events" / "rallies").glob("shot_*.json"))}
    doc = {"what": "the rally logs of this run, as the pipeline wrote them (padel.io.event_log's schema), one file "
                   "per shot; calls version 1.1 (padel.events.calls_v1_1); nothing here is scored",
           "shots": rallies}
    (out / "event_log.json").write_text(json.dumps(doc, indent=1) + "\n")
    return len(rallies)


def page_data(out: Path) -> list[str]:
    """Each clip's display data, as the demo's (refresh_display.refresh_clip on the run's folders); returns the
    clip ids. Session K's fits, when run_fit.py has made them, are read from <out>/fits/."""
    from refresh_display import refresh_clip       # imports the page's modules only when this stage runs
    clips = json.loads((out / "demo" / "data" / "clips.json").read_text())["clips"]
    for clip in clips:
        refresh_clip(clip, out / "demo" / "data", out / "derived", out / "fits")
    write_event_log(out)
    return [clip["id"] for clip in clips]


def overlay_videos(out: Path) -> list[str]:
    """Each clip with the overlay burned in (the demo renderer's drawing, padel.viz.render.draw_frame, on the run's
    1080p frames), encoded once through ffmpeg's stdin into <out>/demo/media/<clip>_overlay.mp4 for the page's
    download button. 9.8 s for a 60 s clip on this Mac (session M), so it runs with the results."""
    from padel.io.video import iter_frames
    from padel.viz.render import OUTPUT_SIZE_PX, draw_frame, index_overlay
    video = Path(json.loads((out / "run_video.json").read_text())["video"])
    clips = json.loads((out / "demo" / "data" / "clips.json").read_text())["clips"]
    for clip in clips:
        data = out / "demo" / "data" / clip["id"]
        index, events = index_overlay(json.loads((data / "overlay.json").read_text())), \
            json.loads((data / "events.json").read_text())
        encoder = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s",
             f"{OUTPUT_SIZE_PX[0]}x{OUTPUT_SIZE_PX[1]}", "-r", clip["fps_fraction"], "-i", "-", "-c:v", "libx264",
             "-crf", str(OVERLAY_CRF), "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
             str(out / "demo" / "media" / f"{clip['id']}_overlay.mp4")], stdin=subprocess.PIPE)
        start = clip["source_start_frame"]
        for source_frame, image in iter_frames(video, start, start + clip["n_frames"]):
            draw_frame(image, index, events, source_frame - start, f"Your clip · {clip['id']} · frame "
                       f"{source_frame - start} · not scored", clip["fps"])
            encoder.stdin.write(image.tobytes())
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise subprocess.CalledProcessError(encoder.returncode, "ffmpeg (overlay video)")
    return [clip["id"] for clip in clips]


def any_court_fit(court_dir: Path) -> bool:
    """Did the court fit make a court (passed or not) on any sample of any shot (derived/court/shot_*.json)?"""
    return any(sample["H"] is not None for path in court_dir.glob("shot_*.json")
               for sample in json.loads(path.read_text())["samples"])


def no_court_message(out: Path) -> str:
    """The refusal in plain words: NO_COURT_FIRST, then whether there was no live-play shot, no court at all, or a
    court not matched closely enough on enough frames."""
    good, fitted = calibrated_share(out / "derived" / "court" / "summary.csv")
    if fitted == 0:
        reason = NO_LIVE_SHOT
    elif not any_court_fit(out / "derived" / "court"):
        reason = NO_COURT_SEEN
    else:
        reason = NOT_CLOSE_ENOUGH.format(frames=MIN_SELF_CHECK_OK_SHARE, good=good, fitted=fitted,
                                         shots=MIN_CALIBRATED_SHARE)
    return f"{NO_COURT_FIRST} {reason}"


def stop_without_court(out: Path) -> None:
    """Write <out>/stopped.json with the no-court message and exit with NO_COURT_EXIT."""
    good, fitted = calibrated_share(out / "derived" / "court" / "summary.csv")
    message = no_court_message(out)
    (out / "stopped.json").write_text(json.dumps({"reason": "no_court", "message": message,
                                                  "calibrated": f"{good} of {fitted} live shots"}) + "\n")
    print(message, f"(court fit passed its check on {good} of {fitted} live shots)", flush=True)
    sys.exit(NO_COURT_EXIT)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="this run's folder (derived/, qa/, demo/, ...)")
    parser.add_argument("--prefix", default="upload_", help="clip id prefix for the page data")
    parser.add_argument("--from", dest="start", help="resume at this stage (earlier outputs are kept)")
    parser.add_argument("--workers", type=int, default=DEFAULT_FLIGHT_WORKERS)
    args = parser.parse_args()
    video, out = args.video.resolve(), args.out.resolve()
    if out == (REPO_ROOT / "data").resolve():
        sys.exit("--out must be a new folder: data/ holds the frozen Rotterdam run")
    todo = clip_stages(video, out, args.prefix, args.workers)
    names = [name for name, _ in todo]
    todo = todo[names.index(args.start):] if args.start else todo
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / "run_video.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {"video": str(video), "stages": {}}
    for name, command in todo:
        started = time.perf_counter()
        if name == PAGE_STAGE:
            print(f"== {name}: clips {page_data(out)}", flush=True)
        elif name == OVERLAY_STAGE:
            print(f"== {name}: clips {overlay_videos(out)}", flush=True)
        else:
            run_stage(name, command)
        log["stages"][name] = round(time.perf_counter() - started, 1)
        log_path.write_text(json.dumps(log, indent=1) + "\n")
        if name == COURT_STAGE and not court_found(out):
            stop_without_court(out)
    log["total_seconds"] = round(sum(log["stages"].values()), 1)
    log_path.write_text(json.dumps(log, indent=1) + "\n")
    print(f"done in {log['total_seconds']} s; stage times in {log_path}", flush=True)


if __name__ == "__main__":
    main()
