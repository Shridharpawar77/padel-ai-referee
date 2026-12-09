"""The repo's folders, found once from this file's own place, so no script depends on the folder it is started from.

Since session W (9 Dec) the repo has two folders at its root: src/ (everything that runs) and docs/ (everything to
read or check). data/, weights/, dist/ and logs/ are made on each computer and are gitignored. Every name below is
an absolute Path.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]      # src/padel/paths.py -> the repo root
SRC = ROOT / "src"
DOCS = ROOT / "docs"

# What runs, under src/.
CONFIGS = SRC / "configs"
SCRIPTS = SRC / "scripts"
DEMO = SRC / "demo"
UPLOAD = SRC / "upload"
REVIEW = SRC / "review"
DEPLOY = SRC / "deploy"
TESTS = SRC / "tests"
THIRD_PARTY = SRC / "third_party"

# What is read or checked, under docs/: the hand labels and the frozen outputs (v1_0/ is the frozen pipeline's).
LABELS = DOCS / "labels"
OUTPUTS = DOCS / "outputs"

# Made on each computer, never committed.
DATA = ROOT / "data"
WEIGHTS = ROOT / "weights"
DIST = ROOT / "dist"
LOGS = ROOT / "logs"

# Where each root folder went in session W, repo-relative. Files written before the move (frozen logs, configs and
# labels, never edited) still name the old places.
MOVED = {
    "configs/": "src/configs/",
    "demo/": "src/demo/",
    "deploy/": "src/deploy/",
    "review/": "src/review/",
    "scripts/": "src/scripts/",
    "tests/": "src/tests/",
    "third_party/": "src/third_party/",
    "upload/": "src/upload/",
    "labels/": "docs/labels/",
    "results/": "docs/outputs/v1_0/",
    "results_v1_1/": "docs/outputs/v1_1/",
    "results_v1_3/": "docs/outputs/v1_3/",
    "results_v1_4/": "docs/outputs/v1_4/",
}


def moved(path: str) -> str:
    """A repo-relative path written before session W's move (for example "results_v1_1/rallies/shot_020.json"), as
    it is now ("docs/outputs/v1_1/rallies/shot_020.json"). Any other path comes back unchanged."""
    for old, new in MOVED.items():
        if path.startswith(old):
            return new + path[len(old):]
    return path
