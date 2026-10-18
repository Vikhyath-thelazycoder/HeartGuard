"""Documentation link check (T-10.4, AC-DOC-01): the docs index lists every document and no
relative Markdown link is broken."""

from __future__ import annotations

import re
from urllib.parse import unquote

import pytest

from tests.data.conftest import REPO_ROOT

pytestmark = pytest.mark.unit

LINK = re.compile(r"\]\(([^)\s]+)\)")
MARKDOWN = [
    *REPO_ROOT.glob("*.md"),
    *(REPO_ROOT / "docs").rglob("*.md"),
    *(REPO_ROOT / "reports").rglob("*.md"),
    *(REPO_ROOT / "data").glob("*.md"),
    *(REPO_ROOT / "frontend").glob("*.md"),
]


def test_docs_index_lists_every_document() -> None:
    index = (REPO_ROOT / "docs" / "README.md").read_text("utf-8")
    missing = [
        p.name
        for p in (REPO_ROOT / "docs").glob("*.md")
        if p.name != "README.md" and p.name not in index
    ]
    assert not missing, missing


def test_no_broken_relative_links() -> None:
    broken = []
    for path in MARKDOWN:
        for target in LINK.findall(path.read_text("utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            relative = unquote(target.split("#", 1)[0])
            if relative and not (path.parent / relative).exists():
                broken.append(f"{path.relative_to(REPO_ROOT)} -> {target}")
    assert not broken, broken
