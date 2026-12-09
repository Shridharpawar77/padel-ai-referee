"""The AI referee on Modal (session M): `modal deploy src/deploy/modal_app.py` makes the app "padel-ai-referee".

- web: a small CPU container serves src/scripts/app.py in hosted mode (one container, so its admission lock covers
  every request; it sleeps after WEB_IDLE_S without a request). For each accepted upload it spawns gpu_job.
- gpu_job: one job on an NVIDIA L4 (GPU, one constant), one at a time (max_containers=1: Modal holds the others
  until it is free), at most JOB_LIMIT_S each. The web container polls the call when a page asks about the job.
- cpu_fit: the whole-rally fit afterwards, on CPUs only.
- clean_up: every hour, deletes each run 24 hours after its job ended.
Uploads and results live on a Modal Volume mounted at RUNS: each container commits after every write and the web
container reloads before it reads. The daily cap and the rate limit are read from the runs' states there
(padel.app_rules), so they outlive the web container. The 8 sample clips are served from the image (dist/site/).

The image is the repo's Dockerfile (the recipe for every host), built by Modal from this repo folder. Nothing from
the pipeline is imported here at the top level: Modal's command imports this file from its own venv, which has only
`modal`. The functions' bodies are plain Python in src/deploy/modal_jobs.py.

Deploy, after `modal setup`, from the repo root (with dist/site/ exported and the weights' sources reachable):
    ~/.venvs/modal/bin/modal deploy src/deploy/modal_app.py
Nothing here was run on Modal (no account was used while writing it): docs/DEPLOY.md says what was checked.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import modal

# On the computer that deploys: src/deploy/modal_app.py -> the repo root (not padel.paths: Modal's own venv has
# only `modal`, see above).
REPO = Path(__file__).resolve().parents[2]
APP_NAME = "padel-ai-referee"
APP_DIR = "/app"                                # the repo's code inside the image (the Dockerfile's WORKDIR)
RUNS = "/runs"                                  # the Volume's mount: one folder per job
GPU = "L4"                                      # the job's GPU (24 GB); change it here, then deploy again
GPU_CPUS = 8.0                                  # CPU cores for the job's CPU stages (pose, shot features, flights)
GPU_MEMORY_MB = 16384
FIT_CPUS = 4.0                                  # src/scripts/run_fit.py solves 4 chains at once
FIT_MEMORY_MB = 8192
WEB_CPUS = 1.0
WEB_MEMORY_MB = 2048
JOB_LIMIT_S = 30 * 60                           # the brief: a 30-minute limit per job
FIT_LIMIT_S = 2 * 60 * 60                       # run_fit.py stops each clip at 15 minutes; a 60 s clip has few
WEB_IDLE_S = 5 * 60                             # the web container sleeps after 5 minutes without a request
WEB_PORT = 8000
CANCEL_REWRITE_S = 20                           # after a cancel, "cancelled" is written again once the job's
                                                # container has stopped (its last commit could have said otherwise)
MEDIA_CACHE = Path("/tmp/run_media")            # the web container's own copies of the runs' videos


def dockerignore() -> list[str]:
    """The .dockerignore patterns, passed to Modal explicitly so the build context is the same from any folder."""
    lines = (REPO / ".dockerignore").read_text().splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def deploy_commit() -> str:
    """The deploying repo's commit, "+dirty" if tracked files differ from it. The image has no git, so every
    output's meta records this instead (padel.io.meta.CODE_COMMIT_ENV)."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    return git("rev-parse", "HEAD") + ("+dirty" if git("status", "--porcelain", "--untracked-files=no") else "")


# Inside a container this file is imported again, where the repo folder is not; the image is already built there.
# The commit is a layer of its own after the Dockerfile's, so a new commit does not rebuild the packages.
image = (modal.Image.from_dockerfile(str(REPO / "Dockerfile"), context_dir=str(REPO),
                                     ignore=dockerignore() if modal.is_local() else [])
         .env({"PADEL_CODE_COMMIT": deploy_commit() if modal.is_local() else ""}))
app = modal.App(APP_NAME, image=image)
runs_volume = modal.Volume.from_name(f"{APP_NAME}-runs", create_if_missing=True)


def jobs():
    """src/deploy/modal_jobs.py inside the container (it puts src/scripts/ on the path, for app.py)."""
    sys.path.insert(0, f"{APP_DIR}/src/deploy")
    import modal_jobs
    return modal_jobs


# ------------------------------------------------------------------ the job, the fit, the clean-up

@app.function(gpu=GPU, cpu=GPU_CPUS, memory=GPU_MEMORY_MB, volumes={RUNS: runs_volume}, timeout=JOB_LIMIT_S,
              max_containers=1)
def gpu_job(job_id: str) -> dict:
    """One job on the GPU (src/deploy/modal_jobs.job_body); when it is done, the fit starts on a CPU container."""
    runs_volume.reload()
    return jobs().job_body(job_id, Path(RUNS), commit=runs_volume.commit,
                           start_fit=lambda folder: cpu_fit.spawn(folder.name))


@app.function(cpu=FIT_CPUS, memory=FIT_MEMORY_MB, volumes={RUNS: runs_volume}, timeout=FIT_LIMIT_S)
def cpu_fit(job_id: str) -> dict:
    """The whole-rally fit of one run (src/scripts/run_fit.py), on CPUs only."""
    runs_volume.reload()
    return jobs().fit_body(job_id, Path(RUNS), commit=runs_volume.commit)


@app.function(volumes={RUNS: runs_volume}, schedule=modal.Period(hours=1))
def clean_up() -> list[str]:
    """Every hour: delete the runs whose job ended more than 24 hours ago."""
    runs_volume.reload()
    return jobs().clean_up_body(Path(RUNS), commit=runs_volume.commit)


# ------------------------------------------------------------------ the web container's hooks (src/scripts/app.py)

def reload_runs() -> None:
    """Before a request reads a run: see the other containers' commits. Modal refuses to reload while this
    container has a Volume file open ("volume busy"; the class of that error is not in Modal's documentation), for
    example while another request reads a file; that request then answers from the view it has, and the next one
    reloads. Videos are streamed from copies on the container's own disk (copy_to_container), so this is rare."""
    try:
        runs_volume.reload()
    except Exception:  # noqa: BLE001  (see above: the only expected failure is "volume busy")
        pass


def spawn_job(folder: Path) -> None:
    """app.submit_job: start the queued job on the GPU function and keep the call's id in its own file (call.json,
    written only here: state.json is the job's own, and two writers of one Volume file overwrite each other)."""
    call = gpu_job.spawn(folder.name)
    (folder / "call.json").write_text(json.dumps({"call_id": call.object_id, "spawned": time.time()}) + "\n")
    runs_volume.commit()


def check_call(referee):
    """app.check_job: poll a waiting or running job's GPU call. Still going: nothing to do. Ended with an error
    (the 30-minute limit, a crash, the container lost) while its state still says it runs: say it failed."""
    def check_job(folder: Path, state: dict) -> None:
        if not (folder / "call.json").exists():
            return
        call = modal.FunctionCall.from_id(json.loads((folder / "call.json").read_text())["call_id"])
        try:
            call.get(timeout=0)
        except TimeoutError:                     # Modal's "not finished yet" (modal.com/docs/guide/job-queue)
            return
        except Exception as error:  # noqa: BLE001  (any other end of the call is a failure, whatever its class)
            if referee.read_state(folder).get("state") in referee.WAITING_STATES:
                referee.write_state(folder, state="failed", ended=time.time(), message=(
                    f"The run stopped on the server ({type(error).__name__}). A run may take at most "
                    f"{JOB_LIMIT_S // 60} minutes."))
    return check_job


def cancel_call(referee):
    """app.stop_job: cancel the job's GPU call and stop its container (and so every process it started), then
    write "cancelled" again once that container has stopped."""
    def stop_job(folder: Path) -> None:
        if not (folder / "call.json").exists():
            return
        call_id = json.loads((folder / "call.json").read_text())["call_id"]
        modal.FunctionCall.from_id(call_id).cancel(terminate_containers=True)

        def write_again() -> None:
            reload_runs()
            referee.write_state(folder, state="cancelled", ended=time.time(), message="Cancelled.")
        threading.Timer(CANCEL_REWRITE_S, write_again).start()
    return stop_job


def copy_to_container(path: Path) -> Path:
    """app.local_copy: a run's video, copied once to this container's own disk and streamed from there, so no Volume
    file stays open while a browser plays it. Copies of runs no longer on the Volume (deleted at 24 hours) go."""
    for folder in MEDIA_CACHE.iterdir() if MEDIA_CACHE.exists() else []:
        if not (Path(RUNS) / folder.name).exists():
            shutil.rmtree(folder, ignore_errors=True)
    # Both sides resolved: app.py's inside() hands over a resolved path, and the mount path can be a link to the
    # Volume's real folder, so path.relative_to(RUNS) raised and every run video answered 500 (session V).
    target = MEDIA_CACHE / path.resolve().relative_to(Path(RUNS).resolve())
    if not target.exists() or target.stat().st_size != path.stat().st_size:
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(f"{target.name}.{threading.get_ident()}.part")   # one per request thread
        shutil.copyfile(path, part)
        part.replace(target)
    return target


@app.function(cpu=WEB_CPUS, memory=WEB_MEMORY_MB, volumes={RUNS: runs_volume}, max_containers=1,
              scaledown_window=WEB_IDLE_S)
@modal.concurrent(max_inputs=100)
@modal.web_server(WEB_PORT, startup_timeout=120)
def web() -> None:
    """src/scripts/app.py in hosted mode with the Modal hooks above, serving on WEB_PORT (0.0.0.0, hosted mode's
    host)."""
    referee = jobs().load_app(Path(RUNS))
    referee.after_write = runs_volume.commit
    referee.before_read = reload_runs
    referee.submit_job = spawn_job
    referee.check_job = check_call(referee)
    referee.stop_job = cancel_call(referee)
    referee.local_copy = copy_to_container
    threading.Thread(target=referee.serve, args=(WEB_PORT, False), daemon=True).start()
