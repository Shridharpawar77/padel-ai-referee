"""The demo page (src/demo/): every file it fetches exists and parses, sizes fit a free static host, and its JS runs.

The JSON files are committed, so they are always checked. The videos are
not committed (src/demo/media/ is gitignored): they are checked only after
src/scripts/build_demo.py has cut them. The JS check runs src/demo/app.js in node
with a fake DOM (src/tests/js/demo_page.js); no browser is involved.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from padel import paths
from padel.io.event_log import RallyLog

DEMO = paths.DEMO
MAX_FILE_BYTES = 25 * 1000 * 1000       # Cloudflare Pages' free plan: 25 MiB per file
MAX_FOLDER_BYTES = 100 * 1000 * 1000    # the whole src/demo/ folder, so any free static host takes it
NODE = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").exists() else None)
PAGE_FILES = ("overlay.json", "events.json", "scouting.json")   # what app.js fetches per clip


def clips() -> list[dict]:
    return json.loads((DEMO / "data" / "clips.json").read_text())["clips"]


def test_index_loads_the_script_and_styles_that_exist():
    html = (DEMO / "index.html").read_text()
    for name in re.findall(r'(?:src|href)="([^"]+)"', html):
        if not name.startswith("https://"):          # links out (the repo, the results) are not page files
            assert (DEMO / name).exists(), name


def test_the_players_section_is_closed_on_load_and_its_title_row_opens_it():
    """Session T: the players' cards behind one row. The section is a native details element with no "open" attribute
    (closed on load), whose first child is its summary: the row with the section's title and the chevron, which a
    click or Enter toggles in every browser. The cards' containers are inside it (no details is nested in it)."""
    html = (DEMO / "index.html").read_text()
    start = re.search(r'<details id="players"([^>]*)>', html)
    assert start, "the players' section is a details element"
    assert "open" not in start.group(1), "closed on load"
    body = html[start.end():html.index("</details>", start.end())]
    assert body.lstrip().startswith("<summary"), "its first child is the row that opens it"
    summary = body[:body.index("</summary>")]
    assert " ".join(re.sub(r"<[^>]+>", " ", summary).split()) == "Players: how each one played"
    for name in ("scouting-heading", "scouting-scope", "scouting"):
        assert f'id="{name}"' in body, name


def test_every_clip_file_the_page_fetches_exists_and_parses():
    assert clips(), "clips.json lists no clip"
    for clip in clips():
        for name in PAGE_FILES:
            data = json.loads((DEMO / "data" / clip["id"] / name).read_text())
            assert isinstance(data, dict), f"{clip['id']}/{name}"
        overlay = json.loads((DEMO / "data" / clip["id"] / "overlay.json").read_text())
        assert overlay["source_start_frame"] == clip["source_start_frame"]
        frames = [entry[0] for entry in overlay["ball"]] + [entry["frame"] for entry in overlay["players"]]
        assert all(0 <= frame < clip["n_frames"] for frame in frames), "overlay frames count from the clip start"


def test_every_sample_match_file_the_page_fetches_exists_and_parses():
    """Session Q: the sample matches (src/demo/matches/, an app run's files copied unchanged): each clip's page data,
    and the run's event log, whose rally logs are valid and include every clip's rally."""
    index = DEMO / "matches" / "index.json"
    if not index.exists():
        pytest.skip("no sample match")
    for match in json.loads(index.read_text())["matches"]:
        base = DEMO / "matches" / match["id"]
        clips = json.loads((base / "data" / "clips.json").read_text())["clips"]
        log = json.loads((base / "event_log.json").read_text())
        for rally in log["shots"].values():
            assert RallyLog.from_json(json.dumps(rally)).validate() == []
        # Session S: an app run cuts a page for every rally it logged (before, the 3 longest: a subset).
        assert {clip["shot_id"] for clip in clips} == {rally["shot_id"] for rally in log["shots"].values()}
        for clip in clips:
            for name in PAGE_FILES:
                assert isinstance(json.loads((base / "data" / clip["id"] / name).read_text()), dict)
            events = json.loads((base / "data" / clip["id"] / "events.json").read_text())
            assert all(0 <= row["frame"] < clip["n_frames"] for row in events["rows"])


def test_events_files_are_pending_or_hold_valid_rally_logs():
    for clip in clips():
        events = json.loads((DEMO / "data" / clip["id"] / "events.json").read_text())
        assert events["status"] in ("ready", "pending")
        for rally in events["rallies"]:
            assert RallyLog.from_json(json.dumps(rally)).validate() == []
        for row in events["rows"]:
            assert 0 <= row["frame"] < clip["n_frames"]
            assert row["source_frame"] == row["frame"] + clip["source_start_frame"]


def test_videos_exist_after_a_build():
    if not (DEMO / "media").exists():
        pytest.skip("src/demo/media/ is not built (videos are not committed); run src/scripts/build_demo.py")
    for clip in clips():
        assert (DEMO / clip["video"]).exists(), clip["video"]


def test_sizes_fit_a_free_static_host():
    files = [p for p in DEMO.rglob("*") if p.is_file()]
    for path in files:
        assert path.stat().st_size < MAX_FILE_BYTES, path
    # The folder budget is for what the host serves (src/scripts/export_site.py copies exactly these to dist/site):
    # src/demo/ also holds the reel and QA stills, which never go to the host.
    served = [DEMO / name for name in ("index.html", "view3d.js", "app.js", "style.css", "data/clips.json")]
    for clip in clips():
        served += [DEMO / "data" / clip["id"] / name for name in PAGE_FILES] + [DEMO / clip["video"]]
    assert sum(p.stat().st_size for p in served if p.exists()) < MAX_FOLDER_BYTES


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_page_script_runs_on_the_real_data():
    result = subprocess.run([NODE, str(Path(__file__).parent / "js" / "demo_page.js")],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "demo page ok" in result.stdout


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_page_script_runs_with_the_live_apps_link_set(tmp_path):
    """As src/scripts/go_live.py leaves it (session M): the page still runs, and its first screen links to the app."""
    script = (DEMO / "app.js").read_text()
    with_link = re.sub(r'^const LIVE_APP_URL = ".*";', 'const LIVE_APP_URL = "https://me--padel-ai-referee-web.modal.run";',
                       script, count=1, flags=re.M)
    assert with_link != script or "me--padel-ai-referee" in script
    (tmp_path / "app.js").write_text(with_link)
    result = subprocess.run([NODE, str(Path(__file__).parent / "js" / "demo_page.js")], capture_output=True,
                            text=True, timeout=60, env={"DEMO_APP_JS": str(tmp_path / "app.js"), "PATH": "/usr/bin"})
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_every_page_script_parses():
    """Session O: a page script with a syntax error draws nothing at all (src/upload/run_view.js had one for a while,
    found in a browser); node --check reads each one without running it."""
    scripts = sorted(DEMO.glob("*.js")) + sorted((DEMO.parent / "upload").glob("*.js"))
    assert len(scripts) == 5                # app.js, view3d.js; home.js, run.js, run_view.js
    for script in scripts:
        result = subprocess.run([NODE, "--check", str(script)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, f"{script.name}: {result.stderr}"
