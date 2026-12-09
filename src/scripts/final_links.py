"""Put the live page's link and the deck in the repo, the last step before it goes public (session P, item 7).

Run it after the app is deployed (src/scripts/go_live.py), dist/site/ is uploaded to Cloudflare Pages and the deck is
exported as a PDF:
    ~/.venvs/padel-cv/bin/python src/scripts/final_links.py --page https://<project>.pages.dev --deck <the deck.pdf>
    ... --dry-run      # changes nothing; prints what it would do

1. Checks its two inputs before changing anything: the page link must be an https link; the deck must be a PDF (its
   first bytes "%PDF-") under 20 MB. Either refused: it says why and stops, with nothing changed.
2. Writes the page link into the README's "Live page:" line (its first word, the placeholder LIVE_PAGE_URL or an
   earlier link), and wherever else the repo shows the placeholder "**Live page:** LIVE_PAGE_URL" (docs/, the
   pages' HTML); copies the PDF to docs/deck.pdf (the README's "Deck (PDF):" link and the pages' Deck link).
3. Checks that the page link answers and serves the demo's front page (its title and its front section), and that
   the app's link (LIVE_APP_URL in src/demo/app.js, set by go_live.py) answers: one line each. A failed check is
   reported, never fatal: the links are still written (a page can take a minute to appear after an upload).
4. Commits the files it changed, by path, with a plain message. It never pushes.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from padel import paths

REPO = paths.ROOT
PLACEHOLDER = "**Live page:** LIVE_PAGE_URL"
README_LINE = re.compile(r"^(- \*\*Live page:\*\* )\S+", re.M)     # the README's line: its first word is the link
DECK_TARGET = Path("docs") / "deck.pdf"
MAX_DECK_BYTES = 20 * 1000 * 1000      # the brief's limit for the deck; GitHub warns about files over 50 MB
PDF_MAGIC = b"%PDF-"
FRONT_MARKER = 'id="front"'            # the demo page's front section (src/demo/index.html)
CHECK_TIMEOUT_S = 20
# Files besides the README that could show the placeholder: the docs and the pages, not data/ or dist/.
PLACEHOLDER_GLOBS = ("docs/*.md", "src/demo/*.html", "src/upload/*.html")


def page_link_problem(link: str) -> str | None:
    """Why the page link is refused (not https, or no host), or None."""
    parts = urllib.parse.urlparse(link)
    if parts.scheme != "https" or not parts.netloc:
        return f"the page link must be an https link, like https://<project>.pages.dev (got {link!r})"
    return None


def deck_problem(deck: Path) -> str | None:
    """Why the deck is refused (missing, not a PDF, 20 MB or more), or None."""
    if not deck.is_file():
        return f"there is no file at {deck}"
    with deck.open("rb") as f:
        if f.read(len(PDF_MAGIC)) != PDF_MAGIC:
            return f"{deck} is not a PDF (a PDF starts with {PDF_MAGIC.decode()}): export the deck as a PDF"
    size = deck.stat().st_size
    if size >= MAX_DECK_BYTES:
        return f"{deck} is {size / 1e6:.1f} MB; the limit is {MAX_DECK_BYTES / 1e6:.0f} MB (export it with smaller images)"
    return None


def link_edits(repo: Path, link: str) -> dict[Path, str]:
    """{file: its new text} for every file whose text the page link changes: the README's line, and the
    placeholder anywhere in PLACEHOLDER_GLOBS."""
    readme = repo / "README.md"
    edits = {readme: README_LINE.sub(lambda m: m.group(1) + link, readme.read_text(), count=1)}
    for pattern in PLACEHOLDER_GLOBS:
        for path in sorted(repo.glob(pattern)):
            text = path.read_text()
            if PLACEHOLDER in text:
                edits[path] = text.replace(PLACEHOLDER, f"**Live page:** {link}")
    return {path: text for path, text in edits.items() if text != path.read_text()}


def fetch(url: str) -> tuple[int, str]:
    """(HTTP status, body as text) of a GET; network errors raise urllib.error.URLError or OSError."""
    request = urllib.request.Request(url, headers={"User-Agent": "padel-ai-referee final_links"})
    with urllib.request.urlopen(request, timeout=CHECK_TIMEOUT_S) as answer:
        return answer.status, answer.read().decode("utf-8", "replace")


def check_page(link: str, title: str) -> str:
    """One line: does the page answer, with the demo's title and its front section?"""
    try:
        status, body = fetch(link)
    except (urllib.error.URLError, OSError) as error:
        return f"Page check: {link} does not answer ({error}). Not fatal: check it in a browser."
    found = re.search(r"<title>(.*?)</title>", body, re.S)
    if status == 200 and found and found.group(1).strip() == title and FRONT_MARKER in body:
        return f"Page check: {link} answers with the demo's front page (title \"{title}\")."
    return f"Page check: {link} answered {status}, but not with the demo's front page (title \"{title}\"). Not fatal."


def app_link(repo: Path) -> str:
    """LIVE_APP_URL from src/demo/app.js ("" until go_live.py sets it)."""
    found = re.search(r'^const LIVE_APP_URL = "(.*)";', (repo / "src" / "demo" / "app.js").read_text(), re.M)
    return found.group(1) if found else ""


def check_app(link: str) -> str:
    """One line: does the app's link answer?"""
    if not link:
        return ("App check: LIVE_APP_URL in src/demo/app.js is still empty (run src/scripts/go_live.py first). "
                "Not fatal.")
    try:
        status, _ = fetch(link)
    except (urllib.error.URLError, OSError) as error:
        return f"App check: {link} does not answer ({error}). Not fatal: it may be asleep; open it in a browser."
    return f"App check: {link} answers ({status})." if status == 200 else f"App check: {link} answered {status}."


def commit(repo: Path, paths: list[Path], link: str) -> None:
    """git commit of exactly these files, by path, with a plain message (no push)."""
    names = [str(p.relative_to(repo)) for p in paths]
    subprocess.run(["git", "add", "--", *names], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", f"Live page {link} and the deck (docs/deck.pdf), put in by "
                    "src/scripts/final_links.py", "--", *names], cwd=repo, check=True)


def run(page: str, deck: Path, dry_run: bool, repo: Path = REPO) -> int:
    """The whole step; returns the exit code (1 if an input was refused, else 0)."""
    no_line = None if README_LINE.search((repo / "README.md").read_text()) else \
        'README.md has no "- **Live page:** ..." line to put the link in'
    for problem in (page_link_problem(page), deck_problem(deck), no_line):
        if problem:
            print(f"Refused: {problem}. Nothing was changed.")
            return 1
    edits, target = link_edits(repo, page), repo / DECK_TARGET
    if not dry_run:
        for path, text in edits.items():
            path.write_text(text)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(deck, target)
    for path in edits:
        print(f"{'Would write' if dry_run else 'Wrote'} the page link into {path.relative_to(repo)}")
    print(f"{'Would copy' if dry_run else 'Copied'} {deck} ({deck.stat().st_size / 1e6:.1f} MB) to {DECK_TARGET}")
    front_page = (repo / "src" / "demo" / "index.html").read_text()
    title = re.search(r"<title>(.*?)</title>", front_page, re.S).group(1).strip()
    print(check_page(page, title))
    print(check_app(app_link(repo)))
    if dry_run:
        print("Dry run: nothing written, nothing committed.")
        return 0
    commit(repo, [*edits, target], page)
    print("Committed. Not pushed: run `git push origin main` yourself, then make the repository public.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--page", required=True, help="the live page's link, as Cloudflare Pages gave it")
    parser.add_argument("--deck", type=Path, required=True, help="the deck exported as a PDF")
    parser.add_argument("--dry-run", action="store_true", help="change nothing; print what it would do")
    args = parser.parse_args()
    sys.exit(run(args.page, args.deck.expanduser(), args.dry_run))


if __name__ == "__main__":
    main()
