"""Command-line entry point for the negotiation tournament."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

from .evaluation import load_evaluation_input
from .evaluation_export import display, export_evaluation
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
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    if args.command == "evaluate":
        return _run_evaluation(args.input, args.output)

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
