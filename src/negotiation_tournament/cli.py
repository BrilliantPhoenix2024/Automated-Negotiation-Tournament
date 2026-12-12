"""Command-line entry point for the negotiation tournament."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from .evaluation import load_evaluation_input
from .evaluation_export import display, export_evaluation
from .experiment_config import ExperimentPlan, load_experiment_plan
from .experiments import run_experiments
from .metrics import evaluate
from .tournament import run_tournament
from .tournament_config import load_config
from .tournament_export import export_tournament


def main(argv: Sequence[str] | None = None) -> int:
    """Dispatch a command and return its process status."""
    parser = argparse.ArgumentParser(
        prog="negotiation-tournament",
        description="Automated Negotiation Tournament",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('negotiation-tournament')}",
    )
    commands = parser.add_subparsers(dest="command")
    tournament = commands.add_parser(
        "tournament", help="run an ordered round-robin tournament"
    )
    tournament.add_argument(
        "--config",
        type=Path,
        default=Path("configs/tournament.toml"),
        help="tournament TOML (default: %(default)s)",
    )
    tournament.add_argument("--output", type=Path, help="override the output directory")
    tournament.add_argument(
        "--repetitions", type=int, help="override repetitions per ordered pairing"
    )
    tournament.add_argument(
        "--master-seed", type=int, help="override the master random seed"
    )
    evaluation = commands.add_parser(
        "evaluate", help="evaluate completed tournament results"
    )
    evaluation.add_argument("--input", type=Path, default=Path("results/phase05"))
    evaluation.add_argument("--output", type=Path, default=Path("results/phase06"))
    experiments = commands.add_parser(
        "experiments", help="run a reproducible experiment plan"
    )
    experiments.add_argument(
        "--config", type=Path, default=Path("configs/experiments.toml")
    )
    experiments.add_argument(
        "--output", type=Path, help="override the plan's output directory"
    )
    experiments.add_argument(
        "--group", action="append", help="run only this group (repeatable)"
    )
    visualize = commands.add_parser(
        "visualize", help="render scientific figures from a completed plan"
    )
    visualize.add_argument("--input", type=Path, default=Path("results/phase07"))
    visualize.add_argument(
        "--output", type=Path, help="default: figures inside the input directory"
    )
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "evaluate":
        return _run_evaluation(args.input, args.output)
    if args.command == "experiments":
        return _run_experiments(args.config, args.output, args.group)
    if args.command == "visualize":
        return _run_visualization(args.input, args.output)

    try:
        config = load_config(args.config)
        overrides = {
            name: value
            for name, value in {
                "output_dir": args.output,
                "repetitions": args.repetitions,
                "master_seed": args.master_seed,
            }.items()
            if value is not None
        }
        if overrides:
            config = replace(config, **overrides)
    except (OSError, ValueError) as error:
        tournament.error(str(error))

    run = run_tournament(config)
    for error in run.errors:
        print(
            f"Session {error.session_id} ({error.buyer_strategy} vs {error.seller_strategy}, "
            f"repetition {error.repetition}): {error.error_type}: {error.message}",
            file=sys.stderr,
        )
    try:
        export_tournament(config, run)
    except (OSError, ValueError) as error:
        print(f"Could not export tournament: {error}", file=sys.stderr)
        return 1
    agreements = sum(record.agreed for record in run.records)
    print(
        f"Completed {len(run.records)}/{run.expected_count} sessions | "
        f"agreements={agreements} | disagreements={len(run.records) - agreements} | "
        f"execution errors={len(run.errors)}"
    )
    print(f"Results: {config.output_dir}")
    return 0 if run.completed else 1


def _run_evaluation(input_dir: Path, output_dir: Path) -> int:
    try:
        source = load_evaluation_input(input_dir)
    except (OSError, ValueError) as error:
        print(f"Invalid evaluation input: {error}", file=sys.stderr)
        return 2
    try:
        result = evaluate(source.records, source.config.strategies)
        export_evaluation(output_dir, source, result)
    except (OSError, ValueError) as error:
        print(f"Could not complete evaluation: {error}", file=sys.stderr)
        return 1
    overall = result.overall
    print(
        f"Agreements: {overall['agreements']}/{overall['sessions']} "
        f"({display(overall['agreement_percent'], 2)}%) | "
        f"mean buyer utility: {display(overall['buyer_utility_all_mean'])} | "
        f"mean seller utility: {display(overall['seller_utility_all_mean'])} | "
        f"mean agreement rounds: {display(overall['rounds_to_agreement_mean'])} | "
        f"mean fairness: {display(overall['fairness_mean'])}"
    )
    print(
        f"{'Strategy':<16} {'Sessions':>8} {'Agree %':>9} {'Utility':>10} {'Rounds':>10} {'Fairness':>10}"
    )
    for row in result.strategies:
        print(
            f"{row['strategy']:<16} {row['sessions']:>8} "
            f"{display(row['agreement_percent'], 2):>9} "
            f"{display(row['agent_utility_all_mean']):>10} "
            f"{display(row['rounds_to_agreement_mean']):>10} "
            f"{display(row['fairness_mean']):>10}"
        )
    print(f"Evaluation: {output_dir}")
    return 0


def _run_experiments(path: Path, output: Path | None, groups: list[str] | None) -> int:
    try:
        plan = load_experiment_plan(path)
        if groups:
            unknown = set(groups) - {case.group for case in plan.cases}
            if unknown:
                raise ValueError(
                    f"unknown experiment groups: {', '.join(sorted(unknown))}"
                )
            plan = ExperimentPlan(
                plan.output_dir,
                tuple(case for case in plan.cases if case.group in groups),
            )
    except (OSError, ValueError) as error:
        print(f"Invalid experiment configuration: {error}", file=sys.stderr)
        return 2
    try:
        manifest = run_experiments(plan, output or plan.output_dir)
    except (OSError, ValueError) as error:
        print(f"Could not complete experiments: {error}", file=sys.stderr)
        return 1
    totals = manifest["unique_totals"]
    print(
        f"Groups: {len(manifest['groups'])} | configurations: {manifest['configuration_count']} | "
        f"unique sessions: {manifest['completed_unique_sessions']}/{manifest['expected_unique_sessions']} | "
        f"reused sessions: {manifest['reused_sessions']} | errors: {manifest['execution_errors']}"
    )
    print(
        f"Validated agreements: {totals['agreements']} | disagreements: {totals['disagreements']} | "
        f"defined fairness: {totals['fairness_n']} | undefined fairness: {totals['fairness_undefined_sessions']}"
    )
    for entry in manifest["configurations"].values():
        for error in entry["errors"]:
            print(
                f"{entry['primary_case']}: {error['type']}: {error['message']}",
                file=sys.stderr,
            )
    print(f"Experiments: {output or plan.output_dir}")
    return 0 if manifest["status"] == "completed" else 1


def _run_visualization(source: Path, output: Path | None) -> int:
    try:
        from .visualization import render_figures
    except ModuleNotFoundError as error:
        if error.name != "matplotlib":
            raise
        print(
            'Install the analysis extra with pip install -e ".[analysis]".',
            file=sys.stderr,
        )
        return 1
    try:
        figures = render_figures(source, output or source / "figures")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Could not render figures: {error}", file=sys.stderr)
        return 2
    print(
        f"Rendered {len(figures)} figures (PNG at 300 DPI and PDF): {output or source / 'figures'}"
    )
    return 0
