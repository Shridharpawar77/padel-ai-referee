"""The `meta` block that starts every derived JSON file (shared data contract).

It records which code made the file (commit, and whether the working tree
had uncommitted changes), when (UTC), and which models with which weights.
"""

from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
HASH_CHUNK_BYTES = 1 << 20


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file, read in 1 MB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_version() -> dict:
    """Current git commit and whether code under src/, scripts/ or configs/ is uncommitted."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout
    return {
        "commit": git("rev-parse", "HEAD").strip(),
        "dirty": bool(git("status", "--porcelain", "src", "scripts", "configs").strip()),
    }


def model_entry(name: str, version: str, weights: Path | None = None) -> dict:
    """One model record: name, version and the weights file's name and SHA-256."""
    entry = {"name": name, "version": version}
    if weights is not None:
        entry["weights"] = Path(weights).name
        entry["weights_sha256"] = sha256_file(weights)
    return entry


def make_meta(models: list[dict] | None = None, **extra) -> dict:
    """Build the meta block: code version, UTC creation time, models, plus any extra fields."""
    meta = {
        "code": code_version(),
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "models": models or [],
    }
    meta.update(extra)
    return meta
