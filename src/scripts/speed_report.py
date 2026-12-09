"""Collect every stage's measured speed into docs/results/speed.md (frames per second of source video).

Each stage's run.json records the frames it processed, the seconds it took
and the device. End-to-end speed adds up the per-frame times of the timed
stages (stages run one after another, one at a time, on one machine).
Stages that recorded no timing are listed as not measured, not guessed.

Usage:
    python src/scripts/speed_report.py
"""

from __future__ import annotations

import json
import platform
import subprocess
from pathlib import Path

from padel.io.derived import REPO_ROOT, derived_dir, events_dir

# (stage, run.json relative to data/derived, what is timed)
STAGES = (
    ("Players: RF-DETR Small + ByteTrack", "players/raw/run.json", "decode, detection, tracking"),
    ("Players: court filter, slots, RTMPose-m", "players/run.json", "pose for up to 4 players per frame"),
    ("Ball: WASB (tennis weights)", "ball/wasb_tennis/run.json", "decode, resize, model, peak search"),
    ("Ball track (Viterbi, gaps)", "events/ball_tracks/wasb_tennis/run.json", "top-3 peaks to one track"),
    ("Camera from homography", "events/camera/run.json", "one fit per 10-frame court sample"),
    ("Ball flight in 3D (session C3)", "events/flights/run.json",
     "two passes per shot: flights, joint contact fits, reflections, Viterbi again, gap filling; "
     "one process per shot on the CPU cores"),
    ("Contacts: candidates, features, types", "events/contacts/run.json", "per shot, from the track"),
    ("Rally logs and calls", "events/rallies_run.json", "rules engine, calls, validation, writing"),
)
NOT_TIMED = (("Shots: TransNetV2 + cut rule, pre-labels", "not recorded by session A"),
             ("Court homography fit", "not recorded per run; session A's report gives about 3 minutes for the "
                                      "50 candidate shots (25,652 frames), roughly 140 fps"))


def chip() -> str:
    """The machine's CPU name (sysctl on macOS)."""
    result = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
    return result.stdout.strip() or platform.processor()


def rows() -> list[dict]:
    """One row per timed stage that has a run.json."""
    found = []
    for stage, relative, timed in STAGES:
        path = derived_dir() / relative
        if path.exists():
            run = json.loads(path.read_text())
            found.append({"stage": stage, "device": run.get("device", "?"), "frames": run["frames"],
                          "seconds": run["seconds"], "fps": run["fps"], "timed": timed})
    return found


def markdown(found: list[dict]) -> str:
    """docs/results/speed.md."""
    seconds_per_frame = sum(1 / r["fps"] for r in found)
    lines = ["# Speed per stage", "", f"Machine: {chip()} (16 GB), macOS; MPS = Apple GPU through PyTorch. "
             "Frames are source frames at 29.97 fps; a stage at 29.97 fps or more keeps up with the video.", "",
             "| Stage | Device | Frames | Seconds | FPS | What is timed |", "| --- | --- | --- | --- | --- | --- |"]
    lines += [f"| {r['stage']} | {r['device']} | {r['frames']} | {r['seconds']} | {r['fps']} | {r['timed']} |" for r in found]
    lines += [f"| {stage} | | | | not measured | {why} |" for stage, why in NOT_TIMED]
    lines += ["", f"**End to end over the timed stages: {1 / seconds_per_frame:.1f} fps** "
              f"({1000 * seconds_per_frame:.0f} ms per frame), dominated by pose and player detection. "
              "Shot detection and the court fit are not included (not timed).", "",
              "How the speed changed session by session: docs/results/speed_history.md.", ""]
    return "\n".join(lines)


def main() -> None:
    out = REPO_ROOT / "docs" / "results" / "speed.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown(rows()))
    print(out.read_text())


if __name__ == "__main__":
    main()
