"""The test harness itself: strict markers and the requires_data skip."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_requires_data_is_skipped_with_reason_when_data_absent(pytester: pytest.Pytester) -> None:
    pytester.makeini(
        "[pytest]\naddopts = -ra --strict-markers\nmarkers =\n    requires_data: needs real data\n"
    )
    pytester.makeconftest((REPO_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8"))
    pytester.makepyfile(
        "import pytest\n"
        "@pytest.mark.requires_data\n"
        "def test_needs_data():\n"
        "    raise AssertionError('must not run')\n"
    )
    result = pytester.runpytest()
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(["*requires_data:*absent or empty*"])


def test_unregistered_marker_is_an_error(pytester: pytest.Pytester) -> None:
    pytester.makeini("[pytest]\naddopts = --strict-markers\n")
    pytester.makepyfile("import pytest\n@pytest.mark.typo\ndef test_x():\n    pass\n")
    result = pytester.runpytest()
    assert result.ret != 0
