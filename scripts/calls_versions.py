"""Calls version 1.1 beside the frozen version 1.0 (session J): write and check results_v1_1/rallies/.

--write: every frozen rally log in results/rallies/ with version 1.1's calls (padel.events.calls_v1_1)
         goes to results_v1_1/rallies/ (nothing in results/ is touched).
--check: (1) the pipeline's rally builder with CALLS_VERSION "1.0", run again from the derived inputs in
         data/derived/ (read only, nothing written there), gives the frozen logs, apart from the fields that
         record when and with which commit a log was made; (2) with "1.1" it gives results_v1_1/'s logs, same
         exceptions; (3) every field of results_v1_1/'s logs but the calls equals the frozen log's.

Usage:
    python scripts/calls_versions.py --write
    python scripts/calls_versions.py --check
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from padel.events.calls_v1_1 import apply_calls_version
from padel.events.shot_contacts import load_calibration
from padel.events.write_rallies import build_one, pipeline_models
from padel.io.derived import ball_model_name, load_shots, set_data_dir
from padel.io.event_log import RallyLog

REPO = Path(__file__).resolve().parents[1]
FROZEN = REPO / "results" / "rallies"
V1_1 = REPO / "results_v1_1" / "rallies"
# Fields that record when or with which commit a log was made, not what it says.
RUN_FIELDS = ("created_utc", "code_commit", "code")


def without_run_fields(log: dict) -> dict:
    """The log as a dict without the meta fields that record when and with which commit it was made."""
    return {**log, "meta": {k: v for k, v in log["meta"].items() if k not in RUN_FIELDS}}


def without_calls(log: dict) -> dict:
    """The log as a dict without its calls: no outcome, and every event's calls emptied."""
    return {**log, "outcome": None, "events": [{**e, "calls": []} for e in log["events"]]}


def write() -> None:
    """results_v1_1/rallies/: the frozen logs with version 1.1's calls."""
    V1_1.mkdir(parents=True, exist_ok=True)
    for path in sorted(FROZEN.glob("shot_*.json")):
        log = apply_calls_version(RallyLog.from_json(path.read_text()), "1.1")
        assert not log.validate(), (path.name, log.validate())
        (V1_1 / path.name).write_text(log.to_json())
    print(f"wrote {len(list(V1_1.glob('shot_*.json')))} logs to {V1_1}")


def check() -> None:
    """The three checks of the module docstring; prints one line per check and raises on a difference."""
    set_data_dir(REPO / "data")
    shots, ball_model, calibration = load_shots(), ball_model_name(), load_calibration()
    models = pipeline_models(ball_model)
    calibrated = "fitted on dev rallies" if calibration else "not calibrated (no reviewed labels yet)"
    paths = sorted(FROZEN.glob("shot_*.json"))
    for version, folder in (("1.0", FROZEN), ("1.1", V1_1)):
        for path in paths:
            shot_id = int(path.stem.split("_")[1])
            rebuilt, _ = build_one(shot_id, shots[shot_id], ball_model, calibration, models, calibrated, version)
            want = json.loads((folder / path.name).read_text())
            got = json.loads(rebuilt.to_json())
            assert without_run_fields(got) == without_run_fields(want), f"{version} {path.name} differs"
        print(f"version {version}: the builder run again gives {folder.relative_to(REPO)}'s {len(paths)} logs")
    for path in paths:
        frozen, revised = (json.loads((folder / path.name).read_text()) for folder in (FROZEN, V1_1))
        assert without_calls(frozen) == without_calls(revised), f"{path.name}: a field other than the calls differs"
    print(f"results_v1_1: every field but the calls equals the frozen log's, on all {len(paths)} rallies")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        write()
    if args.check:
        check()


if __name__ == "__main__":
    main()
