"""Calls versions 1.1 and 1.3 beside the frozen version 1.0 (sessions J and S): write and check their rally logs.

--write [VERSION]: every frozen rally log in docs/outputs/v1_0/rallies/ with VERSION's calls goes to its folder ("1.1",
         the default: padel.events.calls_v1_1, docs/outputs/v1_1/rallies/; "1.3": padel.events.calls_v1_3's point call,
         docs/outputs/v1_3/rallies/, which reads the contact candidates in data/derived/events/contacts/, read only).
         Nothing in docs/outputs/v1_0/ is touched.
--check: (1) the pipeline's rally builder with calls version "1.0", run again from the derived inputs in
         data/derived/ (read only, nothing written there), gives the frozen logs, apart from the fields that
         record when and with which commit a log was made; (2) with "1.1" it gives docs/outputs/v1_1/'s logs and (3)
         with "1.3" docs/outputs/v1_3/'s, same exceptions; (4) every field of docs/outputs/v1_1/'s logs but the
         calls equals the frozen log's; (5) every field of docs/outputs/v1_3/'s logs but the point's (the outcome
         and the double-bounce call that restates it) equals docs/outputs/v1_1/'s.

Usage:
    python src/scripts/calls_versions.py --write 1.3
    python src/scripts/calls_versions.py --check
"""

from __future__ import annotations

import argparse
import json

from padel import paths
from padel.events.calls_v1_3 import apply_calls
from padel.events.shot_contacts import load_calibration
from padel.events.write_rallies import build_one, pipeline_models
from padel.io.derived import ball_model_name, load_shots, set_data_dir
from padel.io.event_log import RallyLog

REPO = paths.ROOT
FROZEN = paths.OUTPUTS / "v1_0" / "rallies"
FOLDERS = {"1.0": FROZEN, "1.1": paths.OUTPUTS / "v1_1" / "rallies", "1.3": paths.OUTPUTS / "v1_3" / "rallies"}
CANDIDATES = REPO / "data" / "derived" / "events" / "contacts"
# Fields that record when or with which commit a log was made, not what it says.
RUN_FIELDS = ("created_utc", "code_commit", "code")


def without_run_fields(log: dict) -> dict:
    """The log as a dict without the meta fields that record when and with which commit it was made."""
    return {**log, "meta": {k: v for k, v in log["meta"].items() if k not in RUN_FIELDS}}


def without_calls(log: dict) -> dict:
    """The log as a dict without its calls: no outcome, and every event's calls emptied."""
    return {**log, "outcome": None, "events": [{**e, "calls": []} for e in log["events"]]}


def without_point(log: dict) -> dict:
    """The log as a dict without its point call: no outcome, and no double-bounce call (it restates the point)."""
    return {**log, "outcome": None,
            "events": [{**e, "calls": [c for c in e["calls"] if c["kind"] != "double_bounce"]} for e in log["events"]]}


def write(version: str) -> None:
    """The frozen logs with `version`'s calls, in that version's folder."""
    folder = FOLDERS[version]
    folder.mkdir(parents=True, exist_ok=True)
    for path in sorted(FROZEN.glob("shot_*.json")):
        candidates = json.loads((CANDIDATES / path.name).read_text())["contacts"] if version == "1.3" else None
        log = apply_calls(RallyLog.from_json(path.read_text()), version, candidates)
        assert not log.validate(), (path.name, log.validate())
        (folder / path.name).write_text(log.to_json())
    print(f"wrote {len(list(folder.glob('shot_*.json')))} logs to {folder}")


def check() -> None:
    """The five checks of the module docstring; prints one line per check and raises on a difference."""
    set_data_dir(REPO / "data")
    shots, ball_model, calibration = load_shots(), ball_model_name(), load_calibration()
    models = pipeline_models(ball_model)
    calibrated = "fitted on dev rallies" if calibration else "not calibrated (no reviewed labels yet)"
    paths = sorted(FROZEN.glob("shot_*.json"))
    for version, folder in FOLDERS.items():
        for path in paths:
            shot_id = int(path.stem.split("_")[1])
            rebuilt, _ = build_one(shot_id, shots[shot_id], ball_model, calibration, models, calibrated, version)
            want = json.loads((folder / path.name).read_text())
            got = json.loads(rebuilt.to_json())
            assert without_run_fields(got) == without_run_fields(want), f"{version} {path.name} differs"
        print(f"version {version}: the builder run again gives {folder.relative_to(REPO)}'s {len(paths)} logs")
    for path in paths:
        frozen, v11, v13 = (json.loads((FOLDERS[v] / path.name).read_text()) for v in ("1.0", "1.1", "1.3"))
        assert without_calls(frozen) == without_calls(v11), f"{path.name}: a field other than the calls differs"
        assert without_point(v11) == without_point(v13), f"{path.name}: a field other than the point's differs"
    print(f"docs/outputs/v1_1: every field but the calls equals the frozen log's, on all {len(paths)} rallies")
    print(f"docs/outputs/v1_3: every field but the point's equals docs/outputs/v1_1's, on all {len(paths)} rallies")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", nargs="?", const="1.1", choices=["1.1", "1.3"])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        write(args.write)
    if args.check:
        check()


if __name__ == "__main__":
    main()
