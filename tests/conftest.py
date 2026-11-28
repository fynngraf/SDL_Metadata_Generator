"""
Shared pytest setup and helpers for all tests in this folder.

- puts the repository root on sys.path, so that the tests can import the
  generator modules (sdl_metadata_generator, coverage_lookup, ...)
- provides helpers to build a small test experiment from a fixture folder
  and to run the generator as a command, exactly like a user would
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = REPO_ROOT / "tests" / "fixtures"
SCRIPT = REPO_ROOT / "sdl_metadata_generator.py"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def replace_readme_line(readme: Path, starts_with: str, new_line: str) -> None:
    """Replace the (first) line of the README's yaml block starting with starts_with."""
    lines = readme.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.startswith(starts_with):
            lines[i] = new_line
            break
    else:
        raise AssertionError(f"no line starting with {starts_with!r} in {readme}")
    readme.write_text("\n".join(lines) + "\n", encoding="utf-8")


def replace_readme_coverage(readme: Path, coverage_block: str) -> None:
    """Replace the README's whole "coverage:" section with coverage_block."""
    text = readme.read_text(encoding="utf-8").replace("\r", "")
    start = text.index("\ncoverage:")
    end = text.index("```", start)
    readme.write_text(text[:start] + "\n" + coverage_block.rstrip() + "\n" + text[end:], encoding="utf-8")


@pytest.fixture
def experiment(tmp_path) -> Path:
    """A fresh copy of the TA_CapCosSC-HPC fixture in a temporary folder."""
    target = tmp_path / "exp"
    shutil.copytree(FIXTURES_DIR / "TA_CapCosSC-HPC", target)
    return target


def run_generator(*args, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess:
    """Run sdl_metadata_generator.py like a user would, without a terminal
    (stdin is empty, so any interactive question would fail)."""
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
