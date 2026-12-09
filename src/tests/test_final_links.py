"""src/scripts/final_links.py (session P): the live page's link and the deck put in the repo, with the network
mocked."""

import urllib.error

import pytest

from conftest import load_script

README = "# Title\n\n- **Live page:** LIVE_PAGE_URL (the demo)\n- **Live app:** LIVE_APP_URL (the app)\n"
FRONT = '<html><head><title>Padel AI Referee</title></head><body><main id="front"></main></body></html>'
PAGE = "https://padel-referee.pages.dev"
APP = "https://me--padel-ai-referee-web.modal.run"
NOTES = "Fill `LIVE_PAGE_URL` later.\n"           # an old report's mention of the placeholder, not the placeholder


def make_repo(tmp_path):
    """A repo with the README's two link lines, the demo's front page, app.js with the app's link and a doc."""
    (tmp_path / "README.md").write_text(README)
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "index.html").write_text(FRONT)
    (tmp_path / "src" / "demo" / "app.js").write_text(f'"use strict";\nconst LIVE_APP_URL = "{APP}";\n')
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.md").write_text(NOTES)
    return tmp_path


def pdf(path, size=1000):
    """A file that starts like a PDF, of the given size in bytes."""
    path.write_bytes(b"%PDF-1.7\n" + b"0" * (size - 9))
    return path


def not_a_pdf(path):
    path.write_bytes(b"PK\x03\x04 a pptx file")
    return path


@pytest.fixture
def tool(monkeypatch):
    """final_links with the network answering the front page and the commit recorded, not run."""
    module = load_script("final_links")
    module.commits = []
    monkeypatch.setattr(module, "commit", lambda repo, paths, link: module.commits.append(sorted(p.name for p in paths)))
    monkeypatch.setattr(module, "fetch", lambda url: (200, FRONT))
    return module


def unchanged(repo, tool):
    return ((repo / "README.md").read_text() == README and not (repo / "docs" / "deck.pdf").exists()
            and tool.commits == [])


def test_the_readme_line_is_replaced_once_and_the_deck_copied(tmp_path, tool, capsys):
    repo = make_repo(tmp_path)
    assert tool.run(PAGE, pdf(tmp_path / "deck.pdf"), False, repo) == 0
    readme = (repo / "README.md").read_text()
    assert readme.count(PAGE) == 1 and f"- **Live page:** {PAGE} (the demo)" in readme and "LIVE_PAGE_URL" not in readme
    assert "- **Live app:** LIVE_APP_URL (the app)" in readme                  # go_live.py's line is its own
    assert (repo / "docs" / "deck.pdf").read_bytes().startswith(b"%PDF-")
    assert (repo / "docs" / "notes.md").read_text() == NOTES
    assert tool.commits == [["README.md", "deck.pdf"]]
    printed = capsys.readouterr().out
    assert "answers with the demo's front page" in printed and f"App check: {APP} answers (200)." in printed


@pytest.mark.parametrize("make_deck, words", [(not_a_pdf, "is not a PDF"),
                                              (lambda path: pdf(path, 25 * 1000 * 1000), "is 25.0 MB")])
def test_a_deck_that_is_not_a_pdf_or_25_mb_is_refused(tmp_path, tool, capsys, make_deck, words):
    repo = make_repo(tmp_path)
    assert tool.run(PAGE, make_deck(tmp_path / "deck.pdf"), False, repo) == 1
    printed = capsys.readouterr().out
    assert "Refused:" in printed and words in printed and "Nothing was changed" in printed
    assert unchanged(repo, tool)


def test_a_page_link_that_is_not_https_is_refused(tmp_path, tool, capsys):
    repo = make_repo(tmp_path)
    assert tool.run("padel-referee.pages.dev", pdf(tmp_path / "deck.pdf"), False, repo) == 1
    assert "must be an https link" in capsys.readouterr().out and unchanged(repo, tool)


def test_a_dry_run_writes_nothing(tmp_path, tool, capsys):
    repo = make_repo(tmp_path)
    assert tool.run(PAGE, pdf(tmp_path / "deck.pdf"), True, repo) == 0
    printed = capsys.readouterr().out
    assert "Would write the page link into README.md" in printed and "Would copy" in printed
    assert "Dry run: nothing written, nothing committed." in printed and unchanged(repo, tool)


def test_a_link_that_does_not_answer_is_reported_not_fatal(tmp_path, tool, monkeypatch, capsys):
    def no_answer(url):
        raise urllib.error.URLError("no route to host")
    monkeypatch.setattr(tool, "fetch", no_answer)
    repo = make_repo(tmp_path)
    assert tool.run(PAGE, pdf(tmp_path / "deck.pdf"), False, repo) == 0
    printed = capsys.readouterr().out
    assert f"Page check: {PAGE} does not answer" in printed and f"App check: {APP} does not answer" in printed
    assert PAGE in (repo / "README.md").read_text() and tool.commits == [["README.md", "deck.pdf"]]


def test_a_page_that_is_not_the_front_is_reported(tmp_path, tool, monkeypatch, capsys):
    monkeypatch.setattr(tool, "fetch", lambda url: (200, "<title>Something else</title>"))
    repo = make_repo(tmp_path)
    assert tool.run(PAGE, pdf(tmp_path / "deck.pdf"), False, repo) == 0
    assert "but not with the demo's front page" in capsys.readouterr().out
