"""Regression tests for output integrity and explicit failure reporting."""

import csv
import json
from pathlib import Path

import pytest

from negotiation_tournament.cli import main
from negotiation_tournament.evaluation import load_evaluation_input

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "tournament.toml"
EXPERIMENTS = CONFIG.with_name("experiments.toml")


@pytest.mark.parametrize(
    "filename", ["tournament_sessions.csv", "tournament_details.json"]
)
def test_malformed_raw_data_fails_evaluation(tmp_path, filename) -> None:
    directory = tmp_path / "raw"
    assert (
        main(
            [
                "tournament",
                "--config",
                str(CONFIG),
                "--repetitions",
                "1",
                "--output",
                str(directory),
            ]
        )
        == 0
    )
    broken = directory / filename
    if filename.endswith(".csv"):
        with broken.open(newline="", encoding="utf-8") as file:
            header = next(csv.reader(file))
        broken.write_text(",".join(header) + '\n"unfinished', encoding="utf-8")
    else:
        broken.write_text('{"unterminated":', encoding="utf-8")
    with pytest.raises(ValueError):
        load_evaluation_input(directory)


def test_inconsistent_manifest_expected_count(tmp_path) -> None:
    directory = tmp_path / "raw"
    assert (
        main(
            [
                "tournament",
                "--config",
                str(CONFIG),
                "--repetitions",
                "1",
                "--output",
                str(directory),
            ]
        )
        == 0
    )
    path = directory / "tournament_manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest["expected_session_count"] -= 1
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="expected_session_count"):
        load_evaluation_input(directory)


def test_output_path_that_is_a_file_reports_software_error(tmp_path, capsys) -> None:
    output = tmp_path / "file"
    output.write_text("keep this content", encoding="utf-8")
    assert (
        main(
            [
                "tournament",
                "--config",
                str(CONFIG),
                "--repetitions",
                "1",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    captured = capsys.readouterr()
    assert "Could not export tournament" in captured.err
    assert "disagreements=" not in captured.out
    assert output.read_text(encoding="utf-8") == "keep this content"


@pytest.mark.parametrize("missing", [False, True])
def test_plotting_rejects_missing_or_changed_scientific_table(
    tmp_path, capsys, missing
) -> None:
    pytest.importorskip("matplotlib")
    baseline = CONFIG.read_text(encoding="utf-8").replace(
        "repetitions = 30", "repetitions = 1"
    )
    (tmp_path / "tournament.toml").write_text(baseline, encoding="utf-8")
    plan = tmp_path / "experiments.toml"
    plan.write_text(EXPERIMENTS.read_text(encoding="utf-8"), encoding="utf-8")
    output = tmp_path / "experiment"
    assert (
        main(
            [
                "experiments",
                "--config",
                str(plan),
                "--group",
                "E01",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    table = output / "matchup_summary.csv"
    if missing:
        table.unlink()
    else:
        table.write_bytes(table.read_bytes() + b"\n")
    assert main(["visualize", "--input", str(output)]) == 2
    error = capsys.readouterr().err
    assert "matchup_summary.csv" in error
    assert missing or "hash mismatch" in error
    assert not (output / "figures").exists()


def test_unknown_cli_command_is_a_usage_error(capsys) -> None:
    with pytest.raises(SystemExit) as result:
        main(["undocumented-command"])
    assert result.value.code == 2
    assert "invalid choice" in capsys.readouterr().err
