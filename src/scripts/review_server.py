"""Serve the review page and save every answer at once (Python standard library plus padel.io.labels).

Routes:
- GET /                  src/review/index.html
- GET /review/<file>     the page's HTML, CSS and JavaScript (src/review/)
- GET /media/<path>      data/review/media/ (clips with HTTP range requests, so the video can seek)
- GET /api/state         plan, proposals and saved answers (the page resumes from them)
- POST /api/answer       {"key": ..., "value": ...}: saves the answer, rebuilds the label files

Usage:
    python src/scripts/build_review.py          # once, right before the review
    python src/scripts/review_server.py         # then open http://localhost:8001 in Chrome
    python src/scripts/review_server.py --dry-run   # try the page without touching docs/labels/ or answers.json
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import re
import tempfile
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from padel import paths
from padel.review.store import ReviewStore, dumps, plan_and_proposals_exist

REPO_ROOT = paths.ROOT
PORT = 8001
CHUNK_BYTES = 1 << 20
RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def inside(base: Path, relative: str) -> Path | None:
    """base/relative if it stays inside base (no ../ escapes) and is a file; else None."""
    path = (base / relative).resolve()
    return path if path.is_file() and base.resolve() in path.parents else None


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    """(first, last) bytes asked for by a Range header, clamped to the file; None for the whole file."""
    match = RANGE.fullmatch(header.strip()) if header else None
    if not match or match.groups() == ("", ""):
        return None
    first, last = match.groups()
    if first == "":                              # "bytes=-500": the last 500 bytes
        return max(0, size - int(last)), size - 1
    return int(first), min(int(last), size - 1) if last else size - 1


def make_handler(store: ReviewStore, page_dir: Path, media_dir: Path):
    """A request handler class bound to one store and its folders."""
    lock = threading.Lock()       # one answer at a time: the server is threaded so video streams do not block

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:       # keep the terminal quiet; errors still surface
            pass

        def send_bytes(self, body: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def send_file(self, path: Path) -> None:
            """A file, honouring a Range header (Chrome seeks in video by asking for byte ranges)."""
            size = path.stat().st_size
            span = byte_range(self.headers.get("Range"), size)
            first, last = span if span else (0, size - 1)
            self.send_response(HTTPStatus.PARTIAL_CONTENT if span else HTTPStatus.OK)
            self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(last - first + 1))
            if span:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            self.end_headers()
            with path.open("rb") as f:
                f.seek(first)
                remaining = last - first + 1
                while remaining > 0:
                    chunk = f.read(min(CHUNK_BYTES, remaining))
                    self.wfile.write(chunk)
                    remaining -= len(chunk)

        def do_GET(self) -> None:
            route = self.path.split("?")[0]
            if route == "/api/state":
                return self.send_bytes(dumps(store.state()), "application/json")
            if route in ("/", "/index.html"):
                route = "/review/index.html"
            for prefix, base in (("/review/", page_dir), ("/media/", media_dir)):
                if route.startswith(prefix):
                    path = inside(base, route[len(prefix):])
                    if path:
                        return self.send_file(path)
            self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            if self.path != "/api/answer":
                return self.send_bytes(b"not found", "text/plain", HTTPStatus.NOT_FOUND)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with lock:
                problems = store.answer(body["key"], body.get("value"))
            self.send_bytes(dumps({"ok": not problems, "problems": problems}), "application/json")

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--review-dir", type=Path, default=REPO_ROOT / "data" / "review")
    parser.add_argument("--labels-dir", type=Path, default=paths.LABELS)
    parser.add_argument("--dry-run", action="store_true",
                        help="write answers and labels to a new temporary folder (to try the page out)")
    args = parser.parse_args()
    if not plan_and_proposals_exist(args.review_dir):
        raise SystemExit(f"no plan or proposals in {args.review_dir}: run src/scripts/build_review.py first")
    answers_path, labels_dir = None, args.labels_dir
    if args.dry_run:
        scratch = Path(tempfile.mkdtemp(prefix="padel_review_dry_run_"))
        answers_path, labels_dir = scratch / "answers.json", scratch / "labels"
        print(f"DRY RUN: answers and labels go to {scratch}, not to {args.labels_dir}")
    store = ReviewStore(args.review_dir, labels_dir, REPO_ROOT / "data" / "derived" / "shots.json", answers_path)
    handler = make_handler(store, paths.REVIEW, args.review_dir / "media")
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"review page: http://localhost:{args.port}  (Ctrl+C to stop; every answer is already saved)")
    server.serve_forever()


if __name__ == "__main__":
    main()
