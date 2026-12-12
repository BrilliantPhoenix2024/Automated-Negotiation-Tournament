"""Verify experiment design, reuse, outputs, and headless rendering."""

import csv
import json
import math
from pathlib import Path

import pytest

import negotiation_tournament.experiments as runner
from negotiation_tournament.cli import main
from negotiation_tournament.experiment_config import GROUPS, load_experiment_plan
from negotiation_tournament.tournament import schedule_tournament

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "experiments.toml"


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def test_default_design_counts_controls_and_parameters() -> None:
    plan = load_experiment_plan(CONFIG)
    assert len({case.identifier for case in plan.cases}) == len(plan.cases) == 30
    assert tuple(dict.fromkeys(case.group for case in plan.cases)) == GROUPS
    assert len(plan.unique_cases) == 22 and plan.expected_unique_sessions == 10560
    assert [c.config.effective_deadline for c in plan.cases if c.group == "E02"] == [
        5,
        10,
        20,
        40,
    ]
    assert [c.config.master_seed for c in plan.cases if c.group == "E05"] == [
        42,
        123,
        2026,
        777,
        999,
    ]
    baseline = plan.cases[0]
    reused = [
        case
        for case in plan.cases
        if case.configuration_id == baseline.configuration_id
    ]
    assert len(reused) == 9
    for case in (case for case in plan.cases if case.group == "E08"):
        assert case.config.master_seed == baseline.config.master_seed
        assert case.config.domain == baseline.config.domain
        for policy, options in baseline.config.strategy_parameters.items():
            if policy != case.focus_strategy:
                assert case.config.strategy_parameters[policy] == options
        assert baseline.config.strategy_parameters["fast_conceder"]["beta"] == 0.5
    wide = next(c for c in plan.cases if c.identifier == "overlap-wide")
    schedule = schedule_tournament(wide.config)
    assert sum(item.starting_role == "buyer" for item in schedule) == len(schedule) // 2
    assert schedule == schedule_tournament(baseline.config)


@pytest.fixture
def mini_plan(tmp_path: Path) -> Path:
    baseline = CONFIG.with_name("tournament.toml").read_text(encoding="utf-8")
    baseline = baseline.replace("repetitions = 30", "repetitions = 2")
    (tmp_path / "tournament.toml").write_text(baseline, encoding="utf-8")
    config = tmp_path / "experiments.toml"
    config.write_text(CONFIG.read_text(encoding="utf-8"), encoding="utf-8")
    return config


@pytest.mark.parametrize(
    ("before", "after", "message"),
    [
        ('id = "deadline-5"', 'id = "baseline"', "duplicate"),
        ('id = "deadline-5"', 'id = "../escape"', "case ID"),
        (
            "buyer_deadline = 5, seller_deadline = 5",
            "buyer_deadline = 0, seller_deadline = 0",
            "positive integer",
        ),
        (
            "buyer_deadline = 5, seller_deadline = 5",
            "buyer_deadline = 5, seller_deadline = 10",
            "equal",
        ),
        ("master_seed = 123", "master_seed = -1", "unsigned"),
        ('name = "beta", value = 0.25', 'name = "beta", value = 0', "beta"),
        ('name = "beta", value = 0.25', 'name = "seed", value = 1', "unsupported"),
        (
            "buyer_reservation_price = 85, seller_reservation_price = 45",
            "buyer_reservation_price = 86, seller_reservation_price = 45",
            "same positive",
        ),
    ],
)
def test_invalid_experiment_configuration(mini_plan, before, after, message) -> None:
    mini_plan.write_text(
        mini_plan.read_text(encoding="utf-8").replace(before, after), encoding="utf-8"
    )
    with pytest.raises(ValueError, match=message):
        load_experiment_plan(mini_plan)


def test_implicit_strategy_defaults_reuse_baseline(mini_plan) -> None:
    baseline = mini_plan.with_name("tournament.toml")
    text = baseline.read_text(encoding="utf-8").split(
        "[strategy_parameters.fast_conceder]"
    )[0]
    baseline.write_text(text, encoding="utf-8")
    plan = load_experiment_plan(mini_plan)
    assert len(plan.unique_cases) == 22


def test_small_execution_reuses_configurations_and_preserves_undefined_fairness(
    mini_plan, tmp_path, capsys
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    args = [
        "experiments",
        "--config",
        str(mini_plan),
        "--group",
        "E01",
        "--group",
        "E03",
        "--group",
        "E06",
        "--group",
        "E07",
    ]
    assert main([*args, "--output", str(first)]) == 0
    assert main([*args, "--output", str(second)]) == 0
    assert "unique sessions: 192/192" in capsys.readouterr().out
    manifest = json.loads((first / "experiments_manifest.json").read_bytes())
    assert manifest["configuration_count"] == 6 and manifest["reused_sessions"] == 96
    totals = manifest["unique_totals"]
    assert totals["agreements"] + totals["disagreements"] == 192
    assert totals["agent_utility_all_n"] == 384
    raw_counts = sum(
        entry["completed_sessions"] for entry in manifest["configurations"].values()
    )
    assert raw_counts == 192
    overlaps = {
        row["case_id"]: row for row in _read_csv(first / "overlap_sensitivity.csv")
    }
    assert overlaps["overlap-infeasible"]["agreements"] == "0"
    assert int(overlaps["overlap-boundary"]["agreements"]) > 0
    assert (
        overlaps["overlap-boundary"]["fairness_mean"]
        == overlaps["overlap-infeasible"]["fairness_mean"]
        == ""
    )
    traces = json.loads((first / "tit_for_tat_analysis.json").read_bytes())[
        "tft-traces"
    ]
    assert (
        traces["failed_with_constant_quotes_and_target_one"]
        == traces["failed_self_play_sessions"]
        == 2
    )
    for name in manifest["tables"]:
        assert (first / name).read_bytes() == (second / name).read_bytes()
    assert (
        first / "runs" / "baseline" / "raw" / "tournament_sessions.csv"
    ).read_bytes() == (
        second / "runs" / "baseline" / "raw" / "tournament_sessions.csv"
    ).read_bytes()


def test_execution_failure_is_explicit(
    mini_plan, tmp_path, monkeypatch, capsys
) -> None:
    def broken(_config):
        raise RuntimeError("controlled failure")

    monkeypatch.setattr(runner, "run_tournament", broken)
    output = tmp_path / "failure"
    assert (
        main(
            [
                "experiments",
                "--config",
                str(mini_plan),
                "--group",
                "E01",
                "--output",
                str(output),
            ]
        )
        == 1
    )
    assert "controlled failure" in capsys.readouterr().err
    manifest = json.loads((output / "experiments_manifest.json").read_bytes())
    assert manifest["status"] == "failed" and manifest["execution_errors"] == 1
    assert manifest["completed_unique_sessions"] == 0


def test_headless_plotting_and_missing_values(mini_plan, tmp_path) -> None:
    pytest.importorskip("matplotlib")
    from PIL import Image

    from negotiation_tournament.visualization import plot_number

    output = tmp_path / "data"
    assert (
        main(
            [
                "experiments",
                "--config",
                str(mini_plan),
                "--group",
                "E03",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert main(["visualize", "--input", str(output)]) == 0
    figures = output / "figures"
    manifest = json.loads((figures / "figure_manifest.json").read_bytes())
    assert manifest["backend"] == "Agg" and len(manifest["figures"]) == 3
    for artifact in manifest["figures"]:
        with Image.open(figures / artifact["png"]) as image:
            assert image.size == tuple(
                round(value * 300) for value in artifact["size_inches"]
            )
            assert image.info["dpi"] == pytest.approx((300, 300), abs=0.01)
        assert (figures / artifact["pdf"]).read_bytes().startswith(b"%PDF")
        assert artifact["sources"] and artifact["cases"]
    assert math.isnan(plot_number("")) and math.isnan(plot_number(None))
    with pytest.raises(ValueError, match="non-finite"):
        plot_number("nan")


def test_bad_cli_inputs(tmp_path, capsys) -> None:
    assert main(["experiments", "--config", str(CONFIG), "--group", "E99"]) == 2
    assert "unknown experiment groups" in capsys.readouterr().err
    pytest.importorskip("matplotlib")
    assert main(["visualize", "--input", str(tmp_path)]) == 2
    assert "Could not render figures" in capsys.readouterr().err


def test_complete_figure_inventory_from_small_plan(mini_plan, tmp_path) -> None:
    pytest.importorskip("matplotlib")
    output = tmp_path / "small"
    assert (
        main(["experiments", "--config", str(mini_plan), "--output", str(output)]) == 0
    )
    assert main(["visualize", "--input", str(output)]) == 0
    figures = output / "figures"
    manifest = json.loads((figures / "figure_manifest.json").read_bytes())
    entries = manifest["figures"]
    assert len(entries) == len({row["figure"] for row in entries}) == 20
    assert {row["group"] for row in entries} == set(GROUPS)
    assert {path.name for path in figures.glob("*.png")} == {
        row["png"] for row in entries
    }
    assert {path.name for path in figures.glob("*.pdf")} == {
        row["pdf"] for row in entries
    }
    trajectory = next(row for row in entries if row["group"] == "E07")
    assert len(set(trajectory["session_ids"])) == 4
    with (output / "seed_robustness.csv").open(newline="", encoding="utf-8") as file:
        seed_rows = list(csv.DictReader(file))
    assert all(row["master_seed_runs"] == "5" for row in seed_rows)
