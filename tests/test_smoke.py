"""Smoke tests for the installed package and CLI."""

from importlib.metadata import version

import pytest

import negotiation_tournament
from negotiation_tournament.cli import main


def test_package_import() -> None:
    assert negotiation_tournament.__name__ == "negotiation_tournament"


def test_cli_help(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])

    assert exit_info.value.code == 0
    output = capsys.readouterr().out
    assert "Automated Negotiation Tournament" in output
    assert "--version" in output


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    expected = f"negotiation-tournament {version('negotiation-tournament')}"
    assert capsys.readouterr().out.strip() == expected
