"""QA: find frames inside shots where every player track ends and only new ids follow.

When the picture cuts to another moment of the same camera, ByteTrack loses
every track at once and starts new ids a frame or two later. Inside a shot
that pattern hints at a missed cut (LIMITATIONS.md: same-camera dissolves).
Uses the 4 kept players (data/derived/players/shot_<id>.jsonl), because
static people such as the umpire keep their track across a same-camera
cut. Prints the candidates and
writes them to data/qa/track_restarts.json. Look at each with
scripts/qa_frame_pairs.py before acting on it.

Usage:
    python scripts/qa_track_restarts.py
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLAYERS_DIR = REPO_ROOT / "data" / "derived" / "players"
MIN_IDS = 2                  # both sides of the restart must show at least 2 players
LOOKAHEAD_FRAMES = 3         # new tracks are confirmed a frame or two after a cut


def restarts(rows: list[dict]) -> list[dict]:
    """Frames where the ids before share nothing with the next non-empty frame's ids."""
    found = []
    for i in range(1, len(rows)):
        before = {p["track_id"] for p in rows[i - 1]["players"]}
        after_rows = [r for r in rows[i:i + LOOKAHEAD_FRAMES] if r["players"]]
        if len(before) < MIN_IDS or not after_rows:
            continue
        after = {p["track_id"] for p in after_rows[0]["players"]}
        if len(after) >= MIN_IDS and not before & after and all(t > max(before) for t in after):
            found.append({"frame": rows[i]["frame"], "ids_before": sorted(before), "ids_after": sorted(after)})
    return found


def main() -> None:
    results = {}
    for path in sorted(PLAYERS_DIR.glob("shot_*.jsonl")):
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        found = restarts(rows)
        if found:
            results[path.stem] = found
            print(path.stem, [f["frame"] for f in found])
    out = REPO_ROOT / "data" / "qa" / "track_restarts.json"
    out.write_text(json.dumps(results, indent=1) + "\n")


if __name__ == "__main__":
    main()
