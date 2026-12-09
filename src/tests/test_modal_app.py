"""src/deploy/modal_app.py (session M) without Modal: a small stand-in for the `modal` package records what the file
asks Modal for, so these tests check that it imports with nothing but `modal` (as Modal's own command imports it), asks
for the L4 and the limits the brief sets, builds from the repo's Dockerfile, and that its hooks for src/scripts/app.py
do what they say. Nothing here talks to Modal."""

import ast
import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

from padel import paths

REPO = paths.ROOT
DEPLOY = paths.DEPLOY / "modal_app.py"

# The stand-in: every Modal call the file makes at import time, recording its arguments.
STUB = '''
class _Recorder:
    def __init__(self, *args, **kwargs):
        self.args, self.kwargs = args, kwargs

class Image(_Recorder):
    @classmethod
    def from_dockerfile(cls, path, **kwargs):
        return cls(path, **kwargs)
    def env(self, variables):
        self.variables = variables
        return self

class Function:
    def __init__(self, body, options):
        self.body, self.options, self.spawned = body, options, []
    def spawn(self, *args):
        self.spawned.append(args)
        return FunctionCall("fc-" + str(len(self.spawned)))

class App(_Recorder):
    def function(self, **options):
        return lambda body: Function(body, options)

class Volume(_Recorder):
    @classmethod
    def from_name(cls, name, **kwargs):
        return cls(name, **kwargs)
    def commit(self):
        pass
    def reload(self):
        pass

class Period(_Recorder):
    pass

class FunctionCall:
    calls = {}
    def __init__(self, object_id):
        self.object_id, self.cancelled_with, self.outcome = object_id, None, TimeoutError()
        FunctionCall.calls[object_id] = self
    @classmethod
    def from_id(cls, object_id):
        return cls.calls[object_id]
    def get(self, timeout=None):
        raise self.outcome
    def cancel(self, terminate_containers=False):
        self.cancelled_with = terminate_containers

def concurrent(**kwargs):
    return lambda body: body

def web_server(port, **kwargs):
    def wrap(body):
        body.web_port = port
        return body
    return wrap

def is_local():
    return True
'''


@pytest.fixture
def modal_app(tmp_path, monkeypatch):
    """src/deploy/modal_app.py imported with the stand-in `modal` package."""
    (tmp_path / "modal.py").write_text(STUB)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.syspath_prepend(str(paths.DEPLOY))
    for name in ("modal", "modal_app"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    import modal_app
    yield modal_app
    for name in ("modal", "modal_app"):
        sys.modules.pop(name, None)


def test_it_imports_with_nothing_but_modal(tmp_path):
    """In a bare interpreter (no site-packages, no src/ on the path), as Modal's own venv would have it."""
    (tmp_path / "modal.py").write_text(STUB)
    code = f"import sys; sys.path[:0] = [{str(tmp_path)!r}, {str(paths.DEPLOY)!r}]; import modal_app"
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    top_level = [node for node in ast.parse(DEPLOY.read_text()).body if isinstance(node, (ast.Import, ast.ImportFrom))]
    names = {alias.name.split(".")[0] for node in top_level if isinstance(node, ast.Import) for alias in node.names} \
        | {node.module.split(".")[0] for node in top_level if isinstance(node, ast.ImportFrom)}
    assert names <= {"__future__", "json", "shutil", "subprocess", "sys", "threading", "time", "pathlib", "modal"}


def test_the_app_its_image_and_its_functions(modal_app):
    assert modal_app.app.args == ("padel-ai-referee",)
    dockerfile, options = modal_app.image.args[0], modal_app.image.kwargs
    assert Path(dockerfile) == REPO / "Dockerfile" and Path(options["context_dir"]) == REPO
    assert "data" in options["ignore"] and "weights" in options["ignore"]
    assert len(modal_app.image.variables["PADEL_CODE_COMMIT"]) >= 40     # the image has no git: its commit is here
    job, fit, web = modal_app.gpu_job.options, modal_app.cpu_fit.options, modal_app.web.options
    assert job["gpu"] == "L4" and job["timeout"] == 30 * 60 and job["max_containers"] == 1
    assert "gpu" not in fit and "gpu" not in web                  # the fit and the page on CPUs only
    assert web["max_containers"] == 1 and web["scaledown_window"] > 0     # one web container, asleep when idle
    assert modal_app.web.body.web_port == modal_app.WEB_PORT
    assert modal_app.clean_up.options["schedule"].kwargs == {"hours": 1}
    for function in (modal_app.gpu_job, modal_app.cpu_fit, modal_app.clean_up, modal_app.web):
        assert list(function.options["volumes"]) == [modal_app.RUNS]


def test_every_path_it_uses_is_in_the_repo(modal_app):
    for relative in ("Dockerfile", ".dockerignore", "requirements-app.txt", "src/scripts/download.py",
                     "src/scripts/app.py", "src/scripts/run_clip.py", "src/scripts/run_fit.py",
                     "src/deploy/modal_jobs.py", "src/upload/index.html", "src/demo/index.html"):
        assert (REPO / relative).exists(), relative
    assert (paths.DEPLOY / "modal_jobs.py").relative_to(REPO).as_posix().startswith("src/deploy/")
    assert modal_app.APP_DIR == "/app" and "WORKDIR /app" in (REPO / "Dockerfile").read_text()


def test_the_dockerfile_keeps_to_what_modal_builds():
    text = (REPO / "Dockerfile").read_text()
    instructions = [line.split()[0] for line in text.splitlines() if line.strip() and not line.startswith("#")
                    and not line.startswith(" ")]
    assert not {"EXPOSE", "HEALTHCHECK", "LABEL", "VOLUME", "ONBUILD", "STOPSIGNAL"} & set(instructions)
    assert ":-" not in "".join(line for line in text.splitlines() if line.startswith("ENV"))
    assert "FROM python:3.10.19" in text and "requirements-app.txt" in text and "download.py --app" in text


def test_a_queued_job_is_spawned_on_the_gpu_and_its_call_kept_apart(modal_app, tmp_path):
    folder = tmp_path / "0123456789abcdef"
    folder.mkdir()
    modal_app.spawn_job(folder)
    assert modal_app.gpu_job.spawned == [("0123456789abcdef",)]
    assert json.loads((folder / "call.json").read_text())["call_id"] == "fc-1"
    assert not (folder / "state.json").exists()                  # state.json stays the job's own file


def test_a_call_that_ended_badly_marks_its_job_failed_and_a_cancel_stops_its_container(modal_app, tmp_path):
    folder = tmp_path / "0123456789abcdef"
    folder.mkdir()
    states = {"state": "running"}
    referee = types.SimpleNamespace(WAITING_STATES=("queued", "running"), read_state=lambda f: dict(states),
                                    write_state=lambda f, **fields: states.update(fields))
    modal_app.spawn_job(folder)
    call = sys.modules["modal"].FunctionCall.from_id("fc-1")
    modal_app.check_call(referee)(folder, states)
    assert states["state"] == "running"                          # still going: get() timed out
    call.outcome = RuntimeError("container lost")
    modal_app.check_call(referee)(folder, states)
    assert states["state"] == "failed" and "RuntimeError" in states["message"]
    modal_app.CANCEL_REWRITE_S = 0.01
    modal_app.cancel_call(referee)(folder)
    assert call.cancelled_with is True


def test_videos_are_streamed_from_a_copy_on_the_containers_disk(modal_app, tmp_path, monkeypatch):
    runs, cache = tmp_path / "runs", tmp_path / "cache"
    video = runs / "0123456789abcdef" / "demo" / "media" / "clip.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"video bytes")
    (cache / "gone_run").mkdir(parents=True)                       # a run deleted from the Volume
    monkeypatch.setattr(modal_app, "RUNS", str(runs))
    monkeypatch.setattr(modal_app, "MEDIA_CACHE", cache)
    copy = modal_app.copy_to_container(video)
    assert copy == cache / "0123456789abcdef" / "demo" / "media" / "clip.mp4" and copy.read_bytes() == b"video bytes"
    assert not (cache / "gone_run").exists()


def test_a_video_reached_through_a_linked_mount_is_copied_too(modal_app, tmp_path, monkeypatch):
    # app.py's inside() hands over resolved paths; if the mount path is a link to the Volume's real folder, the path
    # is not under RUNS as written (session V: every run video answered 500 on Modal).
    real, runs, cache = tmp_path / "volume", tmp_path / "runs", tmp_path / "cache"
    video = real / "0123456789abcdef" / "demo" / "media" / "clip.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"video bytes")
    runs.symlink_to(real)
    monkeypatch.setattr(modal_app, "RUNS", str(runs))
    monkeypatch.setattr(modal_app, "MEDIA_CACHE", cache)
    found = (runs / "0123456789abcdef" / "demo" / "media" / "clip.mp4").resolve()   # as inside() returns it
    copy = modal_app.copy_to_container(found)
    assert copy == cache / "0123456789abcdef" / "demo" / "media" / "clip.mp4" and copy.read_bytes() == b"video bytes"


def test_without_git_the_outputs_record_the_commit_the_image_was_built_from(monkeypatch):
    from padel.evaluation import meta as evaluation_meta
    from padel.io import meta
    monkeypatch.setattr(meta.shutil, "which", lambda name: None)          # no git, as in the image
    monkeypatch.setenv(meta.CODE_COMMIT_ENV, "abc123+dirty")
    assert meta.code_version() == {"commit": "abc123+dirty", "dirty": None}
    assert evaluation_meta.code_commit() == "abc123+dirty"
    monkeypatch.delenv(meta.CODE_COMMIT_ENV)
    assert meta.code_version()["commit"] == "unknown"
