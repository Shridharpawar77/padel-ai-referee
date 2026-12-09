"""Load, validate and save every hand-label file (formats in docs/labels/SCHEMA.md).

Each label file has a `validate_*` function that returns a list of problems
(empty when the file is fine), and `load_*` / `save_*` functions that refuse
an invalid file. Saves are atomic: the JSON goes to a temporary file that is
then renamed over the target, so a crash mid-save never leaves half a file.

The split of every frame is recomputed from src/configs/splits.yaml and must
match the folder the file lives in (docs/labels/dev/ or docs/labels/eval/).
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from padel.splits import split_for_frame, split_for_span

FRAME_WIDTH_PX = 1920
FRAME_HEIGHT_PX = 1080

SHOT_CLASSES = ("live", "replay", "closeup", "graphic", "other")
BALL_STATUSES = ("visible", "not_visible", "unsure")
CONTACT_TYPES = ("floor", "glass", "mesh", "net", "racket", "player", "other")
SIDES = ("near", "far")
SLOTS = ("near_left", "near_right", "far_left", "far_right")
IN_OUT = ("in", "out", "unclear")
ANSWERS = ("yes", "no", "unclear")
SERVE_CHECKS = ("below_waist", "bounce_behind_line", "server_behind_line", "lands_in_box")
WINNERS = ("near", "far", "unclear")
END_REASONS = ("double_bounce", "wall_first", "net", "mesh_dead", "out_of_court",
               "player_hit", "double_fault", "other", "unclear")
SPLITS = ("dev", "eval", "straddle")


# ---------------------------------------------------------------- file helpers

def utc_now() -> str:
    """Current UTC time as an ISO 8601 string, to the second, e.g. 2026-12-02T08:10:00Z."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path: Path) -> dict:
    """Read one JSON file."""
    with Path(path).open() as f:
        return json.load(f)


def save_json_atomic(path: Path, data: dict) -> None:
    """Write JSON to `path.tmp`, then rename it over `path` (atomic on one filesystem)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    os.replace(temporary, path)


def split_of_label_path(path: Path) -> str:
    """The split a label file belongs to, from its folder: docs/labels/dev/x.json -> "dev"."""
    split = Path(path).parent.name
    if split not in SPLITS:
        raise ValueError(f"{path}: label files must sit in docs/labels/dev, docs/labels/eval or docs/labels/straddle")
    return split


def rally_id_for(start_frame: int) -> str:
    """The id of the rally that starts at a source frame: "r" + 6 digits."""
    return f"r{start_frame:06d}"


# --------------------------------------------------------- small field checks

def is_int(value) -> bool:
    """True for a real int (bool is an int subclass in Python, so rule it out)."""
    return isinstance(value, int) and not isinstance(value, bool)


def is_number(value) -> bool:
    """True for an int or float that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def pixel_problems(where: str, x, y) -> list[str]:
    """Problems with a pixel position: both numbers, inside the 1920x1080 frame."""
    if not (is_number(x) and is_number(y)):
        return [f"{where}: x and y must be numbers, got {x!r}, {y!r}"]
    if not (0 <= x <= FRAME_WIDTH_PX and 0 <= y <= FRAME_HEIGHT_PX):
        return [f"{where}: ({x}, {y}) is outside the {FRAME_WIDTH_PX}x{FRAME_HEIGHT_PX} frame"]
    return []


def choice_problems(where: str, value, allowed: tuple) -> list[str]:
    """A problem if `value` is not one of `allowed`."""
    return [] if value in allowed else [f"{where}: {value!r} is not one of {allowed}"]


def frame_split_problems(where: str, frame, split: str) -> list[str]:
    """A frame must be a non-negative int that sits in the expected split."""
    if not is_int(frame) or frame < 0:
        return [f"{where}: frame must be an int >= 0, got {frame!r}"]
    if split_for_frame(frame) != split:
        return [f"{where}: frame {frame} is in {split_for_frame(frame)}, not {split}"]
    return []


def span_problems(where: str, start, end) -> list[str]:
    """A span needs int frames with 0 <= start < end."""
    if not (is_int(start) and is_int(end)) or not 0 <= start < end:
        return [f"{where}: bad span start={start!r} end={end!r}"]
    return []


# ------------------------------------------------------------------ shots

def validate_shot_labels(data: dict) -> list[str]:
    """Problems in docs/labels/shots_rotterdam.json (see docs/labels/SCHEMA.md)."""
    problems = [] if isinstance(data.get("meta"), dict) else ["meta: missing"]
    seen = set()
    for i, shot in enumerate(data.get("shots", [])):
        where = f"shots[{i}]"
        if not is_int(shot.get("shot_id")) or shot["shot_id"] in seen:
            problems.append(f"{where}: shot_id missing or repeated")
        seen.add(shot.get("shot_id"))
        span = span_problems(where, shot.get("start_frame"), shot.get("end_frame"))
        problems += span
        if not span and shot.get("split") != split_for_span(shot["start_frame"], shot["end_frame"]):
            problems.append(f"{where}: split {shot.get('split')!r} does not match its frames")
        problems += choice_problems(f"{where}.class", shot.get("class"), SHOT_CLASSES)
        if not is_int(shot.get("missed_cuts")) or shot["missed_cuts"] < 0:
            problems.append(f"{where}: missed_cuts must be an int >= 0")
        if not isinstance(shot.get("false_cut"), bool):
            problems.append(f"{where}: false_cut must be true or false")
        problems += choice_problems(f"{where}.prelabel", shot.get("prelabel"), SHOT_CLASSES + (None,))
    return problems


# ------------------------------------------------------------------- ball

def validate_ball_labels(data: dict, split: str) -> list[str]:
    """Problems in a ball-label file; every labelled frame must be in `split`."""
    problems = [] if isinstance(data.get("meta"), dict) else ["meta: missing"]
    label_frames = {}
    for i, stretch in enumerate(data.get("stretches", [])):
        problems += span_problems(f"stretches[{i}]", stretch.get("start_frame"), stretch.get("end_frame"))
        label_frames[stretch.get("stretch_id")] = set(stretch.get("label_frames", []))
    for i, rejected in enumerate(data.get("rejected_stretches", [])):
        if rejected.get("stretch_id") in label_frames:
            problems.append(f"rejected_stretches[{i}]: stretch {rejected.get('stretch_id')} is also in use")
    seen = set()
    for i, label in enumerate(data.get("frames", [])):
        problems += ball_frame_problems(f"frames[{i}]", label, split, label_frames, seen)
        seen.add(label.get("frame"))
    return problems


def ball_frame_problems(where: str, label: dict, split: str, label_frames: dict, seen: set) -> list[str]:
    """Problems with one labelled ball frame."""
    frame = label.get("frame")
    problems = frame_split_problems(where, frame, split)
    if frame in seen:
        problems.append(f"{where}: frame {frame} is labelled twice")
    if frame not in label_frames.get(label.get("stretch_id"), set()):
        problems.append(f"{where}: frame {frame} is not a label frame of stretch {label.get('stretch_id')!r}")
    problems += choice_problems(f"{where}.status", label.get("status"), BALL_STATUSES)
    if label.get("status") == "visible":
        problems += pixel_problems(where, label.get("x"), label.get("y"))
    elif "x" in label or "y" in label:
        problems.append(f"{where}: x and y are only allowed when the ball is visible")
    return problems


# ---------------------------------------------------------------- rallies

def rally_split(rally: dict) -> str:
    """Split of a rally from its frames; an unfinished rally goes by its start frame."""
    if rally.get("end_frame") is None:
        return split_for_frame(rally["start_frame"])
    return split_for_span(rally["start_frame"], rally["end_frame"])


def validate_rallies(data: dict, split: str) -> list[str]:
    """Problems in a rallies.json; every rally must be in `split` and none may overlap."""
    problems = [] if isinstance(data.get("meta"), dict) else ["meta: missing"]
    previous_end = -1
    for i, rally in enumerate(data.get("rallies", [])):
        where = f"rallies[{i}]"
        start, end = rally.get("start_frame"), rally.get("end_frame")
        if not is_int(start) or start < 0 or (end is not None and span_problems(where, start, end)):
            problems.append(f"{where}: bad span start={start!r} end={end!r}")
            continue
        if start < previous_end:
            problems.append(f"{where}: starts at {start}, before the previous rally ends")
        previous_end = end if end is not None else start + 1
        problems += rally_problems(where, rally, split)
    return problems


def rally_problems(where: str, rally: dict, split: str) -> list[str]:
    """Problems with one rally's own fields (its span is already known to be sane)."""
    problems = []
    if rally.get("rally_id") != rally_id_for(rally["start_frame"]):
        problems.append(f"{where}: rally_id should be {rally_id_for(rally['start_frame'])}")
    if not is_int(rally.get("shot_id")):
        problems.append(f"{where}: shot_id must be an int")
    if rally_split(rally) != split or rally.get("split") != split:
        problems.append(f"{where}: split is {rally_split(rally)} by its frames, file is {split}, "
                        f"field says {rally.get('split')!r}")
    for flag in ("starts_mid_rally", "cut_before_end"):
        if not isinstance(rally.get(flag), bool):
            problems.append(f"{where}.{flag}: must be true or false")
    finished = rally.get("end_frame") is not None
    allowed_winners = WINNERS if finished else WINNERS + (None,)
    allowed_reasons = END_REASONS if finished else END_REASONS + (None,)
    problems += choice_problems(f"{where}.point_won_by", rally.get("point_won_by"), allowed_winners)
    problems += choice_problems(f"{where}.end_reason", rally.get("end_reason"), allowed_reasons)
    problems += contacts_problems(where, rally)
    if rally.get("serve") is not None:
        problems += serve_problems(f"{where}.serve", rally["serve"], rally["start_frame"])
    return problems


def contacts_problems(where: str, rally: dict) -> list[str]:
    """Contacts must be in frame order and inside the rally's span."""
    problems = []
    end = rally["end_frame"] if rally.get("end_frame") is not None else float("inf")
    previous = -1
    for i, contact in enumerate(rally.get("contacts", [])):
        frame = contact.get("frame")
        if not is_int(frame) or not rally["start_frame"] <= frame < end:
            problems.append(f"{where}.contacts[{i}]: frame {frame!r} is outside the rally")
        elif frame < previous:
            problems.append(f"{where}.contacts[{i}]: contacts must be in frame order")
        else:
            previous = frame
        problems += contact_problems(f"{where}.contacts[{i}]", contact)
    return problems


def contact_problems(where: str, contact: dict) -> list[str]:
    """Field checks for one contact: type, position, side, in_out, player_slot."""
    kind = contact.get("type")
    problems = choice_problems(f"{where}.type", kind, CONTACT_TYPES)
    if contact.get("x") is not None or contact.get("y") is not None:
        problems += pixel_problems(where, contact.get("x"), contact.get("y"))
    problems += choice_problems(f"{where}.side", contact.get("side"), SIDES + (None,))
    if kind != "net" and contact.get("side") is None:
        problems.append(f"{where}: side is required for a {kind} contact")
    if kind == "floor":
        problems += choice_problems(f"{where}.in_out", contact.get("in_out"), IN_OUT)
    elif "in_out" in contact:
        problems.append(f"{where}: in_out is only for floor contacts")
    if kind in ("racket", "player"):
        slot = contact.get("player_slot")
        problems += choice_problems(f"{where}.player_slot", slot, SLOTS + ("unclear",))
        if slot in SLOTS and contact.get("side") != slot.split("_")[0]:
            problems.append(f"{where}: side {contact.get('side')!r} contradicts player_slot {slot}")
    elif "player_slot" in contact:
        problems.append(f"{where}: player_slot is only for racket and player contacts")
    return problems


def serve_problems(where: str, serve: dict, start_frame: int) -> list[str]:
    """The serve hit is the rally start; four checks, each yes, no or unclear."""
    problems = []
    if serve.get("hit_frame") != start_frame:
        problems.append(f"{where}: hit_frame {serve.get('hit_frame')!r} must equal start_frame {start_frame}")
    problems += pixel_problems(where, serve.get("x"), serve.get("y"))
    problems += choice_problems(f"{where}.server_slot", serve.get("server_slot"), SLOTS + ("unclear",))
    checks = serve.get("checks", {})
    if set(checks) != set(SERVE_CHECKS):
        problems.append(f"{where}.checks: needs exactly {SERVE_CHECKS}")
    for name, answer in checks.items():
        problems += choice_problems(f"{where}.checks.{name}", answer, ANSWERS)
    return problems


# ----------------------------------------------------------- court points

def validate_court_points(data: dict, split: str, landmark_names: set[str] | None = None) -> list[str]:
    """Problems in a court_points.json; landmark names checked when given."""
    problems = [] if isinstance(data.get("meta"), dict) else ["meta: missing"]
    seen = set()
    for i, entry in enumerate(data.get("frames", [])):
        where = f"frames[{i}]"
        problems += frame_split_problems(where, entry.get("frame"), split)
        if entry.get("frame") in seen:
            problems.append(f"{where}: frame {entry.get('frame')} appears twice")
        seen.add(entry.get("frame"))
        for name, point in entry.get("points", {}).items():
            if landmark_names is not None and name not in landmark_names:
                problems.append(f"{where}: unknown landmark {name!r}")
            if not (isinstance(point, list) and len(point) == 2):
                problems.append(f"{where}.{name}: must be [x, y]")
                continue
            problems += pixel_problems(f"{where}.{name}", *point)
    return problems


# --------------------------------------------------------- load and save

def raise_if_problems(path: Path, problems: list[str]) -> None:
    """Stop with every problem listed, so a bad file is fixed in one go."""
    if problems:
        raise ValueError(f"{path}: {len(problems)} problem(s):\n  " + "\n  ".join(problems))


def load_shot_labels(path: Path) -> dict:
    """Read and validate docs/labels/shots_rotterdam.json."""
    data = load_json(path)
    raise_if_problems(path, validate_shot_labels(data))
    return data


def save_shot_labels(path: Path, data: dict) -> None:
    """Sort by shot_id, stamp the time, validate and write atomically."""
    data["shots"] = sorted(data["shots"], key=lambda shot: shot["shot_id"])
    data["meta"]["updated_utc"] = utc_now()
    raise_if_problems(path, validate_shot_labels(data))
    save_json_atomic(path, data)


def load_ball_labels(path: Path) -> dict:
    """Read and validate a ball-label file; its split comes from its folder."""
    data = load_json(path)
    raise_if_problems(path, validate_ball_labels(data, split_of_label_path(path)))
    return data


def save_ball_labels(path: Path, data: dict) -> None:
    """Sort by frame, stamp the time, validate and write atomically."""
    data["frames"] = sorted(data["frames"], key=lambda label: label["frame"])
    data["meta"]["updated_utc"] = utc_now()
    raise_if_problems(path, validate_ball_labels(data, split_of_label_path(path)))
    save_json_atomic(path, data)


def load_rallies(path: Path) -> dict:
    """Read and validate a rallies.json; its split comes from its folder."""
    data = load_json(path)
    raise_if_problems(path, validate_rallies(data, split_of_label_path(path)))
    return data


def save_rallies(path: Path, data: dict) -> None:
    """Sort rallies and their contacts by frame, stamp the time, validate and write atomically."""
    data["rallies"] = sorted(data["rallies"], key=lambda rally: rally["start_frame"])
    for rally in data["rallies"]:
        rally["contacts"] = sorted(rally["contacts"], key=lambda contact: contact["frame"])
    data["meta"]["updated_utc"] = utc_now()
    raise_if_problems(path, validate_rallies(data, split_of_label_path(path)))
    save_json_atomic(path, data)


def load_court_points(path: Path, landmark_names: set[str] | None = None) -> dict:
    """Read and validate a court_points.json; its split comes from its folder."""
    data = load_json(path)
    raise_if_problems(path, validate_court_points(data, split_of_label_path(path), landmark_names))
    return data


def save_court_points(path: Path, data: dict, landmark_names: set[str] | None = None) -> None:
    """Sort by frame, stamp the time, validate and write atomically."""
    data["frames"] = sorted(data["frames"], key=lambda entry: entry["frame"])
    data["meta"]["updated_utc"] = utc_now()
    raise_if_problems(path, validate_court_points(data, split_of_label_path(path), landmark_names))
    save_json_atomic(path, data)
