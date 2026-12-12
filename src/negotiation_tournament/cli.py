"""Command-line entry point for the negotiation tournament."""

import argparse
from collections.abc import Sequence
from importlib.metadata import version


def main(argv: Sequence[str] | None = None) -> int:
    """Display project information and return the process status."""
    parser = argparse.ArgumentParser(
        prog="negotiation-tournament",
        description="Automated Negotiation Tournament",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version('negotiation-tournament')}",
    )
    parser.parse_args(argv)
    parser.print_help()
    return 0
