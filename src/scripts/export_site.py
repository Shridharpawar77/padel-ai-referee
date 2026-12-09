"""Copy exactly the files the demo page fetches into dist/site/, check the host's limits, and fetch each once.

The page (src/demo/index.html) loads view3d.js (session I), app.js and style.css, then data/clips.json,
then per clip data/<id>/{overlay,events,scouting}.json and the clip's video
(media/<id>.mp4). Nothing else goes to the host: no reel, no QA stills.
Session O: the page's look needs its two fonts (fonts/, with their licences) and its icon, and the clip cards a still
per clip (media/<id>.jpg), cut here from the clip's own video with ffmpeg (a frame, so never committed: dist/ is
gitignored).
Session Q: the sample matches too (src/demo/matches/: index.json, and per match an app run's page data in the same
layout as src/demo/, data/clips.json, data/<id>/*.json and media/<id>.mp4), with their stills.

With --serve-check it serves dist/site/ with Python's http.server on a free
local port (or --port) and fetches every file once, comparing the bytes.
--out writes the site to another folder, so a new export can be checked
before it replaces the old one (session H).

Usage:
    python src/scripts/export_site.py [--serve-check] [--port 8010] [--out dist/site_new]
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

DEMO = Path("src/demo")
SITE = Path("dist/site")
PAGE_FILES = ("index.html", "view3d.js", "app.js", "style.css",      # view3d.js: session I's 3D view
              "favicon.svg", "fonts/inter-latin-wght.woff2", "fonts/Inter-OFL.txt",           # session O's look
              "fonts/space-grotesk-latin-wght.woff2", "fonts/SpaceGrotesk-OFL.txt")
CLIP_FILES = ("overlay.json", "events.json", "scouting.json")
MAX_FILE_BYTES = 25 * 1000 * 1000       # a free static host's per-file limit (Cloudflare Pages: 25 MiB)
# Session Q: Cloudflare Pages limits each file's size and the number of files (under 1,000 for an upload from the
# dashboard), not the site's total; with the sample match the site passes the old 100 MB budget, so the total is only
# a sanity check now.
MAX_SITE_BYTES = 250 * 1000 * 1000
MAX_SITE_FILES = 1000
MATCHES = Path("matches")               # session Q: the sample matches, src/demo/matches/
POSTER_AT_SHARE = 0.3                   # a clip card's still: 30% into the clip, when the rally is under way
POSTER_WIDTH_PX = 640                   # the cards are at most about 320 px wide; twice that for sharp screens


def site_files() -> list[Path]:
    """Every file the page fetches, relative to src/demo/."""
    clips = json.loads((DEMO / "data" / "clips.json").read_text())["clips"]
    files = [Path(name) for name in PAGE_FILES] + [Path("data/clips.json")]
    for clip in clips:
        files += [Path("data") / clip["id"] / name for name in CLIP_FILES] + [Path(clip["video"])]
    return files + match_files()


def match_clips() -> list[tuple[Path, dict]]:
    """Session Q: each sample match's clips as (the match's folder relative to src/demo/, the clip); none without
    src/demo/matches/index.json."""
    index = DEMO / MATCHES / "index.json"
    if not index.exists():
        return []
    pairs = []
    for match in json.loads(index.read_text())["matches"]:
        base = MATCHES / match["id"]
        pairs += [(base, clip) for clip in json.loads((DEMO / base / "data" / "clips.json").read_text())["clips"]]
    return pairs


def match_files() -> list[Path]:
    """Session Q: every file the page fetches for the sample matches, relative to src/demo/."""
    if not (DEMO / MATCHES / "index.json").exists():
        return []
    bases = sorted({base for base, _ in match_clips()})
    # the run's event log: every rally the match view lists, those without a clip page too
    files = [MATCHES / "index.json"] + [base / name for base in bases for name in ("data/clips.json", "event_log.json")]
    for base, clip in match_clips():
        files += [base / "data" / clip["id"] / name for name in CLIP_FILES] + [base / clip["video"]]
    return files


def export(files: list[Path]) -> int:
    """Copy the files into a fresh dist/site/; returns the total bytes. Raises if a limit is broken."""
    if SITE.exists():
        shutil.rmtree(SITE)
    total = 0
    for rel in files:
        out = SITE / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DEMO / rel, out)
        size = out.stat().st_size
        if size >= MAX_FILE_BYTES:
            raise RuntimeError(f"{rel}: {size} bytes, over the per-file limit")
        total += size
    if total >= MAX_SITE_BYTES:
        raise RuntimeError(f"dist/site is {total} bytes, over the site limit")
    return total


def make_posters() -> list[Path]:
    """One still per clip for the clip cards, media/<id>.jpg, cut from the clip's video at POSTER_AT_SHARE of its
    length; returns their paths relative to the site."""
    posters = []
    clips = [(Path(""), clip) for clip in json.loads((DEMO / "data" / "clips.json").read_text())["clips"]]
    for base, clip in clips + match_clips():         # session Q: the sample matches' clips too
        rel = base / Path(clip["video"]).with_suffix(".jpg")
        at = POSTER_AT_SHARE * clip["n_frames"] / clip["fps"]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", str(DEMO / base / clip["video"]),
                        "-frames:v", "1", "-vf", f"scale={POSTER_WIDTH_PX}:-2", "-q:v", "4", str(SITE / rel)], check=True)
        posters.append(rel)
    return posters


def free_port() -> int:
    """A free local TCP port."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def serve_check(files: list[Path], port: int | None = None) -> None:
    """Serve dist/site/ (on port, else a free one) and fetch every file once; raise on a missing or different
    file."""
    port = port or free_port()
    server = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1",
                               "--directory", str(SITE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1.0)                         # let the server bind
        for rel in [Path("")] + files:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/{rel.as_posix()}") as response:
                body = response.read()
            if rel != Path("") and body != (SITE / rel).read_bytes():
                raise RuntimeError(f"{rel}: served bytes differ")
        print(f"served and fetched {len(files) + 1} URLs from {SITE} on port {port}")
    finally:
        server.terminate()


def main() -> None:
    global SITE                                     # --out: export beside the old site (session H)
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--serve-check", action="store_true")
    parser.add_argument("--port", type=int, help="the port for --serve-check (default: a free one)")
    parser.add_argument("--out", type=Path, default=SITE, help="where the site goes")
    args = parser.parse_args()
    SITE = args.out
    files = site_files()
    total = export(files)
    posters = make_posters()
    total += sum((SITE / poster).stat().st_size for poster in posters)
    if total >= MAX_SITE_BYTES:
        raise RuntimeError(f"{SITE} is {total} bytes with the stills, over the site limit")
    files += posters
    if len(files) >= MAX_SITE_FILES:
        raise RuntimeError(f"{SITE} has {len(files)} files, over the host's limit")
    print(f"{SITE}: {len(files)} files, {total / 1e6:.1f} MB; largest "
          f"{max((SITE / f).stat().st_size for f in files) / 1e6:.1f} MB")
    if args.serve_check:
        serve_check(files, args.port)


if __name__ == "__main__":
    main()
