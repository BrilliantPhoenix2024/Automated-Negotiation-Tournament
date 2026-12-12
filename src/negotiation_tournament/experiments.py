"""Execute each distinct configuration once and publish auditable comparisons."""

import hashlib
import platform
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from .evaluation import load_evaluation_input
from .evaluation_export import _csv, export_evaluation
from .experiment_analysis import (
    opening_analysis,
    scientific_findings,
    seed_analysis,
    tit_for_tat_analysis,
)
from .experiment_config import ExperimentCase, ExperimentPlan, scientific_config
from .metrics import Evaluation, evaluate
from .tournament import run_tournament
from .tournament_export import _atomic_write, _write_json, export_tournament


def _case_metadata(case: ExperimentCase) -> dict:
    config = case.config
    return {
        "group": case.group,
        "case_id": case.identifier,
        "label": case.label,
        "question": case.question,
        "configuration_id": case.configuration_id,
        "scenario_id": config.scenario_id,
        "master_seed": config.master_seed,
        "buyer_deadline": config.buyer_deadline,
        "seller_deadline": config.seller_deadline,
        "buyer_reservation_price": config.buyer_reservation_price,
        "seller_reservation_price": config.seller_reservation_price,
        "reservation_overlap": config.buyer_reservation_price
        - config.seller_reservation_price,
        "focus_strategy": case.focus_strategy,
        "parameter_name": case.parameter_name,
        "parameter_value": case.parameter_value,
    }


def _publish_comparisons(
    directory: Path, plan: ExperimentPlan, results: dict[str, Evaluation]
) -> list[str]:
    overall, strategies, matchups, opening, parameters = [], [], [], [], []
    traces = {}
    for case in plan.cases:
        result = results.get(case.configuration_id)
        if result is None:
            continue
        meta = _case_metadata(case)
        overall.append({**meta, **result.overall})
        strategies.extend({**meta, **row} for row in result.strategies)
        matchups.extend({**meta, **row} for row in result.matchups)
        if case.group in ("E04", "E06"):
            opening.extend(opening_analysis(result, meta))
        if case.group == "E07":
            rate = case.config.strategy_parameters.get("tit_for_tat", {}).get(
                "concession_rate", 1.0
            )
            traces[case.identifier] = tit_for_tat_analysis(result, meta, rate)
        if case.group == "E08":
            parameters.extend(
                {**meta, **row}
                for row in result.strategies
                if row["strategy"] == case.focus_strategy
            )
    seed_stats = seed_analysis(overall, strategies, matchups)
    tables = {
        "experiment_summary.csv": overall,
        "strategy_summary.csv": strategies,
        "matchup_summary.csv": matchups,
        "deadline_sensitivity.csv": [row for row in overall if row["group"] == "E02"],
        "overlap_sensitivity.csv": [row for row in overall if row["group"] == "E03"],
        "asymmetry_analysis.csv": [row for row in overall if row["group"] == "E04"],
        "seed_runs.csv": [row for row in overall if row["group"] == "E05"],
        "seed_robustness.csv": seed_stats,
        "starting_role_analysis.csv": opening,
        "parameter_sensitivity.csv": parameters,
    }
    files = []
    for filename, rows in tables.items():
        if rows:
            _csv(directory / filename, rows)
            files.append(filename)
    if traces:
        _write_json(directory / "tit_for_tat_analysis.json", traces)
        files.append("tit_for_tat_analysis.json")
    findings = scientific_findings(
        overall,
        strategies,
        opening,
        seed_stats,
        next(iter(traces.values()), {}),
        parameters,
    )
    _atomic_write(
        directory / "scientific_findings.md", lambda stream: stream.write(findings)
    )
    return [*files, "scientific_findings.md"]


def run_experiments(plan: ExperimentPlan, directory: Path) -> dict:
    """Run distinct configurations sequentially, recording failures and reuse."""
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "experiments_manifest.json"
    expected_references = sum(case.config.session_count for case in plan.cases)
    manifest = {
        "schema_version": 1,
        "status": "incomplete",
        "groups": list(dict.fromkeys(case.group for case in plan.cases)),
        "case_count": len(plan.cases),
        "configuration_count": len(plan.unique_cases),
        "expected_unique_sessions": plan.expected_unique_sessions,
        "expected_case_session_references": expected_references,
        "expected_reused_sessions": expected_references - plan.expected_unique_sessions,
        "software": {
            "python": platform.python_version(),
            "package": version("negotiation-tournament"),
        },
        "reproducibility": {
            "configuration_id": "SHA-256 of sorted compact JSON excluding output directory",
            "session_identity": ["configuration_id", "session_id"],
            "seed_scope": "scenario, master seed, repetition, role; shared across controlled cases",
        },
    }
    _write_json(target, manifest)
    evaluations = {}
    configurations = {}
    for case in plan.unique_cases:
        folder = directory / "runs" / case.identifier
        config = replace(case.config, output_dir=folder / "raw")
        entry = {
            "primary_case": case.identifier,
            "configuration": scientific_config(config),
            "expected_sessions": config.session_count,
            "completed_sessions": 0,
            "status": "failed",
            "errors": [],
            "raw": f"runs/{case.identifier}/raw",
            "evaluation": f"runs/{case.identifier}/evaluation",
        }
        configurations[case.configuration_id] = entry
        try:
            run = run_tournament(config)
            entry["completed_sessions"] = len(run.records)
            entry["errors"] = [
                {
                    "session_id": str(error.session_id),
                    "type": error.error_type,
                    "message": error.message,
                }
                for error in run.errors
            ]
            export_tournament(config, run)
            if not run.completed:
                if not entry["errors"]:
                    entry["errors"].append(
                        {
                            "type": "IncompleteTournament",
                            "message": "session count mismatch",
                        }
                    )
                continue
            source = load_evaluation_input(config.output_dir)
            result = evaluate(source.records, config.strategies)
            export_evaluation(folder / "evaluation", source, result)
            evaluations[case.configuration_id] = result
            entry.update(status="completed", raw_sha256=source.hashes)
        except Exception as error:
            entry["errors"].append(
                {"type": type(error).__name__, "message": str(error)}
            )
    completed = sum(entry["completed_sessions"] for entry in configurations.values())
    validated = sum(result.overall["sessions"] for result in evaluations.values())
    reused = sum(
        configurations[case.configuration_id]["completed_sessions"]
        for case in plan.cases
        if configurations[case.configuration_id]["primary_case"] != case.identifier
        and configurations[case.configuration_id]["status"] == "completed"
    )
    manifest.update(
        completed_unique_sessions=completed,
        validated_unique_sessions=validated,
        reused_sessions=reused,
        execution_errors=sum(len(entry["errors"]) for entry in configurations.values()),
        configurations=configurations,
        cases=[
            {
                **_case_metadata(case),
                "expected_sessions": case.config.session_count,
                "completed_sessions": configurations[case.configuration_id][
                    "completed_sessions"
                ],
                "status": configurations[case.configuration_id]["status"],
                "reuses_case": (
                    configurations[case.configuration_id]["primary_case"]
                    if configurations[case.configuration_id]["primary_case"]
                    != case.identifier
                    else None
                ),
            }
            for case in plan.cases
        ],
        unique_totals={
            name: sum(result.overall[name] for result in evaluations.values())
            for name in (
                "agreements",
                "disagreements",
                "fairness_n",
                "fairness_undefined_sessions",
                "fairness_undefined_agreements",
                "agent_utility_all_n",
            )
        },
    )
    _write_json(target, manifest)
    manifest["tables"] = _publish_comparisons(directory, plan, evaluations)
    manifest["table_sha256"] = {
        name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
        for name in manifest["tables"]
    }
    manifest["status"] = (
        "completed" if len(evaluations) == len(configurations) else "failed"
    )
    _write_json(target, manifest)
    return manifest
