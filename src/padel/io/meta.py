"""The `meta` block that starts every derived JSON file (shared data contract).

It records which code made the file (commit, and whether the working tree
had uncommitted changes), when (UTC), and which models with which weights.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from padel import paths

REPO_ROOT = paths.ROOT
HASH_CHUNK_BYTES = 1 << 20
# A server built from the web app's Docker image has neither git nor .git (session M): there the commit comes from
# this environment variable, which src/deploy/modal_app.py sets from the deploying repo's git ("unknown" on a host
# that does not set it). Where git answers (this Mac), nothing changes.
CODE_COMMIT_ENV = "PADEL_CODE_COMMIT"


def git_available() -> bool:
    """Can the commit be read from git here (git installed, and the repo's .git present)?"""
    return shutil.which("git") is not None and (REPO_ROOT / ".git").exists()


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file, read in 1 MB chunks."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_version() -> dict:
    """Current git commit and whether code under src/padel/, src/scripts/ or src/configs/ is uncommitted. Without git
    (a server built from the app's image): the commit the image was built from, and "dirty" unknown (None)."""
    if not git_available():
        return {"commit": os.environ.get(CODE_COMMIT_ENV, "unknown"), "dirty": None}

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout
    return {
        "commit": git("rev-parse", "HEAD").strip(),
        "dirty": bool(git("status", "--porcelain", "src/padel", "src/scripts", "src/configs").strip()),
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
