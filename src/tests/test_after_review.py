"""src/scripts/after_review.py end to end, on a synthetic clip with synthetic reviewed labels in a temporary folder.

The synthetic world: 8 dev shots (6 live, 2 replay) and 1 eval shot, CLIP-like
features that separate them, a court homography from the synthetic camera,
and for the live shots a ball that zig-zags (a sharp reversal every 20
frames). One live shot also has a flights file with a good floor fit at
every reversal, so the flight-based contacts and in/out calls run too. The
dev labels mark every other reversal as a real contact: a floor bounce on
two shots, and on two others, whose ball turns 4 m deeper, a glass contact
the rules do not call glass, so the learned type step has something to learn.
docs/labels/eval/rallies.json is deliberately not JSON: if the script ever
opened it, the test would fail.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import yaml

from conftest import broadcast_camera, image_to_court_of
from padel import paths
from padel.io.ball_tracks import write_track
from padel.io.event_log import RallyLog

REPO_ROOT = paths.ROOT
SHOT_FRAMES = 300
LIVE, REPLAY, EVAL_SHOT = (0, 1, 2, 3, 4, 5), (6, 7), 8
REVERSAL_EVERY = 20
GLASS_SHOTS = LIVE[2:4]          # labelled as glass contacts, with the ball turning DEEPER_M further away
DEEPER_M = 4.0


def shot_span(shot_id: int) -> tuple[int, int]:
    """Dev shots sit in block 0 (frames below 3596); the eval shot in block 1."""
    start = 4000 if shot_id == EVAL_SHOT else shot_id * SHOT_FRAMES
    return start, start + SHOT_FRAMES


def zigzag(start: int, end: int, deeper_m: float = 0.0) -> list[dict]:
    """Track rows: the ball runs between two court points, reversing every REVERSAL_EVERY frames."""
    camera, rows = broadcast_camera(), []
    for frame in range(start, end):
        phase = ((frame - start) % (2 * REVERSAL_EVERY)) / REVERSAL_EVERY
        t = phase if phase <= 1 else 2 - phase
        point = np.array([[2.0 + 6.0 * t, 6.0 + (8.0 + deeper_m) * t, 1.0]])
        x, y = camera.project(point)[0]
        rows.append({"frame": frame, "visible": 1, "x": round(float(x), 2), "y": round(float(y), 2),
                     "score": 0.9, "source": "detected"})
    return rows


def write_world(root: Path) -> None:
    """derived/ and docs/labels/ for the synthetic clip."""
    derived, rng = root / "derived", np.random.default_rng(0)
    ids = [*LIVE, *REPLAY, EVAL_SHOT]
    shots = [{"shot_id": s, "start_frame": shot_span(s)[0], "end_frame": shot_span(s)[1]} for s in ids]
    (derived / "court").mkdir(parents=True)
    (derived / "shots.json").write_text(json.dumps({"meta": {"models": []}, "fps": "30000/1001", "video": "data/raw/none.mp4",
                                                       "shots": shots}))
    prelabels = [{"shot_id": s, "prelabel": "replay" if s in REPLAY else "live", "p_live": 0.1 if s in REPLAY else 0.9}
                 for s in ids]
    (derived / "shot_prelabels.json").write_text(json.dumps({"meta": {}, "shots": prelabels}))
    clip = np.array([[1.0, 0.0] if s in REPLAY else [0.0, 1.0] for s in ids]) + rng.normal(0, 0.05, (len(ids), 2))
    np.savez(derived / "shot_features.npz", shot_id=np.array(ids), clip=clip, motion=np.ones(len(ids)))
    H = image_to_court_of(broadcast_camera()).tolist()
    for s in (*LIVE, EVAL_SHOT):
        start, end = shot_span(s)
        samples = [{"frame": f, "H": H, "ok": True} for f in range(start, end, 10)]
        (derived / "court" / f"shot_{s:03d}.json").write_text(json.dumps({"samples": samples}))
        write_track(derived / "events" / "ball_tracks" / "wasb_tennis" / f"shot_{s:03d}.csv",
                    zigzag(start, end, DEEPER_M if s in GLASS_SHOTS else 0.0))
    write_flights(derived, LIVE[0])


def write_flights(derived: Path, shot_id: int) -> None:
    """A flights file (src/scripts/fit_flights.py's format) with a good floor fit at every reversal of one shot."""
    start, end = shot_span(shot_id)
    contacts = [{"candidate_frame": f, "found_by": "c2_candidates", "kind": "floor", "type_by_fit": "floor",
                 "good": True, "pixels_good": True, "weight": 0.97, "weights": {"floor": 0.97},
                 "tau_frame": f + 0.3, "point_m": [5.0, 10.0, 0.0], "point_sigma_m": [0.05, 0.1, 0.0],
                 "point_cov_xy": [[0.0025, 0.0], [0.0, 0.01]], "speed_in_mps": 10.0, "speed_out_mps": 8.0,
                 "types": {"floor": {"score": 40.0}}}
                for f in range(start + REVERSAL_EVERY, end, REVERSAL_EVERY)]
    (derived / "events" / "flights").mkdir(parents=True, exist_ok=True)
    (derived / "events" / "flights" / f"shot_{shot_id:03d}.json").write_text(
        json.dumps({"shot_id": shot_id, "contacts": contacts, "reflections": [], "segments": []}))


def write_labels(root: Path) -> None:
    """Dev shot labels for every dev shot (and one eval entry), dev rallies for 4 live shots, a poisoned eval file."""
    labels = root / "labels"
    (labels / "dev").mkdir(parents=True)
    (labels / "eval").mkdir()
    (labels / "eval" / "rallies.json").write_text("this is not JSON: after_review must never open it")
    entries = [{"shot_id": s, "start_frame": shot_span(s)[0], "end_frame": shot_span(s)[1],
                "split": "eval" if s == EVAL_SHOT else "dev", "class": "replay" if s in REPLAY else "live",
                "missed_cuts": 0, "false_cut": False, "prelabel": None} for s in (*LIVE, *REPLAY, EVAL_SHOT)]
    (labels / "shots_rotterdam.json").write_text(json.dumps({"meta": {"video": "x"}, "shots": entries}))
    rallies = []
    for s in LIVE[:4]:
        start, end = shot_span(s)
        frames = list(range(start + REVERSAL_EVERY, end - 10, 2 * REVERSAL_EVERY))     # every other reversal
        kind = "glass" if s in GLASS_SHOTS else "floor"
        contacts = [{"frame": f, "type": kind, "x": 900.0, "y": 600.0, "side": "near"} for f in frames]
        if kind == "floor":
            contacts = [dict(c, in_out="in") for c in contacts]
        rallies.append({"rally_id": f"r{start + 10:06d}", "shot_id": s, "start_frame": start + 10, "end_frame": end - 5,
                        "starts_mid_rally": True, "cut_before_end": True, "split": "dev", "contacts": contacts,
                        "serve": None, "point_won_by": "unclear", "end_reason": "unclear"})
    (labels / "dev" / "rallies.json").write_text(json.dumps({"meta": {"video": "x"}, "rallies": rallies}))


def test_after_review_runs_end_to_end_on_dev_only(tmp_path):
    write_world(tmp_path)
    write_labels(tmp_path)
    result = subprocess.run(
        [sys.executable, str(paths.SCRIPTS / "after_review.py"), "--labels-dir", str(tmp_path / "labels"),
         "--derived", str(tmp_path / "derived"), "--calibration", str(tmp_path / "calibration.yaml"),
         "--results", str(tmp_path / "results")], capture_output=True, text=True, cwd=REPO_ROOT)
    assert result.returncode == 0, result.stderr[-3000:]

    calibration = yaml.safe_load((tmp_path / "calibration.yaml").read_text())
    assert "contact_model" in calibration, calibration["contact_model_note"]
    assert "sigma_multiplier" not in calibration          # no "out" bounces in the labels: not fitted, and says so
    assert calibration["sigma_multiplier_note"].startswith("not fitted")

    classified = json.loads((tmp_path / "derived" / "shots_classified_dev.json").read_text())["shots"]
    assert {r["shot_id"] for r in classified if r["live"]} >= set(LIVE)
    assert not any(r["in_training"] for r in classified if r["shot_id"] == EVAL_SHOT)

    logs = [RallyLog.from_json(p.read_text()) for p in sorted((tmp_path / "derived" / "events" / "rallies").glob("*.json"))]
    assert {log.shot_id for log in logs} == {*LIVE, EVAL_SHOT}
    assert all(log.validate() == [] and log.meta["calibration"] == "fitted on dev rallies" for log in logs)
    assert any(e.p != 0.5 for log in logs for e in log.contacts())     # the learned step changed the probabilities
    flight_calls = [e.call("in_out") for log in logs if log.shot_id == LIVE[0] for e in log.contacts() if e.call("in_out")]
    assert flight_calls and all(c.evidence["point_source"] == "flight" for c in flight_calls)

    type_model = calibration["type_model"]            # the learned type step, decided by leave-one-rally-out
    assert type_model["cv"]["rallies"] == 4 and type_model["cv"]["label_counts"] == {"floor": 14, "glass": 14}
    assert type_model["used"], calibration["type_model_note"]
    assert type_model["cv"]["learned"]["macro_f1"] >= type_model["cv"]["rules"]["macro_f1"] + 0.05
    glass_logs = [log for log in logs if log.shot_id in GLASS_SHOTS]
    assert any(e.surface == "glass" for log in glass_logs for e in log.contacts())

    scores = json.loads((tmp_path / "results" / "eval_dev.json").read_text())
    assert scores["rallies"]["labelled_rallies"] == 4 and scores["contacts"]["labelled"] > 0
    assert scores["report"]["label_counts"]["bounces"] == {"floor": 14, "glass": 14, "mesh": 0, "net": 0}
    assert scores["report"]["bounces"]["detection"]["recall"]["ci95"] is not None
    assert scores["shots"]["shots"] == 8 and scores["shots"]["note"].startswith("in-sample")
    assert (tmp_path / "results" / "eval_dev.md").exists()
    assert not (tmp_path / "results" / "eval_eval.json").exists()        # eval is never scored here
