"""Command-line entry point for the negotiation tournament."""

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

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
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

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
