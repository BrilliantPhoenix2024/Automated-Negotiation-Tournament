"""Publish evaluation tables and descriptive Markdown using validated inputs."""

import csv
import math
import platform
from importlib.metadata import version
from pathlib import Path
from typing import TextIO

from .evaluation import EvaluationInput
from .metrics import Evaluation
from .tournament_export import _atomic_write, _write_json


def _csv(path: Path, rows: list[dict]) -> None:
    def write(stream: TextIO) -> None:
        writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    _atomic_write(path, write)


def display(value: float | None, digits: int = 6) -> str:
    return "undefined" if value is None else f"{value:.{digits}f}"


def _best(rows: list[dict], key: str, *, lower: bool = False) -> str:
    defined = [row for row in rows if row[key] is not None]
    if not defined:
        return "undefined"
    best = (min if lower else max)(row[key] for row in defined)
    tied = [
        row["strategy"]
        for row in defined
        if math.isclose(row[key], best, rel_tol=1e-12, abs_tol=1e-12)
    ]
    return f"{', '.join(tied)} ({display(best)})"


def _table(headers: tuple[str, ...], rows) -> str:
    return "\n".join(
        "| " + " | ".join(map(str, row)) + " |"
        for row in (headers, ("---",) * len(headers), *rows)
    )


def render_summary(result: Evaluation) -> str:
    overall = result.overall
    strategies = result.strategies
    strategy_table = _table(
        (
            "Strategy",
            "Sessions",
            "Participations",
            "Agreement %",
            "Mean utility, all",
            "Mean utility, agreed",
            "Mean agreement rounds",
            "Mean fairness",
        ),
        [
            (
                row["strategy"],
                row["sessions"],
                row["agent_utility_all_n"],
                display(row["agreement_percent"], 2),
                display(row["agent_utility_all_mean"]),
                display(row["agent_utility_agreed_mean"]),
                display(row["rounds_to_agreement_mean"]),
                display(row["fairness_mean"]),
            )
            for row in strategies
        ],
    )
    role_table = _table(
        ("Strategy", "Role", "Sessions", "Agreement %", "Mean own utility, all"),
        [
            (
                row["strategy"],
                row["role"],
                row["sessions"],
                display(row["agreement_percent"], 2),
                display(row["agent_utility_all_mean"]),
            )
            for row in result.roles
        ],
    )
    start_table = _table(
        (
            "Opener",
            "Sessions",
            "Agreement %",
            "Mean buyer utility",
            "Mean seller utility",
            "Mean agreement rounds",
            "Mean fairness",
        ),
        [
            (
                row["starting_role"],
                row["sessions"],
                display(row["agreement_percent"], 2),
                display(row["buyer_utility_all_mean"]),
                display(row["seller_utility_all_mean"]),
                display(row["rounds_to_agreement_mean"]),
                display(row["fairness_mean"]),
            )
            for row in result.starting_roles
            if row["strategy"] is None
        ],
    )
    disagreements = [
        f"- {row['buyer_strategy']} as buyer vs {row['seller_strategy']} as seller: "
        f"{row['disagreements']} of {row['sessions']} sessions."
        for row in result.matchups
        if row["disagreements"]
    ]
    return "\n".join(
        [
            "# Negotiation evaluation",
            "",
            f"{overall['agreements']} of {overall['sessions']} sessions reached agreement "
            f"({display(overall['agreement_percent'], 2)}%). Mean agreement rounds were "
            f"{display(overall['rounds_to_agreement_mean'])} and mean defined fairness was "
            f"{display(overall['fairness_mean'])}.",
            "",
            "## Strategy comparisons",
            "",
            strategy_table,
            "",
            f"- Highest agreement rate (percent): {_best(strategies, 'agreement_percent')}.",
            f"- Highest unconditional utility: {_best(strategies, 'agent_utility_all_mean')}.",
            f"- Highest conditional utility: {_best(strategies, 'agent_utility_agreed_mean')}.",
            f"- Fewest agreement rounds: {_best(strategies, 'rounds_to_agreement_mean', lower=True)}.",
            f"- Highest defined fairness: {_best(strategies, 'fairness_mean')}.",
            "",
            "Read the columns together. Conditional utility and speed describe successful sessions; "
            "unconditional utility includes disagreement zeros. Fairness measures the division of "
            "monetary gains and can favor different outcomes from individual utility.",
            "",
            "## Observed role and opening-order differences",
            "",
            role_table,
            "",
            start_table,
            "",
            "Role comparisons reflect both bargaining position and the outcomes of the sessions "
            "in which that strategy filled the role. The starting-role table reports descriptive "
            "differences for this schedule.",
            "",
            "## Matchups with disagreements",
            "",
            *(disagreements or ["No disagreements occurred."]),
            "",
            "These observations come from one synthetic scenario. Repetitions of a deterministic "
            "matchup under identical opening conditions repeat the same decisions. Broader "
            "comparisons require additional scenarios.",
            "",
        ]
    )


def export_evaluation(
    directory: Path, source: EvaluationInput, result: Evaluation
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "evaluation_manifest.json"
    manifest = {
        "evaluation_schema_version": 1,
        "metric_definition_version": "gain-jain-v1",
        "status": "incomplete",
        "input_configuration": source.manifest["configuration"],
        "input_tournament_schema_version": source.manifest["schema_version"],
        "input_file_sha256": source.hashes,
        "histories_verified": source.histories_verified,
        "expected_session_count": source.manifest["expected_session_count"],
        "completed_session_count": result.overall["sessions"],
        "agreements": result.overall["agreements"],
        "disagreements": result.overall["disagreements"],
        "execution_errors": source.manifest["execution_errors"],
        "undefined_metrics": {
            "session_fairness": result.overall["fairness_undefined_sessions"],
            "agreement_fairness": result.overall["fairness_undefined_agreements"],
            "session_buyer_gain": result.overall["disagreements"],
            "session_seller_gain": result.overall["disagreements"],
            "empty_group_metrics": {
                name: {
                    key: sum(row[key] is None for row in rows)
                    for key in result.overall
                    if any(row[key] is None for row in rows)
                }
                for name, rows in (
                    ("overall", [result.overall]),
                    ("matchup", result.matchups),
                    ("strategy", result.strategies),
                    ("role", result.roles),
                    ("starting_role", result.starting_roles),
                )
            },
        },
        "software": {
            "python": platform.python_version(),
            "package": version("negotiation-tournament"),
            "input_python": source.manifest["python_version"],
            "input_package": source.manifest["package_version"],
        },
        "reproducibility": "Stable input and group order. No timestamps or output path.",
    }
    _write_json(manifest_path, manifest)
    _csv(
        directory / "session_metrics.csv",
        [
            {
                "session_id": item.record.session_id,
                "buyer_strategy": item.record.buyer_strategy,
                "seller_strategy": item.record.seller_strategy,
                "starting_role": item.record.starting_role,
                "agreed": item.record.agreed,
                "rounds": item.record.rounds,
                "buyer_utility": item.record.buyer_utility,
                "seller_utility": item.record.seller_utility,
                "buyer_gain": item.buyer_gain,
                "seller_gain": item.seller_gain,
                "fairness": item.fairness,
            }
            for item in result.sessions
        ],
    )
    _write_json(directory / "overall_metrics.json", result.overall)
    for name, rows in (
        ("matchup", result.matchups),
        ("strategy", result.strategies),
        ("role", result.roles),
        ("starting_role", result.starting_roles),
    ):
        _csv(directory / f"{name}_metrics.csv", rows)
    summary = render_summary(result)
    _atomic_write(
        directory / "evaluation_summary.md", lambda stream: stream.write(summary)
    )
    manifest["status"] = "completed"
    _write_json(manifest_path, manifest)
