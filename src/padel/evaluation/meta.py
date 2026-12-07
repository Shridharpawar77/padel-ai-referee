"""The `meta` object that opens every output JSON (CLAUDE.md, "Conventions")."""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

from padel.io.labels import utc_now
from padel.io.meta import CODE_COMMIT_ENV, git_available

REPO_ROOT = Path(__file__).resolve().parents[3]


def code_commit() -> str:
    """The repo's current commit hash, with "+dirty" if tracked files have uncommitted changes. Without git (a
    server built from the web app's image, session M): the commit the image was built from (padel.io.meta)."""
    if not git_available():
        return os.environ.get(CODE_COMMIT_ENV, "unknown")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, check=True,
                            capture_output=True, text=True).stdout.strip()
    changed = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=REPO_ROOT,
                             check=True, capture_output=True, text=True).stdout.strip()
    return commit + ("+dirty" if changed else "")


def sha256_of(path: Path) -> str:
    """SHA-256 of a file's bytes, as hex."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def output_meta(**extra) -> dict:
    """{code_commit, created_utc} plus any extra fields (inputs, models, thresholds)."""
    return {"code_commit": code_commit(), "created_utc": utc_now(), **extra}
