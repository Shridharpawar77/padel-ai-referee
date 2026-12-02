"""Read the pipeline outputs the demo shows, from a data folder that other sessions may be rewriting.

Nothing here writes to the data folder. Each reader returns None when its
file does not exist, so the demo shows "pending" instead of failing. Every
file read is recorded with its modification time, so the demo says exactly
which outputs it was built from.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from padel.evaluation.ball import read_candidates
from padel.io.derived import shot_name
from padel.viz.overlay_data import read_track_rows

# Another session may be halfway through writing a file: wait and try again
# (the brief: wait a minute). Three tries cover a slow rewrite.
PARSE_RETRIES = 3
PARSE_RETRY_WAIT_S = 60
# C2's scouting stage counts a player's frames only when the identity is at
# least this confident (data/derived/events/scouting.json meta); use the same
# bar for the names on screen so the page and the scouting panel agree.
IDENTITY_MIN_CONFIDENCE = 0.8


class InputLog:
    """The files a build read, with their modification times (UTC)."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.files: dict[str, str] = {}

    def note(self, path: Path) -> None:
        """Record one file read."""
        modified = datetime.fromtimestamp(Path(path).stat().st_mtime, timezone.utc)
        self.files[str(Path(path).relative_to(self.data_dir))] = modified.strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json_retrying(path: Path) -> dict:
    """Parse a JSON file, waiting PARSE_RETRY_WAIT_S and retrying if it is caught mid-write."""
    for attempt in range(PARSE_RETRIES):
        try:
            return json.loads(Path(path).read_text())
        except json.JSONDecodeError:
            if attempt == PARSE_RETRIES - 1:
                raise
            print(f"{path} did not parse (being written?); retrying in {PARSE_RETRY_WAIT_S} s")
            time.sleep(PARSE_RETRY_WAIT_S)
    raise AssertionError("unreachable")


def read_json(path: Path, log: InputLog) -> dict | None:
    """A JSON file's content, or None if it does not exist."""
    if not Path(path).exists():
        return None
    data = load_json_retrying(path)
    log.note(path)
    return data


def read_names(events_dir: Path, shot_id: int, log: InputLog) -> dict[str, str]:
    """{slot: identity} for one shot from C2's identities.json (confident ones only); {} without it."""
    data = read_json(events_dir / "identities.json", log)
    if data is None:
        return {}
    slots = data.get("shots", {}).get(str(shot_id), {})
    return {slot: v["identity"] for slot, v in slots.items() if v.get("confidence", 0.0) >= IDENTITY_MIN_CONFIDENCE}


def ball_track_path(events_dir: Path, ball_model: str, shot_id: int, with_c3: bool) -> Path | None:
    """The track CSV to show: C3's flight-filled track when asked for and present, else C2's; None if neither."""
    folders = (["flight_tracks"] if with_c3 else []) + ["ball_tracks"]
    for folder in folders:
        path = events_dir / folder / ball_model / shot_name(shot_id, ".csv")
        if path.exists():
            return path
    return None


def read_ball(derived_dir: Path, ball_model: str, shot_id: int, with_c3: bool, log: InputLog):
    """("track", rows) from the chosen track CSV, else ("raw_detections", candidates), else (None, None)."""
    track = ball_track_path(derived_dir / "events", ball_model, shot_id, with_c3)
    if track is not None:
        log.note(track)
        return "track", read_track_rows(track)
    raw = derived_dir / "ball" / ball_model / shot_name(shot_id, ".csv")
    if raw.exists():
        log.note(raw)
        return "raw_detections", read_candidates([raw])
    return None, None
