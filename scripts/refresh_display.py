"""Recompute only the display blocks of each demo clip's overlay.json: the clean ball, the side view (session H) and
the 3D view's court and cameras (session I); and in events.json the calls version (session J) and the serve's
block, the server's bounce row and the line before the first tag (session K2, padel.viz.serve_block).

build_demo.py rebuilds every demo file and stamps fresh meta; a change to the
display rules (padel.viz.ball_pieces, padel.viz.side_view) touches only the
"ball_clean" and "side_view" blocks (and session I's "view3d"), so this rewrites
just those, from the clip's own overlay and events files and the frozen
pipeline's derived data (read only). Everything else in overlay.json is kept
as it is.

Usage:
    python scripts/refresh_display.py [--clips shot_020 ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from build_demo import build_side_view
from padel.events.calls_v1_3 import DEFAULT_CALLS_VERSION, apply_calls
from padel.events.decision import default_threshold
from padel.io.derived import load_court_samples, set_derived_dir, shot_name
from padel.io.labels import save_json_atomic
from padel.viz.ball_track import display_ball
from padel.viz.before_log import FITS, add_before_log
from padel.viz.events_data import build_events, parse_logs
from padel.viz.serve_block import before_first_tag, serve_block, server_bounce_row
from padel.viz.tags import mark_tags
from padel.viz.view3d import view3d_block
from padel.viz.inputs import InputLog, read_names

REPO = Path(__file__).resolve().parents[1]
DEMO_DATA = REPO / "demo" / "data"
# Clips of another match carry its id prefix and read that run's derived folder (as render_demo_video.py).
OTHER_RUNS = {"kuwait_": REPO / "data" / "runs" / "kuwait_2026" / "derived"}


def derived_for(clip_id: str) -> Path:
    """The derived folder a clip's run wrote: another run's for a prefixed id, else Rotterdam's data/derived."""
    return next((path for prefix, path in OTHER_RUNS.items() if clip_id.startswith(prefix)), REPO / "data" / "derived")


def refresh_calls(clip: dict, events: dict, derived: Path, names: dict[str, str]) -> list:
    """Session J: the clip's event rows rebuilt from its frozen rally log, with the default calls version's calls
    (padel.events.calls_v1_3.DEFAULT_CALLS_VERSION; "1.0" gives session I's rows back). Only the calls can differ.
    Session S: version 1.3's point call also reads the shot's contact candidates (derived, read only). Returns the
    logs (none for a shot without a rally file, which only another video's clip can be: session M's app)."""
    rally_file = derived / "events" / "rallies" / shot_name(clip["shot_id"], ".json")
    raw = json.loads(rally_file.read_text()) if rally_file.exists() else None
    candidates = shot_candidates(derived, clip["shot_id"]) if raw is not None else None
    logs = None if raw is None else [apply_calls(log, DEFAULT_CALLS_VERSION, candidates) for log in parse_logs(raw)]
    events.update(build_events(logs, clip["source_start_frame"], clip["fps"], names))   # None: as build_demo.py
    events["calls_version"] = DEFAULT_CALLS_VERSION
    return logs or []


def shot_candidates(derived: Path, shot_id: int) -> list[dict] | None:
    """The shot's contact candidates as the contact stage wrote them (derived/events/contacts/), or None."""
    path = derived / "events" / "contacts" / shot_name(shot_id, ".json")
    return json.loads(path.read_text())["contacts"] if path.exists() else None


def add_serve_display(clip: dict, events: dict, logs: list, names: dict[str, str], overlay: dict) -> None:
    """Session K2 (display only): the serve's block, the server's bounce as its own row (in frame order, after
    the rows of its frame), and the line before the first tag. Run after mark_tags' input rows are final."""
    start, fps, threshold = clip["source_start_frame"], clip["fps"], default_threshold()
    events["serve_block"] = serve_block(logs, start, fps, names, threshold)
    ball_px = {frame: [x, y] for frame, x, y, _kind in overlay["ball"]}
    row = server_bounce_row(logs, start, fps, ball_px, threshold)
    if row is not None:
        events["rows"].append(row)
        events["rows"].sort(key=lambda r: r["frame"])      # stable: the log's rows of a frame keep their order


def refresh_clip(clip: dict, demo_data: Path = DEMO_DATA, derived: Path | None = None,
                 fits_dir: Path = FITS) -> dict:
    """Rewrite one clip's ball_clean, side_view and view3d blocks in place; returns the first two blocks' counts.
    Session M's app runs the same steps on an uploaded video's clips: demo_data is its run's demo/data folder,
    derived its run's derived folder, fits_dir its own session K fits (the defaults are the demo page's)."""
    derived = derived or derived_for(clip["id"])
    set_derived_dir(derived)
    path = demo_data / clip["id"] / "overlay.json"
    overlay = json.loads(path.read_text())
    events = json.loads((demo_data / clip["id"] / "events.json").read_text())
    names = read_names(derived / "events", clip["shot_id"], InputLog(derived.parent))
    logs = refresh_calls(clip, events, derived, names)
    overlay["ball_clean"] = display_ball(overlay, events["rows"], *load_court_samples(clip["shot_id"]))
    overlay["side_view"] = build_side_view(clip, overlay, events, names)
    overlay["view3d"] = view3d_block(clip)                 # session I: the 3D view's court and cameras
    save_json_atomic(path, overlay)
    add_serve_display(clip, events, logs, names, overlay)  # session K2, after the ball and side view read the rows
    events["tag_counts"] = mark_tags(events["rows"])      # session H3: each row's tag (display only)
    events["before_first_tag"] = before_first_tag(clip["id"], events["rows"], clip["fps"])
    # Session L, after every block above has read the log's rows: the serve checked by its own bounce, the serves
    # the log does not have, and the play before the log (rows marked before_log, with their own tags). It needs a
    # rally log (every demo clip has one; another video's clip may not).
    serve_check = add_before_log(clip, events, logs, names, overlay, derived, fits_dir) if logs else {}
    save_json_atomic(demo_data / clip["id"] / "events.json", events)
    return {"ball_clean": overlay["ball_clean"]["counts"], "side_view": overlay["side_view"]["counts"],
            "tags": events["tag_counts"], "serve_check": {k: v for k, v in serve_check.items()
                                                          if k != "logged_serve_test"}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--clips", nargs="*", help="only these clip ids")
    args = parser.parse_args()
    for clip in json.loads((DEMO_DATA / "clips.json").read_text())["clips"]:
        if not args.clips or clip["id"] in args.clips:
            print(clip["id"], json.dumps(refresh_clip(clip)), flush=True)


if __name__ == "__main__":
    main()
