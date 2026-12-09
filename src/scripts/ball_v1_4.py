"""Version 1.4 beside the frozen versions (session U): TrackNetV3 fills the gaps in WASB's ball track.

Version 1.4 is the default pipeline (calls version 1.1) with one change, in the ball stage: the flight stage's
rebuilt track gets its gaps filled from TrackNetV3's peaks (padel.ball.gap_fill). Every stage after it runs as
it is. Measured after the freeze; it is not on the demo page or in the app.

--build: for the 19 scored shots (the 5 labelled dev rallies and the 14 scored eval rallies) or --shots, run the
         flight stage with --pipeline-version 1.4, the contact stage and the rally builder in --data (default
         data/v1_4), and write the rally logs to docs/outputs/v1_4/rallies/ (meta "pipeline_version": "1.4").
--check: the same three stages with the default (version 1.1) in --check-data (default data/scratch_u/default),
         then (1) every rally log equals docs/outputs/v1_1/rallies/'s, apart from the fields that record when and
         with which commit a log was made; (2) every version 1.4 log in docs/outputs/v1_4/rallies/ differs from
         docs/outputs/v1_1's only in what follows from the ball track: the events, the outcome, the rally's start and
         end, and the meta's serve fields; never the shot, the split, the models or the calibration.
A data folder's derived/ links, read only, to data/derived/'s shots, court, players, ball peaks, cameras and
C2's ball tracks; the stages write only its events/flights, flight_tracks, contacts and rallies.

Usage:
    python src/scripts/ball_v1_4.py --build [--shots 30 80]
    python src/scripts/ball_v1_4.py --check
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from padel import paths
from padel.ball import gap_fill
from padel.events.shot_contacts import load_calibration
from padel.events.write_rallies import build_one, pipeline_models
from padel.io.derived import ball_model_name, load_shots, set_data_dir, shot_name

REPO = paths.ROOT
DERIVED = REPO / "data" / "derived"
V1_1 = paths.OUTPUTS / "v1_1" / "rallies"
V1_4 = paths.OUTPUTS / "v1_4" / "rallies"
# The labelled dev rallies' shots and the scored eval rallies' shots (docs/labels/dev/ and
# docs/labels/eval/rallies.json).
SCORED_SHOTS = [7, 30, 34, 50, 80, 18, 19, 20, 39, 41, 43, 45, 60, 62, 63, 65, 67, 84, 86]
READ_ONLY = ["shots.json", "shot_prelabels.json", "court", "players", "ball", "events/camera", "events/ball_tracks"]
WRITTEN = ["events/flights", "events/flight_tracks", "events/contacts", "events/rallies"]
# Fields that record when or with which commit a log was made, not what it says (src/scripts/calls_versions.py's).
RUN_FIELDS = ("created_utc", "code_commit", "code")
# What a different ball track can change in a rally log (the rally's id is its start frame; the meta's serve
# fields come from the contacts); everything else (the shot, the split, the models, the calibration) must equal
# version 1.1's.
TRACK_FIELDS = ("events", "outcome", "start_frame", "end_frame", "start_s", "end_s", "rally_id")
TRACK_META = ("starts_mid_rally", "cut_before_end", "serve", "not_serve_reasons")


def make_data_folder(folder: Path) -> None:
    """folder/derived with links to data/derived's read-only inputs and real folders for the stages' outputs."""
    derived = folder / "derived"
    for name in WRITTEN:
        (derived / name).mkdir(parents=True, exist_ok=True)
    for name in READ_ONLY:
        if not (derived / name).is_symlink():
            os.symlink(DERIVED / name, derived / name)


def run_stages(folder: Path, shots: list[int], pipeline_version: str) -> None:
    """The flight stage (with pipeline_version) and the contact stage on shots, in folder."""
    ids = [str(s) for s in shots]
    subprocess.run([sys.executable, str(paths.SCRIPTS / "fit_flights.py"), "--data", str(folder), "--shots", *ids,
                    "--pipeline-version", pipeline_version], check=True)
    subprocess.run([sys.executable, str(paths.SCRIPTS / "detect_contacts.py"), "--data", str(folder),
                    "--shots", *ids], check=True)


def rally_logs(folder: Path, shots: list[int]) -> dict[int, dict]:
    """Each shot's rally log (calls version 1.1) built from folder's stages, as a dict; nothing written."""
    set_data_dir(folder)
    all_shots, ball_model, calibration = load_shots(), ball_model_name(), load_calibration()
    models = pipeline_models(ball_model)
    calibrated = "fitted on dev rallies" if calibration else "not calibrated (no reviewed labels yet)"
    logs = {}
    for shot_id in shots:
        log, _ = build_one(shot_id, all_shots[shot_id], ball_model, calibration, models, calibrated)
        assert not log.validate(), (shot_id, log.validate())
        logs[shot_id] = json.loads(log.to_json())
    return logs


def without(log: dict, fields: tuple = (), meta_fields: tuple = ()) -> dict:
    """The log as a dict without the given top-level fields, its meta's run fields and the given meta fields."""
    return {**{k: v for k, v in log.items() if k not in fields},
            "meta": {k: v for k, v in log["meta"].items() if k not in RUN_FIELDS + meta_fields}}


def build(folder: Path, shots: list[int]) -> None:
    """Version 1.4's rally logs for shots, in docs/outputs/v1_4/rallies/."""
    make_data_folder(folder)
    run_stages(folder, shots, gap_fill.FILL_VERSION)
    V1_4.mkdir(parents=True, exist_ok=True)
    for shot_id, log in rally_logs(folder, shots).items():
        log["meta"]["pipeline_version"] = gap_fill.FILL_VERSION
        (V1_4 / shot_name(shot_id, ".json")).write_text(json.dumps(log, indent=1) + "\n")
    print(f"wrote {len(shots)} version 1.4 logs to {V1_4.relative_to(REPO)}")


def check(folder: Path, shots: list[int]) -> None:
    """The two checks of the module docstring; raises on a difference."""
    make_data_folder(folder)
    run_stages(folder, shots, gap_fill.DEFAULT_PIPELINE_VERSION)
    for shot_id, log in rally_logs(folder, shots).items():
        want = json.loads((V1_1 / shot_name(shot_id, ".json")).read_text())
        assert without(log) == without(want), f"shot {shot_id}: the default rerun differs from version 1.1"
    print(f"default: the stages run again give docs/outputs/v1_1's logs on all {len(shots)} shots")
    for path in sorted(V1_4.glob("shot_*.json")):
        v14 = json.loads(path.read_text())
        v14["meta"].pop("pipeline_version")
        v11 = json.loads((V1_1 / path.name).read_text())
        assert without(v14, TRACK_FIELDS, TRACK_META) == without(v11, TRACK_FIELDS, TRACK_META), \
            f"{path.name}: a field the ball track cannot change differs"
    print(f"version 1.4: {len(list(V1_4.glob('shot_*.json')))} logs differ from version 1.1's only in "
          "what follows from the ball track")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--shots", type=int, nargs="*", default=SCORED_SHOTS)
    parser.add_argument("--data", type=Path, default=REPO / "data" / "v1_4")
    parser.add_argument("--check-data", type=Path, default=REPO / "data" / "scratch_u" / "default")
    args = parser.parse_args()
    if args.build:
        build(args.data, args.shots)
    if args.check:
        check(args.check_data, args.shots)


if __name__ == "__main__":
    main()
