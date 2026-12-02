"""Build the demo page's data: choose the clips, and write demo/data/clips.json.

Reads the pipeline's outputs under --data (default: this repo's data/) and
never writes there. Writes only inside demo/.

Usage:
    python scripts/build_demo.py [--data /path/to/data]
"""

from __future__ import annotations

import argparse
from pathlib import Path

from padel.io.derived import candidate_live_shot_ids, set_derived_dir, shots_file, video_fps
from padel.io.labels import save_json_atomic
from padel.io.meta import make_meta
from padel.viz.clips import RULE_TEXT, choose_clips, eligible_shots, read_court_verdicts

REPO = Path(__file__).resolve().parents[1]
DEMO = REPO / "demo"
SOURCE_SIZE_PX = (1920, 1080)       # overlay coordinates stay in source pixels (CLAUDE.md)
CLIP_SIZE_PX = (1280, 720)          # the cut clips' size


def clip_entry(shot: dict, rank: int, fps) -> dict:
    """One clips.json entry: what the page needs to play a clip and line up its overlay."""
    clip_id = f"shot_{shot['shot_id']:03d}"
    return {
        "id": clip_id,
        "title": f"Rally {rank} · shot {shot['shot_id']:03d} ({shot['split']}, {shot['seconds']:.1f} s)",
        "video": f"media/{clip_id}.mp4",
        "fps": float(fps),
        "fps_fraction": f"{fps.numerator}/{fps.denominator}",
        "width": SOURCE_SIZE_PX[0],
        "height": SOURCE_SIZE_PX[1],
        "video_width": CLIP_SIZE_PX[0],
        "video_height": CLIP_SIZE_PX[1],
        "source_start_frame": shot["start_frame"],
        "n_frames": shot["end_frame"] - shot["start_frame"],
        "shot_id": shot["shot_id"],
        "split": shot["split"],
        "synthetic": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=REPO / "data", help="the pipeline's data folder (read only)")
    args = parser.parse_args()
    set_derived_dir(args.data / "derived")

    fps = video_fps()
    verdicts = read_court_verdicts(args.data / "derived" / "court" / "summary.csv")
    eligible = eligible_shots(shots_file()["shots"], set(candidate_live_shot_ids()), verdicts, fps)
    main_clips, spares = choose_clips(eligible)
    clips = [clip_entry(shot, rank, fps) for rank, shot in enumerate(main_clips, start=1)]
    meta = make_meta(rule=RULE_TEXT, chosen=main_clips, spares=spares, eligible_count=len(eligible))
    save_json_atomic(DEMO / "data" / "clips.json", {"meta": meta, "clips": clips})
    print("clips:", [c["id"] for c in clips], "spares:", [s["shot_id"] for s in spares])


if __name__ == "__main__":
    main()
