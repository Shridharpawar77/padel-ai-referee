"""The pipeline's proposals for the review page, gathered from the current outputs (data/review/proposals.json).

Per shot: span, split, pre-label. Per Part 2 pool shot with pipeline output:
the contact candidates (type, whether it came from the flight fit or C2's
rules, side, player slot, in/out leaning, notes),
the proposed rally span, cut flag and serve, the ball track, and the shot's
median homography (so the page can tell the court side of a clicked ball).
Per Part 3 frame: the tracked ball position, if any.
"""

from __future__ import annotations

import json

import numpy as np

from padel.evaluation.meta import code_commit
from padel.events.decision import default_threshold, load_events_config
from padel.events.rally_builder import in_out_for
from padel.events.shot_contacts import contacts_path, track_path
from padel.io.ball_tracks import read_track
from padel.io.derived import derived_dir, events_dir, load_court_samples, nearest_sample, shot_name
from padel.io.labels import utc_now
from padel.splits import split_for_span


def shot_rows(shots: dict[int, dict]) -> list[dict]:
    """Every shot with its split and pre-label (Part 1)."""
    prelabels = {p["shot_id"]: p for p in json.loads((derived_dir() / "shot_prelabels.json").read_text())["shots"]}
    return [{"shot_id": s["shot_id"], "start_frame": s["start_frame"], "end_frame": s["end_frame"],
             "split": split_for_span(s["start_frame"], s["end_frame"]),
             "prelabel": prelabels.get(s["shot_id"], {}).get("prelabel"),
             "p_live": prelabels.get(s["shot_id"], {}).get("p_live")} for s in shots.values()]


def contact_row(index: int, c: dict, court: tuple) -> dict:
    """One candidate as the page shows it; floor candidates get the in/out leaning (P(in) before calibration)."""
    side = c["side"] if c["side"] else ("near" if c["ground_m"][1] < 10.0 else "far")
    row = {"id": index, "frame": c["frame"], "ball_px": c["ball_px"], "type": c["type"], "side": side,
           "player_slot": c.get("player_slot"), "notes": c.get("notes", []), "p": c["p"], "p_in": None,
           "type_source": c.get("type_source", "rules")}
    H = nearest_sample(c["frame"], *court)
    if c["type"] == "floor" and H is not None:
        sigma = load_events_config()["position"]["ball_sigma_px"]
        row["p_in"] = round(in_out_for(c, H, sigma, 1.0, default_threshold()).p, 3)
    return row


def rally_proposal(shot_id: int) -> dict | None:
    """Start, end, flags and serve from the shot's rally log, or None without a log."""
    path = events_dir() / "rallies" / shot_name(shot_id, ".json")
    if not path.exists():
        return None
    log = json.loads(path.read_text())
    serve = next((e for e in log["events"] if e["type"] == "serve"), None)
    return {"start_frame": log["start_frame"], "end_frame": log["end_frame"],
            "starts_mid_rally": log["meta"]["starts_mid_rally"], "cut_before_end": log["meta"]["cut_before_end"],
            "serve": None if serve is None else {"frame": serve["frame"], "ball_px": serve["position_px"],
                                                 "player_slot": serve["player_slot"]},
            "winner_if_called": log["outcome"]["evidence"].get("winner_if_called") if log["outcome"] else None}


def track_points(shot_id: int, ball_model: str) -> list[list[float]]:
    """[frame, x, y] for every frame with a tracked ball (source px)."""
    track = read_track(track_path(shot_id, ball_model))
    keep = ~np.isnan(track["xy"][:, 0])
    return [[int(f), round(float(x), 1), round(float(y), 1)] for f, (x, y) in zip(track["frame"][keep], track["xy"][keep])]


def pool_shot(shot_id: int, ball_model: str) -> dict | None:
    """Everything the page needs for one Part 2 shot, or None if the pipeline has no output for it."""
    if not contacts_path(shot_id).exists():
        return None
    court = load_court_samples(shot_id)
    contacts = json.loads(contacts_path(shot_id).read_text())["contacts"]
    return {"contacts": [contact_row(i, c, court) for i, c in enumerate(contacts)],
            "rally": rally_proposal(shot_id), "track": track_points(shot_id, ball_model),
            "H": np.median(np.stack(court[1]), axis=0).round(9).tolist() if court[1] else None}


def part3_rows(plan: dict, ball_model: str) -> list[dict]:
    """Each Part 3 frame with the tracked ball position (or null)."""
    rows, tracks = [], {}
    for item in plan["part3_frames"]:
        shot_id = item["shot_id"]
        if shot_id not in tracks:
            tracks[shot_id] = {f: (x, y) for f, x, y in track_points(shot_id, ball_model)} \
                if track_path(shot_id, ball_model).exists() else {}
        rows.append({**item, "tracked_px": tracks[shot_id].get(item["frame"])})
    return rows


def build_proposals(plan: dict, shots: dict[int, dict], ball_model: str) -> dict:
    """data/review/proposals.json."""
    pool_ids = sorted({item["shot_id"] for item in plan["part2_order"]})
    return {"meta": {"proposals_commit": code_commit(), "created_utc": utc_now(), "ball_model": ball_model,
                     "note": "pipeline proposals for the review page; contact p is uncalibrated before the review"},
            "fps": [30000, 1001], "shots": shot_rows(shots),
            "pool": {str(s): pool_shot(s, ball_model) for s in pool_ids},
            "part3": part3_rows(plan, ball_model)}
