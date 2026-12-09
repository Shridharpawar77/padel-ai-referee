"""Write one validated rally log per live shot to data/derived/events/rallies/shot_NNN.json.

Inputs per shot: the contacts file (src/scripts/detect_contacts.py), the ball
track, players, court and camera samples. Settings: src/configs/events.yaml,
plus src/configs/calibration.yaml once the review has been fitted (sigma
multiplier). Every log's meta names the code commit, the models and their
weight hashes, the calibration state and the split.
"""

from __future__ import annotations

import json
import time

from padel.events.calls_v1_3 import DEFAULT_CALLS_VERSION, apply_calls
from padel.events.decision import default_threshold, load_events_config
from padel.events.hits_v1_2 import PIPELINE_VERSION, contacts_for
from padel.events.rally_builder import build_rally_log
from padel.evaluation.meta import output_meta
from padel.io.ball_tracks import read_track
from padel.io.derived import (derived_dir, events_dir, load_cameras, load_court_samples, load_players, load_shots,
                              shot_name, video_fps)
from padel.events.shot_contacts import contacts_path, track_path
from padel.splits import split_for_span

# Where each upstream stage records the models it ran (name, version, weights SHA-256).
MODEL_RECORDS = ("shots.json", "shot_prelabels.json", "players/raw/run.json", "players/run.json")


def pipeline_models(ball_model: str) -> list[dict]:
    """Every model behind a rally log, from the upstream files' meta blocks (missing files are skipped)."""
    models = []
    for name in (*MODEL_RECORDS, f"ball/{ball_model}/run.json"):
        path = derived_dir() / name
        if path.exists():
            models += json.loads(path.read_text())["meta"].get("models", [])
    return models


def sigma_px(calibration: dict) -> float:
    """Ball pixel sigma for position calls: the configured 4 px times the dev-fitted multiplier (1.0 before)."""
    position = load_events_config()["position"]
    return position["ball_sigma_px"] * calibration.get("sigma_multiplier", position["sigma_multiplier"])


def shot_context(shot_id: int, calibration: dict) -> dict:
    """Everything build_rally_log needs about one shot besides its contacts and track."""
    return {"fps": video_fps(), "players": load_players(shot_id), "court": load_court_samples(shot_id),
            "cameras": load_cameras(shot_id), "serve_cfg": load_events_config()["serve"],
            "sigma_px": sigma_px(calibration), "threshold": default_threshold(),
            "sigma_multiplier": calibration.get("sigma_multiplier", 1.0)}


def remove_stale_logs(out_dir, written: list[int]) -> None:
    """Delete rally logs of shots not written in this run (for example shots the classifier now calls
    not live), so the scorer never reads an old log."""
    keep = {shot_name(shot_id, ".json") for shot_id in written}
    for path in out_dir.glob("shot_*.json"):
        if path.name not in keep:
            path.unlink()


def build_one(shot_id: int, shot: dict, ball_model: str, calibration: dict, models: list[dict], calibrated: str,
              calls_version: str = DEFAULT_CALLS_VERSION, pipeline_version: str = PIPELINE_VERSION) -> tuple:
    """(one shot's rally log, the track's frame count), with its calls as calls_version makes them
    (session J: "1.0" is the frozen pipeline's calls, "1.1" padel.events.calls_v1_1's; session S: "1.3"
    padel.events.calls_v1_3's point call, which reads the contact candidates' paths) and its contacts as
    pipeline_version types them (session L: "1.1" as the type stage wrote them, "1.2" padel.events.hits_v1_2's;
    only a 1.2 log's meta says so). Writes nothing."""
    contacts = json.loads(contacts_path(shot_id).read_text())["contacts"]
    track = read_track(track_path(shot_id, ball_model))
    meta = output_meta(models=models, ball_model=ball_model, calibration=calibrated)
    ctx = shot_context(shot_id, calibration)
    contacts = contacts_for(pipeline_version, contacts, ctx["players"], ctx["cameras"])
    log = build_rally_log(shot, contacts, track, ctx, meta)
    log.meta["split"] = split_for_span(log.start_frame, log.end_frame)
    if pipeline_version != "1.1":
        log.meta["pipeline_version"] = pipeline_version
    return apply_calls(log, calls_version, contacts), len(track["frame"])


def write_all(shot_ids: list[int], ball_model: str, calibration: dict, remove_stale: bool = True) -> dict:
    """Build, validate and write every shot's rally log; returns the run summary (speed, counts).

    remove_stale deletes the logs of shots not in shot_ids; turn it off when
    rewriting only some shots."""
    out_dir = events_dir() / "rallies"
    out_dir.mkdir(parents=True, exist_ok=True)
    shots, models = load_shots(), pipeline_models(ball_model)
    calibrated = "fitted on dev rallies" if calibration else "not calibrated (no reviewed labels yet)"
    started, frames, written = time.perf_counter(), 0, []
    for shot_id in shot_ids:
        if not contacts_path(shot_id).exists():
            continue
        log, n_frames = build_one(shot_id, shots[shot_id], ball_model, calibration, models, calibrated)
        frames += n_frames
        problems = log.validate()
        if problems:
            raise ValueError(f"shot {shot_id}: invalid rally log: {problems}")
        (out_dir / shot_name(shot_id, ".json")).write_text(log.to_json())
        written.append(shot_id)
    if remove_stale:
        remove_stale_logs(out_dir, written)
    seconds = time.perf_counter() - started
    run = {"meta": output_meta(), "device": "cpu", "frames": frames, "seconds": round(seconds, 2),
           "fps": round(frames / seconds, 1) if seconds else None, "rally_logs": len(written)}
    (out_dir.parent / "rallies_run.json").write_text(json.dumps(run, indent=1) + "\n")
    return run
