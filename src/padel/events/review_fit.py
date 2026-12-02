"""Fit the calibration from reviewed DEV rallies only (used by scripts/after_review.py).

Two fits, each refused when the dev labels cannot support it:
- the contact model (padel.events.contact_model): which candidates are real
  contacts, from candidates inside labelled dev rallies matched to labelled
  contacts;
- the position sigma multiplier (padel.events.calibration): from predicted
  floor contacts matched to labelled floor contacts marked in or out.
Nothing here opens labels/eval/: callers pass the dev rallies in.
"""

from __future__ import annotations

import json

from padel.evaluation.events import CONTACT_TOLERANCE_FRAMES, match_contacts
from padel.events.calibration import fit_sigma_multiplier
from padel.events.contact_model import MIN_PER_CLASS, match_to_labels, train_contact_model
from padel.events.in_out import COURT_RECT, court_sigma
from padel.events.rally_builder import landing_sigma_m
from padel.events.shot_contacts import contacts_path
from padel.io.derived import load_court_samples, nearest_sample
from padel.splits import split_for_frame


def candidates_in(rally: dict) -> list[dict]:
    """The rally's shot's contact candidates within its labelled span (plus the scorer's tolerance)."""
    path = contacts_path(rally["shot_id"])
    if not path.exists():
        return []
    low, high = rally["start_frame"] - CONTACT_TOLERANCE_FRAMES, rally["end_frame"] + CONTACT_TOLERANCE_FRAMES
    return [c for c in json.loads(path.read_text())["contacts"] if low <= c["frame"] < high]


def dev_only(rallies: list[dict]) -> list[dict]:
    """Finished rallies whose frames are all dev; anything else is refused loudly."""
    for rally in rallies:
        if split_for_frame(rally["start_frame"]) != "dev" or rally.get("split") != "dev":
            raise ValueError(f"rally {rally['rally_id']} is not dev; calibration uses dev rallies only")
    return [r for r in rallies if r["end_frame"] is not None]


def fit_contact_model(dev_rallies: list[dict]) -> tuple[dict | None, str]:
    """(model, note): the learned contact step from dev candidates, or None with the reason."""
    candidates, real = [], []
    for rally in dev_only(dev_rallies):
        inside = candidates_in(rally)
        candidates += inside
        real += match_to_labels(inside, [c["frame"] for c in rally["contacts"]])
    try:
        model = train_contact_model(candidates, real)
    except ValueError as problem:          # too few real or false candidates to learn from
        return None, f"not fitted: {problem}"
    return model, f"fitted on {len(candidates)} dev candidates ({sum(real)} real)"


def matched_floor_bounces(rally: dict) -> list[tuple[dict, dict]]:
    """(predicted floor candidate, labelled floor contact with in or out) pairs in one rally."""
    floors = [c for c in candidates_in(rally) if c["type"] == "floor"]
    labelled = [c for c in rally["contacts"] if c["type"] == "floor" and c.get("in_out") in ("in", "out")]
    pairs = match_contacts([c["frame"] for c in labelled], [c["frame"] for c in floors])
    return [(floors[j], labelled[i]) for i, j in pairs]


def call_point_and_sigma(c: dict, H, base_sigma_px: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The court point and sigma (m) the in/out call of a floor candidate uses before the multiplier:
    the flight's landing point where used (padel.events.rally_builder.in_out_for), else the homography's."""
    if c.get("landing_m") is not None:
        return tuple(c["landing_m"]), landing_sigma_m(c, H, 1.0)
    return tuple(c["ground_m"]), court_sigma(H, tuple(c["ball_px"]), base_sigma_px)


def fit_sigma(dev_rallies: list[dict], base_sigma_px: float) -> tuple[float | None, str]:
    """(multiplier, note) by log loss on dev in/out labels, or None when there are too few of either answer."""
    frames, points, sigmas, inside = [], [], [], []
    for rally in dev_only(dev_rallies):
        court_frames, homographies = load_court_samples(rally["shot_id"])
        for predicted, label in matched_floor_bounces(rally):
            H = nearest_sample(predicted["frame"], court_frames, homographies)
            frames.append(predicted["frame"])
            point, sigma = call_point_and_sigma(predicted, H, base_sigma_px)
            points.append(point)
            sigmas.append(sigma)
            inside.append(label["in_out"] == "in")
    outs = len(inside) - sum(inside)
    if min(sum(inside), outs) < MIN_PER_CLASS:
        return None, f"not fitted: {sum(inside)} in and {outs} out matched dev bounces (need {MIN_PER_CLASS} of each)"
    k = fit_sigma_multiplier(frames, points, sigmas, [COURT_RECT] * len(points), inside)
    return k, f"fitted on {len(inside)} dev bounces ({outs} out)"
