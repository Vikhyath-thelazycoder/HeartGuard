from __future__ import annotations

from pathlib import Path

import pytest

from heartguard.cli import main
from tests.data.conftest import MEN, WOMEN, MakeArchive

pytestmark = pytest.mark.data


def test_register_then_extract_all_sources(
    data_root: Path,
    make_archive: MakeArchive,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(data_root)
    for source_id in (WOMEN, MEN):
        assert (
            main(
                ["data", "register", "--source", source_id, "--file", str(make_archive(source_id))]
            )
            == 0
        )
    assert main(["data", "extract"]) == 0

    out = capsys.readouterr().out
    assert "registered nfhs5_women_ir" in out
    assert "extracted nfhs5_women_ir -> data/interim/nfhs5_women_extract.parquet" in out
    assert "extracted nfhs5_men_mr -> data/interim/nfhs5_men_extract.parquet" in out
    assert "(published 50: match)" in out
    assert (data_root / "logs" / "heartguard.log").is_file()


def test_errors_exit_non_zero_with_message(
    data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(data_root)
    assert main(["data", "extract", "--source", WOMEN]) == 1
    assert "error: Source nfhs5_women_ir is not registered" in capsys.readouterr().err


def test_unknown_subcommand_is_a_usage_error() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["data", "frobnicate"])
    assert excinfo.value.code == 2
