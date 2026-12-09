"""The review page's logic (src/review/review.js), driven by key presses in node with a fake DOM
(src/tests/js/review_flow.js).

No browser is involved: this checks what the page saves for each key, not
how it looks. Skipped when node is not installed.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").exists() else None)
SCRIPT = Path(__file__).resolve().parent / "js" / "review_flow.js"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_review_page_saves_the_right_answer_for_every_key():
    result = subprocess.run([NODE, str(SCRIPT)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "review flow ok" in result.stdout
