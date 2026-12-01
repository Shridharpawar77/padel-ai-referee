"""Cut one lossless clip per bake-off shot and prove it matches the source.

For each stretch in configs/ball_bakeoff.yaml, writes the whole shot that
contains it to data/bakeoff/clips/<name>.mp4. Clip frame i is source frame
shot[0] + i. The whole shot is kept, not only the 4 s stretch, so that
TrackNetV3 computes its background median over the shot (CLAUDE.md: per
shot, never across a cut).

The check: ffmpeg's per-frame MD5 of the decoded clip must equal that of the
same source frames. Any mismatch stops the script.

Usage:
    python scripts/bakeoff_make_clips.py
"""

from __future__ import annotations

from pathlib import Path

import yaml

from padel.io.video import cut_clip_lossless, frame_md5s
from padel.splits import split_for_frame

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG = REPO_ROOT / "configs" / "ball_bakeoff.yaml"
CLIPS_DIR = REPO_ROOT / "data" / "bakeoff" / "clips"


def check_stretch_is_dev(stretch: dict) -> None:
    """Refuse a stretch that is not wholly inside a dev block, or not inside its shot."""
    first, last = stretch["frames"]
    shot_first, shot_last = stretch["shot"]
    if not shot_first <= first <= last <= shot_last:
        raise ValueError(f"{stretch['name']}: frames {first}-{last} not inside shot {shot_first}-{shot_last}")
    if {split_for_frame(first), split_for_frame(last)} != {"dev"}:
        raise ValueError(f"{stretch['name']}: frames {first}-{last} are not all in a dev block")


def main() -> None:
    config = yaml.safe_load(CONFIG.read_text())
    source = REPO_ROOT / config["video"]
    for stretch in config["stretches"]:
        check_stretch_is_dev(stretch)
        shot_first, shot_last = stretch["shot"]
        clip = CLIPS_DIR / f"{stretch['name']}.mp4"
        cut_clip_lossless(source, shot_first, shot_last, clip)
        clip_md5s = frame_md5s(clip)
        source_md5s = frame_md5s(source, shot_first, shot_last)
        if clip_md5s != source_md5s:
            raise RuntimeError(f"{clip} differs from source frames {shot_first}-{shot_last}")
        print(f"{clip.relative_to(REPO_ROOT)}: {len(clip_md5s)} frames, identical to source")


if __name__ == "__main__":
    main()
