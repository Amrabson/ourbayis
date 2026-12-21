"""Line endings stay as they are in the repository.

The core files are CRLF; templates, tests and style.css are a mix (some CRLF, some LF). An editor or a script that
rewrites a file with the other ending turns a two-line change into a whole-file diff, and a half-converted file has
both. So: the CRLF files must be CRLF on every line, and no tracked text file may mix the two."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CRLF_FILES = ["app.py", "i18n.py", "ob_db.py", "manage.py", "PROJECT_KNOWLEDGE.md", "CHANGELOG_AI.md",
              "TODO_AI.md", "static/app.js"]

TEXT_SUFFIXES = {".py", ".html", ".css", ".js", ".md", ".json", ".txt", ".sh"}


def _lines(path):
    data = (ROOT / path).read_bytes()
    lf = data.count(b"\n")
    crlf = data.count(b"\r\n")
    return lf, crlf


def test_core_files_are_crlf():
    for f in CRLF_FILES:
        lf, crlf = _lines(f)
        assert lf and lf == crlf, f"{f}: {lf - crlf} of {lf} lines end in a bare LF (should be CRLF)"


def _tracked_text_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [f for f in out.splitlines() if Path(f).suffix in TEXT_SUFFIXES and (ROOT / f).is_file()]


def test_no_text_file_mixes_line_endings():
    mixed = []
    for f in _tracked_text_files():
        lf, crlf = _lines(f)
        if crlf and crlf != lf:
            mixed.append(f"{f} ({crlf} CRLF, {lf - crlf} LF)")
    assert not mixed, "files with both line endings: " + ", ".join(mixed)
