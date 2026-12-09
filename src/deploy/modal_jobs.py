"""The bodies of src/deploy/modal_app.py's functions, as plain Python (session M): no Modal import, so they run on any
computer (and were run on the Mac they were written on, on a 20 s clip). modal_app.py wraps each one in a Modal
function and passes in Modal's calls (commit the Volume, start the fit on a CPU container).

Every body works on run folders under `runs` (the Volume's mount on Modal) and leaves the pipeline to the same
code the local app runs (src/scripts/app.py's run_job, src/scripts/run_fit.py).
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

from padel import paths

REPO = paths.ROOT
sys.path.insert(0, str(paths.SCRIPTS))      # src/scripts/ is not a package: app.py and its helpers live there
FIT_COMMIT_EVERY_S = 30                         # the fit's progress reaches the web container this often


def nothing() -> None:
    """The default for a storage call: run folders on a local disk need no commit."""


def load_app(runs: Path):
    """src/scripts/app.py in hosted mode, its run folders under runs."""
    import app as referee
    from padel import app_rules as rules
    referee.set_runs_folder(runs)
    referee.set_mode(rules.HOSTED)
    return referee


def job_body(job_id: str, runs: Path, commit: Callable[[], None] = nothing,
             start_fit: Callable[[Path], None] | None = None) -> dict:
    """One job as the local app runs it (app.run_job: the lossless rewrite, src/scripts/run_clip.py, its outcome in
    plain words), committing after every state write. start_fit replaces the local background fit (on Modal: a CPU
    function). Whatever ends the job (its end, an error, or Modal cancelling the call), every process it started is
    stopped and the Volume committed. Returns the job's final state."""
    referee = load_app(runs)
    referee.after_write = commit
    if start_fit is not None:
        referee.start_fit = start_fit
    try:
        referee.run_job(job_id)
    finally:
        referee.stop_job(runs / job_id)
        commit()
    return referee.read_state(runs / job_id)


def fit_body(job_id: str, runs: Path, commit: Callable[[], None] = nothing) -> dict:
    """src/scripts/run_fit.py on one run (its own time limit per clip), committing every FIT_COMMIT_EVERY_S seconds
    while it runs and once at the end. Returns its fit_state.json."""
    process = subprocess.Popen([sys.executable, str(paths.SCRIPTS / "run_fit.py"), "--run", str(runs / job_id)],
                               cwd=REPO)
    while process.poll() is None:
        time.sleep(FIT_COMMIT_EVERY_S)
        commit()
    commit()
    return json.loads((runs / job_id / "fit_state.json").read_text())


def clean_up_body(runs: Path, commit: Callable[[], None] = nothing) -> list[str]:
    """Delete the runs whose job ended more than 24 hours ago (app.clean_up); returns their ids."""
    gone = load_app(runs).clean_up(time.time())
    commit()
    return gone
