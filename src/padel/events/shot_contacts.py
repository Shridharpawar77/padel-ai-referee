"""All contact candidates of one shot, with features, rule-based type and probability.

Glue between the ball track (padel.io.ball_tracks), the court and camera
samples, the players, the candidate finder (padel.events.contacts), the type
rules (padel.events.contact_type) and the learned step (padel.events.contact_model).
Writes data/derived/events/contacts/shot_NNN.json (scripts/detect_contacts.py).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

import yaml

from padel.events import contact_type, contacts
from padel.events.contact_model import contact_probability
from padel.events.contacts import find_candidates
from padel.events.flight_contacts import attach_flights, flights_file
from padel.io.ball_tracks import read_track
from padel.io.derived import (REPO_ROOT, events_dir, load_cameras, load_court_samples, load_players, nearest_sample,
                              shot_name)
from padel.io.meta import make_meta

CALIBRATION = REPO_ROOT / "configs" / "calibration.yaml"


def load_calibration(path: Path = CALIBRATION) -> dict:
    """configs/calibration.yaml (written by scripts/after_review.py), or {} before the review."""
    if not Path(path).exists():
        return {}
    return yaml.safe_load(Path(path).read_text()) or {}


def track_path(shot_id: int, model_name: str) -> Path:
    """The ball track the events stages use: the flight stage's track
    (data/derived/events/flight_tracks/<model>/shot_NNN.csv: reflections
    removed, gaps filled from flights) if it exists, else C2's
    (data/derived/events/ball_tracks/<model>/shot_NNN.csv). which_track says which."""
    flight = events_dir() / "flight_tracks" / model_name / shot_name(shot_id, ".csv")
    return flight if flight.exists() else events_dir() / "ball_tracks" / model_name / shot_name(shot_id, ".csv")


def which_track(shot_id: int, model_name: str) -> str:
    """"flight" or "c2": the track track_path returns."""
    return "flight" if track_path(shot_id, model_name).parent.parent.name == "flight_tracks" else "c2"


def contacts_path(shot_id: int) -> Path:
    """data/derived/events/contacts/shot_NNN.json."""
    return events_dir() / "contacts" / shot_name(shot_id, ".json")


def describe(candidate: dict, H, camera, players: list[dict], contact_model: dict | None) -> dict:
    """Add geometry features, the rule-based type and ambiguity notes to one candidate (C2's rules)."""
    candidate.update(contact_type.geometry_features(candidate, H, camera, players))
    candidate.update(contact_type.classify(candidate))
    candidate["notes"] = contact_type.ambiguity_notes(candidate)
    return candidate


def shot_contacts(shot_id: int, ball_model: str, contact_model: dict | None) -> list[dict]:
    """Every described contact candidate of a shot, with the flight evidence beside C2's answer and P(real).

    Candidates with no court sample within 1 s are dropped.
    """
    track = read_track(track_path(shot_id, ball_model))
    court_frames, homographies = load_court_samples(shot_id)
    camera_frames, cameras = load_cameras(shot_id)
    players = load_players(shot_id)
    described = []
    for candidate in find_candidates(track):
        H = nearest_sample(candidate["frame"], court_frames, homographies)
        if H is None:
            continue
        camera = nearest_sample(candidate["frame"], camera_frames, cameras)
        described.append(describe(candidate, H, camera, players.get(candidate["frame"], []), contact_model))
    described = attach_flights(described, flights_file(shot_id), players,
                               lambda frame: nearest_sample(frame, camera_frames, cameras))
    for c in described:
        c["p"] = round(contact_probability(contact_model, c), 4)
    return described


def constants() -> dict:
    """Every threshold of the contact stages, for the output meta."""
    names = {contacts: ("WINDOW_FRAMES", "NMS_FRAMES", "MIN_SPEED_PX", "TURN_MIN_DEG", "FLIP_MIN_VY_PX",
                        "SPEED_RATIO_MIN", "JUMP_MIN_SPEED_PX", "GRAVITY_DV_MAX_PX", "KICK_MIN_PX"),
             contact_type: ("RACKET_REACH", "RACKET_BOX_REACH", "WALL_NEAR_M", "FLOOR_MARGIN_M", "NET_MARGIN_M",
                            "NEAR_GLASS_AMBIGUOUS_Y_M", "FEET_BAND", "MIN_KEYPOINT_SCORE")}
    return {name: getattr(module, name) for module, keys in names.items() for name in keys}


def detect_all(shot_ids: list[int], ball_model: str, contact_model: dict | None) -> dict:
    """Write every tracked shot's contacts file and contacts/run.json; returns the run summary (with speed)."""
    out_dir = events_dir() / "contacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    started, frames, types = time.perf_counter(), 0, Counter()
    for shot_id in shot_ids:
        if not track_path(shot_id, ball_model).exists():
            continue
        found = shot_contacts(shot_id, ball_model, contact_model)
        frames += len(read_track(track_path(shot_id, ball_model))["frame"])
        types.update(c["type"] for c in found)
        meta = make_meta(ball_model=ball_model, constants=constants(), track=which_track(shot_id, ball_model),
                         contact_model="trained" if contact_model else "untrained (p = 0.5)")
        contacts_path(shot_id).write_text(json.dumps({"meta": meta, "shot_id": shot_id, "contacts": found}, indent=1) + "\n")
    seconds = time.perf_counter() - started
    run = {"meta": make_meta(), "device": "cpu", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1) if seconds else None, "types": dict(types)}
    (out_dir / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    return run
