"""All contact candidates of one shot, with features, rule-based type and probability.

Glue between the ball track (padel.io.ball_tracks), the court and camera
samples, the players, the candidate finder (padel.events.contacts), the type
rules (padel.events.contact_type) and the learned step (padel.events.contact_model).
"""

from __future__ import annotations

from pathlib import Path

import yaml

from padel.events import contact_type
from padel.events.contact_model import contact_probability
from padel.events.contacts import find_candidates
from padel.io.ball_tracks import read_track
from padel.io.derived import (EVENTS_DIR, REPO_ROOT, load_cameras, load_court_samples, load_players, nearest_sample,
                              shot_name)

CALIBRATION = REPO_ROOT / "configs" / "calibration.yaml"


def load_calibration(path: Path = CALIBRATION) -> dict:
    """configs/calibration.yaml (written by scripts/after_review.py), or {} before the review."""
    if not Path(path).exists():
        return {}
    return yaml.safe_load(Path(path).read_text()) or {}


def track_path(shot_id: int, model_name: str) -> Path:
    """data/derived/events/ball_tracks/<model>/shot_NNN.csv."""
    return EVENTS_DIR / "ball_tracks" / model_name / shot_name(shot_id, ".csv")


def describe(candidate: dict, H, camera, players: list[dict], contact_model: dict | None) -> dict:
    """Add geometry features, the rule-based type, ambiguity notes and P(real) to one candidate."""
    candidate.update(contact_type.geometry_features(candidate, H, camera, players))
    candidate.update(contact_type.classify(candidate))
    candidate["notes"] = contact_type.ambiguity_notes(candidate)
    candidate["p"] = round(contact_probability(contact_model, candidate), 4)
    return candidate


def shot_contacts(shot_id: int, ball_model: str, contact_model: dict | None) -> list[dict]:
    """Every described contact candidate of a shot; candidates with no court sample within 1 s are dropped."""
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
    return described
