"""All contact candidates of one shot, with features, rule-based type and probability.

Glue between the ball track (padel.io.ball_tracks), the court and camera
samples, the players, the candidate finder (padel.events.contacts), the type
rules (padel.events.contact_type) and the learned step (padel.events.contact_model).
Writes data/derived/events/contacts/shot_NNN.json (src/scripts/detect_contacts.py).
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

import yaml

from padel import paths
from padel.events import contact_type, contacts, far_bounces, physical_rules, rally_structure
from padel.events.contact_model import contact_probability
from padel.events.contacts import find_candidates
from padel.events.decision import load_events_config
from padel.events.enclosure import retype_outside_floor
from padel.events.far_bounces import add_far_bounces
from padel.events.flight_contacts import attach_flights, flights_file
from padel.events.physical_rules import apply_physical_rules
from padel.events.rally_structure import far_windows, floor_y_of_track
from padel.events.type_model import apply_type_model
from padel.io.ball_tracks import read_track
from padel.io.derived import (events_dir, load_cameras, load_court_samples, load_players, nearest_sample,
                              shot_name, video_fps)
from padel.io.meta import make_meta

CALIBRATION = paths.CONFIGS / "calibration.yaml"


def load_calibration(path: Path = CALIBRATION) -> dict:
    """src/configs/calibration.yaml (written by src/scripts/after_review.py), or {} before the review."""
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


def shot_contacts(shot_id: int, ball_model: str, contact_model: dict | None, sigma_px: float,
                  type_model: dict | None = None) -> tuple[list[dict], list[dict], dict]:
    """Every described contact candidate of a shot, with the flight evidence beside C2's answer, the far
    bounces the rally's structure adds (padel.events.far_bounces), floor contacts beyond a side wall
    retyped (padel.events.enclosure), the physical rules applied (padel.events.physical_rules: one
    bounce and one swing at a time), the learned type step where calibration.yaml says to use it
    (padel.events.type_model), and P(real); plus the far-bounce search report and the counts the
    physical rules and the type step retyped.

    sigma_px is the bounce pixel's error for position calls (configured, times the dev multiplier).
    Candidates with no court sample within 1 s are dropped.
    """
    track = read_track(track_path(shot_id, ball_model))
    court = load_court_samples(shot_id)
    camera_frames, cameras = load_cameras(shot_id)
    players = load_players(shot_id)
    homography_at = lambda frame: nearest_sample(frame, *court)
    camera_at = lambda frame: nearest_sample(frame, camera_frames, cameras)
    described = []
    for candidate in find_candidates(track):
        H = homography_at(candidate["frame"])
        if H is None:
            continue
        described.append(describe(candidate, H, camera_at(candidate["frame"]), players.get(candidate["frame"], []),
                                  contact_model))
    described = attach_flights(described, flights_file(shot_id), players, camera_at)
    windows = far_windows(described, track, floor_y_of_track(track, homography_at), players)
    described, report = add_far_bounces(
        described, windows, track, homography_at, camera_at, players, float(video_fps()),
        lambda c: describe(c, homography_at(c["frame"]), camera_at(c["frame"]), players.get(c["frame"], []), None))
    for c in described:
        retype_outside_floor(c, homography_at(c["frame"]), camera_at(c["frame"]), sigma_px)
        c["p"] = round(contact_probability(contact_model, c), 4)
    retyped = apply_physical_rules(described)
    retyped["learned type"] = apply_type_model(type_model, described)
    return described, report, retyped


def constants() -> dict:
    """Every threshold of the contact stages, for the output meta."""
    names = {contacts: ("WINDOW_FRAMES", "NMS_FRAMES", "MIN_SPEED_PX", "TURN_MIN_DEG", "FLIP_MIN_VY_PX",
                        "SPEED_RATIO_MIN", "JUMP_MIN_SPEED_PX", "GRAVITY_DV_MAX_PX", "KICK_MIN_PX"),
             contact_type: ("RACKET_REACH", "RACKET_BOX_REACH", "WALL_NEAR_M", "FLOOR_MARGIN_M", "NET_MARGIN_M",
                            "NEAR_GLASS_AMBIGUOUS_Y_M", "FEET_BAND", "MIN_KEYPOINT_SCORE"),
             rally_structure: ("NEAR_SURE_MARGIN_M", "HIT_CLUSTER_FRAMES", "MIN_WINDOW_FRAMES", "VOLLEY_LINE_MARGIN_M",
                               "VOLLEY_HIT_HEIGHT_M"),
             far_bounces: ("FLOOR_MARGIN_M", "NET_CLEAR_M", "HIT_GUARD_FRAMES", "NEAR_PLAYER_PAD", "MIN_RISE_PX",
                           "X_REVERSAL_PX", "MIN_KICK_MPS", "MAX_KICK_MPS", "BOUNCE_FRAME_SIGMA"),
             physical_rules: ("ONE_BOUNCE_FRAMES", "ONE_SWING_FRAMES", "ONE_NET_FRAMES")}
    prefix = {far_bounces: "far_bounces.", rally_structure: "rally_structure.", physical_rules: "physical_rules."}
    return {prefix.get(module, "") + name: getattr(module, name) for module, keys in names.items() for name in keys}


def detect_all(shot_ids: list[int], ball_model: str, contact_model: dict | None,
               sigma_multiplier: float = 1.0, type_model: dict | None = None) -> dict:
    """Write every tracked shot's contacts file and contacts/run.json; returns the run summary (with speed).

    sigma_multiplier: the dev-fitted scale of the bounce pixel error (src/configs/calibration.yaml; 1.0 before).
    type_model: the learned type step (src/configs/calibration.yaml); it changes types only if its "used" is true.
    """
    out_dir = events_dir() / "contacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    started, frames, types = time.perf_counter(), 0, Counter()
    sigma_px = load_events_config()["position"]["ball_sigma_px"] * sigma_multiplier
    for shot_id in shot_ids:
        if not track_path(shot_id, ball_model).exists():
            continue
        found, far_search, rules = shot_contacts(shot_id, ball_model, contact_model, sigma_px, type_model)
        frames += len(read_track(track_path(shot_id, ball_model))["frame"])
        types.update(c["type"] for c in found)
        meta = make_meta(ball_model=ball_model, constants=constants(), track=which_track(shot_id, ball_model),
                         contact_model="trained" if contact_model else "untrained (p = 0.5)",
                         type_model="used" if type_model and type_model.get("used") else "not used")
        body = {"meta": meta, "shot_id": shot_id, "contacts": found, "far_bounce_search": far_search,
                "physical_rules": rules}
        contacts_path(shot_id).write_text(json.dumps(body, indent=1) + "\n")
    seconds = time.perf_counter() - started
    run = {"meta": make_meta(), "device": "cpu", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1) if seconds else None, "types": dict(types)}
    (out_dir / "run.json").write_text(json.dumps(run, indent=1) + "\n")
    return run
