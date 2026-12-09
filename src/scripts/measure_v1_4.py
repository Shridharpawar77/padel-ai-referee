"""Version 1.1 against version 1.4 on one split's labelled rallies (session U): the track, the funnel, J's count.

For each version (1.1: data/derived and docs/outputs/v1_1/rallies; 1.4: data/v1_4/derived and docs/outputs/v1_4/rallies,
from src/scripts/ball_v1_4.py --build):
- coverage: per labelled rally, the share of its frames (label start to end) with a point in the final track;
- funnel: padel.evaluation.bounce_funnel's table, with src/scripts/bounce_funnel.py's reader, near and far apart;
- J's count (session J's item 3 rule, on every labelled rally of the split): labelled floor bounces with a floor tag
  "shown" within 5 frames, and floor tags shown inside the labelled rally with no labelled floor bounce within 5
  frames. The rows are built from the rally logs the way build_demo.py builds a clip's events.json rows
  (padel.viz.events_data.build_events, then padel.viz.tags.mark_tags). A label's half is the funnel's; a tag's is
  its court y.
Reads docs/labels/<split>/; writes only the JSON given. Run on eval only after the rule is final (it tunes nothing).

Usage:
    python src/scripts/measure_v1_4.py --split dev --out data/v1_4/measure_dev.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from bounce_funnel import shot_data_reader
from padel import paths
from padel.evaluation.bounce_funnel import bounce_stages, funnel_rows, funnel_table
from padel.events.in_out import NET_Y_M
from padel.events.shot_contacts import track_path
from padel.io.ball_tracks import read_track
from padel.io.derived import ball_model_name, set_derived_dir, video_fps
from padel.viz.events_data import build_events, parse_logs
from padel.viz.tags import mark_tags

REPO = paths.ROOT
TAG_FRAMES = 5           # session J: a tag within 5 frames of a labelled bounce shows it
VERSIONS = {"1.1": (REPO / "data" / "derived", paths.OUTPUTS / "v1_1" / "rallies"),
            "1.4": (REPO / "data" / "v1_4" / "derived", paths.OUTPUTS / "v1_4" / "rallies")}


def coverage(rally: dict) -> dict:
    """Frames of the labelled rally (start to end, inclusive) with a final-track point, and their share."""
    track = read_track(track_path(rally["shot_id"], ball_model_name()))
    inside = (track["frame"] >= rally["start_frame"]) & (track["frame"] <= rally["end_frame"])
    seen = int(np.sum(~np.isnan(track["xy"][inside, 0])))
    return {"with_point": seen, "frames": int(inside.sum()), "share": round(seen / int(inside.sum()), 3)}


def tag_rows(log_path: Path) -> list[dict]:
    """The rally log's display rows with their tags, as a clip's events.json has them (frames are source frames)."""
    events = build_events(parse_logs(json.loads(log_path.read_text())), 0, float(video_fps()), {})
    mark_tags(events["rows"])
    return events["rows"]


def shown_floor_tags(rows: list[dict], rally: dict) -> list[dict]:
    """The floor tags the page shows inside the labelled rally."""
    return [r for r in rows if r["event"] == "contact" and r["surface"] == "floor" and r.get("tag") == "shown"
            and rally["start_frame"] <= r["source_frame"] <= rally["end_frame"]]


def j_count(rally: dict, rows: list[dict], shot: dict) -> Counter:
    """J's counts for one rally, by half: labelled, shown (tagged within 5 frames), tags, tags unmatched."""
    out = Counter()
    floors = [c for c in rally["contacts"] if c["type"] == "floor"]
    tags = shown_floor_tags(rows, rally)
    for label in floors:
        half = bounce_stages(label, shot)["half"]
        out[f"labelled {half}"] += 1
        out[f"shown {half}"] += any(abs(t["source_frame"] - label["frame"]) <= TAG_FRAMES for t in tags)
    for tag in tags:
        half = "near" if tag["court_m"] and tag["court_m"][1] < NET_Y_M else "far"
        out[f"tags {half}"] += 1
        out[f"tags unmatched {half}"] += all(abs(tag["source_frame"] - c["frame"]) > TAG_FRAMES for c in floors)
    return out


def measure(split: str, version: str) -> dict:
    """One version's coverage, funnel and J's count on the split's finished labelled rallies."""
    derived, logs = VERSIONS[version]
    set_derived_dir(derived)
    rallies = [r for r in json.loads((paths.LABELS / split / "rallies.json").read_text())["rallies"]
               if r["end_frame"] is not None]
    shot_data = shot_data_reader()
    j_total, j_per_rally = Counter(), {}
    for rally in rallies:
        counts = j_count(rally, tag_rows(logs / f"shot_{rally['shot_id']:03d}.json"), shot_data(rally["shot_id"]))
        j_per_rally[rally["shot_id"]] = dict(counts)
        j_total.update(counts)
    return {"coverage": {r["shot_id"]: coverage(r) for r in rallies},
            "funnel": funnel_table(funnel_rows(rallies, shot_data)), "j_count": dict(j_total),
            "j_per_rally": j_per_rally}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--split", choices=["dev", "eval"], required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = {version: measure(args.split, version) for version in VERSIONS}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    for version, m in result.items():
        frames = sum(c["frames"] for c in m["coverage"].values())
        seen = sum(c["with_point"] for c in m["coverage"].values())
        print(f"version {version}: track points on {seen} of {frames} labelled rally frames; J's count {m['j_count']}")


if __name__ == "__main__":
    main()
