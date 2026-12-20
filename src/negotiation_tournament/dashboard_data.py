"""Read-only tournament views and in-memory live runs."""

import csv
from io import StringIO
from pathlib import Path

from .evaluation import load_evaluation_input
from .metrics import evaluate
from .tournament import run_tournament

NAMES = {
    "fast_conceder": "Fast Conceder",
    "slow_conceder": "Slow Conceder",
    "tit_for_tat": "Tit-for-Tat",
    "random": "Random",
}
FILES = (
    "tournament_manifest.json",
    "tournament_sessions.csv",
    "tournament_details.json",
)


def fingerprint(directory: Path):
    stamps = []
    for name in FILES:
        try:
            stat = (directory / name).stat()
        except FileNotFoundError:
            stamps.append(None)
        else:
            stamps.append((stat.st_mtime_ns, stat.st_size, stat.st_ino))
    return directory, tuple(stamps)


def load_results(directory: Path):
    source = load_evaluation_input(directory)
    return source.config, source.records


def live(config):
    run = run_tournament(config)
    if not run.completed or len(run.records) != config.session_count:
        reason = run.errors[0].message if run.errors else "Incomplete schedule"
        raise ValueError(
            f"Tournament stopped after {len(run.records)} sessions. {reason}"
        )
    return config, run.records


def cohort(records, buyer=None, seller=None, starter=None):
    selected = tuple(
        r
        for r in records
        if (not buyer or r.buyer_strategy == buyer)
        and (not seller or r.seller_strategy == seller)
        and (not starter or r.starting_role.value == starter)
    )
    return evaluate(selected, tuple(NAMES))


def explorer(sessions):
    return [
        {
            "Session ID": str(r.session_id),
            "Buyer": NAMES[r.buyer_strategy],
            "Seller": NAMES[r.seller_strategy],
            "Starting role": r.starting_role.value,
            "Agreed": r.agreed,
            "Agreed price": r.agreed_price,
            "Rounds": r.rounds,
            "Buyer utility": r.buyer_utility,
            "Seller utility": r.seller_utility,
            "Termination reason": r.termination_reason.value,
        }
        for item in sessions
        for r in (item.record,)
    ]


def csv_download(rows):
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")
