"""Keep rallies in the label file of their split: labels/dev, labels/eval or labels/straddle.

The labelling tool holds every rally in one list; on each save the list is
split by each rally's own frames (padel.io.labels.rally_split), so a rally
that grows across a block edge moves to labels/straddle/ by itself.
"""

from __future__ import annotations

from pathlib import Path

from padel.io.labels import SPLITS, load_rallies, rally_split, save_rallies

RALLIES_FILE = "rallies.json"


class RallyStore:
    """The three rallies.json files under one labels folder."""

    def __init__(self, labels_dir: Path, video: str):
        self.labels_dir, self.video = Path(labels_dir), video

    def path(self, split: str) -> Path:
        """labels/<split>/rallies.json."""
        return self.labels_dir / split / RALLIES_FILE

    def load(self) -> list[dict]:
        """Every rally from every split file, in frame order."""
        rallies = []
        for split in SPLITS:
            if self.path(split).exists():
                rallies += load_rallies(self.path(split))["rallies"]
        return sorted(rallies, key=lambda rally: rally["start_frame"])

    def save(self, rallies: list[dict]) -> None:
        """Write each split's rallies to its file (atomically); files that would be empty are
        written only if they already exist, so deleting the last rally empties its file."""
        for rally in rallies:
            rally["split"] = rally_split(rally)
        for split in SPLITS:
            mine = [rally for rally in rallies if rally["split"] == split]
            if mine or self.path(split).exists():
                meta = {"video": self.video, "tool": "scripts/label_rally.py"}
                save_rallies(self.path(split), {"meta": meta, "rallies": mine})
