"""Add another match's demo clips (src/scripts/run_video.py's demo stage) to the page in src/demo/.

Copies each clip's data folder and video from <from>/data and <from>/media
into src/demo/, and adds the clips to src/demo/data/clips.json before the Rotterdam
dev clips (a clip with the same id is replaced), keeping at most
--max-clips of them (longest first, as the clip rule ranks them). Their choice rule and inputs go under
"other_matches" in clips.json's meta.

Usage:
    python src/scripts/add_demo_clips.py --from data/runs/kuwait_2026/demo [--max-clips 3]
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from padel.io.labels import save_json_atomic

DEMO = Path("src/demo")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--from", dest="source", type=Path, required=True)
    parser.add_argument("--max-clips", type=int, default=3)
    args = parser.parse_args()
    theirs = json.loads((args.source / "data" / "clips.json").read_text())
    ours = json.loads((DEMO / "data" / "clips.json").read_text())
    added = theirs["clips"][:args.max_clips]
    for clip in added:
        shutil.copytree(args.source / "data" / clip["id"], DEMO / "data" / clip["id"], dirs_exist_ok=True)
        shutil.copy2(args.source / clip["video"], DEMO / clip["video"])
    ids = {clip["id"] for clip in added}
    kept = [c for c in ours["clips"] if c["id"] not in ids]
    # Footage never tuned on comes first: insert before the first dev clip.
    at = next((i for i, c in enumerate(kept) if c["split"] == "dev"), len(kept))
    ours["clips"] = kept[:at] + added + kept[at:]
    ours["meta"].setdefault("other_matches", {})[str(args.source)] = {"rule": theirs["meta"]["rule"],
                                                                     "chosen": theirs["meta"]["chosen"],
                                                                     "added_to_page": sorted(ids)}
    save_json_atomic(DEMO / "data" / "clips.json", ours)
    print("added:", sorted(ids))


if __name__ == "__main__":
    main()
