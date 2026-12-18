"""Repository hygiene (T-10.3): no data, artifacts or secrets would be committed (AC-SEC-01), and
no server-side code renders dynamic values as HTML (AC-SEC-05; the website side is covered by
frontend/tests/security.test.js).

"Would be committed" = tracked files plus untracked files that .gitignore does not exclude.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.data.conftest import REPO_ROOT

pytestmark = pytest.mark.security

MAX_BYTES = 2 * 1024 * 1024  # matches check-added-large-files in .pre-commit-config.yaml
DATA_SUFFIXES = {".zip", ".dta", ".sav", ".parquet", ".joblib", ".pkl", ".npy", ".npz", ".feather"}
SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    "API key": re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}\b"),
    # env(NAME) refers to an environment variable (Supabase config); it is not a secret.
    "assigned secret": re.compile(
        r"(?i)\b(?:password|secret|api_key|token)\s*[:=]\s*['\"](?!env\()[^'\"\s]{12,}['\"]"
    ),
}
HTML_SINKS = re.compile(r"unsafe_allow_html|st\.html\(|HTMLResponse\(|Markup\(|\|\s*safe\b")


def _committable() -> list[Path]:
    git = shutil.which("git")
    if git is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(  # noqa: S603 — fixed arguments
        [git, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    ).stdout.decode()
    return [REPO_ROOT / name for name in out.split("\0") if name and (REPO_ROOT / name).is_file()]


def test_no_data_artifacts_or_large_files_would_be_committed() -> None:
    files = _committable()
    assert files
    data = [p for p in files if p.suffix.lower() in DATA_SUFFIXES]
    under_data = [p for p in files if p.relative_to(REPO_ROOT).parts[0] in ("artifacts", "logs")]
    large = [p for p in files if p.stat().st_size > MAX_BYTES]
    assert not data, data
    assert not under_data, under_data
    assert not large, large
    allowed_in_data = {Path("data/README.md")}
    assert {
        p.relative_to(REPO_ROOT) for p in files if p.relative_to(REPO_ROOT).parts[0] == "data"
    } <= allowed_in_data


def test_no_secrets_in_committable_text_files() -> None:
    hits = []
    for path in _committable():
        try:
            text = path.read_text("utf-8")
        except UnicodeDecodeError:
            continue  # binary asset
        hits += [
            f"{path.relative_to(REPO_ROOT)}: {n}"
            for n, p in SECRET_PATTERNS.items()
            if p.search(text)
        ]
    assert not hits, hits


def test_server_code_never_renders_html_from_values() -> None:
    hits = [
        str(p.relative_to(REPO_ROOT))
        for p in (REPO_ROOT / "src").rglob("*.py")
        if HTML_SINKS.search(p.read_text("utf-8"))
    ]
    assert not hits, hits
