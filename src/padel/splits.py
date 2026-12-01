"""Dev/eval split of the source video by time (CLAUDE.md, "Dev/eval split").

The rule lives in configs/splits.yaml: fixed-length blocks of source time that
alternate dev, eval, dev, ... starting with dev at 0 s.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

SPLITS_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "splits.yaml"


@lru_cache(maxsize=1)
def load_split_config() -> dict:
    """Read configs/splits.yaml once and return it as a dict."""
    with SPLITS_CONFIG.open() as f:
        return yaml.safe_load(f)


def block_for_frame(frame: int) -> int:
    """Return the 0-based index of the time block that holds a source frame.

    The frame starts at frame * fps_denominator / fps_numerator seconds. The
    block index is computed with integer division on that fraction rather than
    with float seconds, so a frame that starts at 119.99 s can never round into
    the next block.
    """
    config = load_split_config()
    # seconds // block_seconds, with seconds = frame * den / num, in integers.
    return (frame * config["fps_denominator"]) // (
        config["block_seconds"] * config["fps_numerator"]
    )


def split_for_frame(frame: int) -> str:
    """Return the split ("dev" or "eval") of a 0-based source frame index."""
    cycle = load_split_config()["cycle"]
    return cycle[block_for_frame(frame) % len(cycle)]


def split_for_span(start_frame: int, end_frame: int) -> str:
    """Return "dev", "eval" or "straddle" for the frames start_frame <= i < end_frame.

    end_frame is exclusive, as everywhere in the shared data contract. A span
    whose first and last frames fall in different blocks is "straddle" and
    belongs to neither split, even if both blocks have the same split.
    """
    if end_frame <= start_frame:
        raise ValueError(f"empty span: {start_frame}..{end_frame}")
    if block_for_frame(start_frame) != block_for_frame(end_frame - 1):
        return "straddle"
    return split_for_frame(start_frame)
