"""Keep rallies in the label file of their split: docs/labels/dev, docs/labels/eval or docs/labels/straddle.

The labelling tool holds every rally in one list; on each save the list is
split by each rally's own frames (padel.io.labels.rally_split), so a rally
that grows across a block edge moves to docs/labels/straddle/ by itself.
"""

from __future__ import annotations

from pathlib import Path

from padel.io.labels import SPLITS, load_rallies, raise_if_problems, rally_split, save_rallies, validate_rallies

RALLIES_FILE = "rallies.json"


class RallyStore:
    """The three rallies.json files under one labels folder."""

    def __init__(self, labels_dir: Path, video: str):
        self.labels_dir, self.video = Path(labels_dir), video

    def path(self, split: str) -> Path:
        """docs/labels/<split>/rallies.json."""
        return self.labels_dir / split / RALLIES_FILE

    def load(self) -> list[dict]:
        """Every rally from every split file, in frame order."""
        rallies = []
        for split in SPLITS:
            if self.path(split).exists():
                rallies += load_rallies(self.path(split))["rallies"]
        return sorted(rallies, key=lambda rally: rally["start_frame"])

    def save(self, rallies: list[dict]) -> None:
        """Write each split's rallies to its file; files that would be empty are written only if
        they already exist, so deleting the last rally empties its file.

        Every file is validated before any is written, so a refused save
        changes nothing on disk (a rally moving from dev to straddle is never
        dropped from one file without reaching the other). Each write is atomic;
        only a crash between two writes could leave them out of step.
        """
        for rally in rallies:
            rally["split"] = rally_split(rally)
        files = {}
        for split in SPLITS:
            mine = sorted((r for r in rallies if r["split"] == split), key=lambda r: r["start_frame"])
            if mine or self.path(split).exists():
                files[split] = {"meta": {"video": self.video, "tool": "scripts/label_rally.py"}, "rallies": mine}
        for split, data in files.items():
            raise_if_problems(self.path(split), validate_rallies(data, split))
        for split, data in files.items():
            save_rallies(self.path(split), data)
