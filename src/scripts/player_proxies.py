"""Player tracking proxies per split, for the eval report (there are no player labels).

For every live shot (the dev-trained classifier's output) of a split, over
the frames inside its rally log's span: the share of frames with exactly two
players on each half (slots near_* and far_*), with four players at all, and
with fewer than four. A frame where the court constraint keeps two players
per half is necessary for a right answer, not proof of one: a ball kid in a
slot would pass. The ID switches seen in QA are copied from session A's
report (docs/overnight_report.md), the only frame-level look there was.

Writes docs/outputs/v1_0/players_proxy.json (small, committed, so score_eval.py can
read it in a clone without data/).

Usage:
    python src/scripts/player_proxies.py [--rallies data/derived/events/rallies]
                                         [--out docs/outputs/v1_0/players_proxy.json]
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from padel.io.derived import add_data_argument, derived_dir, load_players, set_data_dir
from padel.io.meta import make_meta
from padel.splits import split_for_frame

QA_ID_SWITCHES = ("session A's QA on 6-frame sheets of 4 clips (docs/overnight_report.md): shot 2, none; shot 20, "
                  "one (far left #3 becomes #5) and a 1-frame spurious id; shot 37, one (a player re-enters from "
                  "outside the court with a new id); shot 50, every track restarts at a missed dissolve (frame "
                  "15171) and one far player briefly takes the wrong slot")


def frame_counts(players_by_frame: dict[int, list[dict]], start: int, end: int) -> Counter:
    """Frames in [start, end) with two players per half, with four players, with fewer than four."""
    counts = Counter()
    for frame in range(start, end):
        slots = [p["slot"] for p in players_by_frame.get(frame, [])]
        near, far = sum(s.startswith("near") for s in slots), sum(s.startswith("far") for s in slots)
        counts.update(frames=1, two_per_half=int(near == 2 and far == 2), four=int(len(slots) == 4),
                      fewer_than_four=int(len(slots) < 4))
    return counts


def proxies(rallies_dir: Path) -> dict:
    """Per split: the counts over every rally log's span, and the shares."""
    per_split = {}
    for path in sorted(rallies_dir.glob("shot_*.json")):
        log = json.loads(path.read_text())
        split = split_for_frame(log["start_frame"])
        if split_for_frame(max(log["end_frame"] - 1, log["start_frame"])) != split:
            split = "straddle"
        counts = frame_counts(load_players(log["shot_id"]), log["start_frame"], log["end_frame"])
        per_split.setdefault(split, Counter()).update(counts, shots=1)
    return {split: {**dict(c), "share_two_per_half": round(c["two_per_half"] / c["frames"], 4),
                    "share_fewer_than_four": round(c["fewer_than_four"] / c["frames"], 4)}
            for split, c in per_split.items() if c["frames"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    add_data_argument(parser)
    parser.add_argument("--rallies", type=Path, help="rally logs (default <data>/derived/events/rallies)")
    parser.add_argument("--out", type=Path, default=Path("docs/outputs/v1_0/players_proxy.json"))
    args = parser.parse_args()
    set_data_dir(args.data)
    result = {"meta": make_meta(note="no player labels: proxies only"), "qa_id_switches": QA_ID_SWITCHES,
              "per_split": proxies(args.rallies or derived_dir() / "events" / "rallies")}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["per_split"], indent=1))


if __name__ == "__main__":
    main()
