"""Write raw tournament records and publish the manifest last."""

import csv
import json
import platform
from collections.abc import Callable
from dataclasses import asdict, fields
from importlib.metadata import version
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TextIO

from .tournament import SessionRecord, TournamentRun
from .tournament_config import TournamentConfig

CSV_COLUMNS = tuple(
    field.name for field in fields(SessionRecord) if field.name != "history"
)


def _atomic_write(path: Path, write: Callable[[TextIO], None]) -> None:
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            write(stream)
            stream.close()
            temporary.replace(path)
        finally:
            stream.close()
            temporary.unlink(missing_ok=True)


def _write_json(path: Path, payload: object) -> None:
    def write(stream: TextIO) -> None:
        json.dump(payload, stream, indent=2, allow_nan=False, default=str)
        stream.write("\n")

    _atomic_write(path, write)


def export_tournament(config: TournamentConfig, run: TournamentRun) -> None:
    """Export completed rows and histories, including partial runs on execution errors."""
    directory = config.output_dir
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / "tournament_manifest.json"
    configuration = {
        field.name: getattr(config, field.name)
        for field in fields(config)
        if field.name not in {"domain", "strategy_parameters"}
    }
    configuration["domain"] = asdict(config.domain)
    configuration["strategy_parameters"] = {
        name: dict(options) for name, options in config.strategy_parameters.items()
    }
    manifest = {
        "schema_version": 1,
        "status": "incomplete",
        "configuration": configuration,
        "master_seed": config.master_seed,
        "expected_session_count": run.expected_count,
        "completed_session_count": len(run.records),
        "execution_errors": [asdict(error) for error in run.errors],
        "python_version": platform.python_version(),
        "package_version": version("negotiation-tournament"),
    }
    _write_json(manifest_path, manifest)

    def write_csv(stream: TextIO) -> None:
        writer = csv.DictWriter(stream, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for record in run.records:
            writer.writerow({name: getattr(record, name) for name in CSV_COLUMNS})

    _atomic_write(directory / "tournament_sessions.csv", write_csv)
    _write_json(
        directory / "tournament_details.json",
        [asdict(record) for record in run.records],
    )
    manifest["status"] = "completed" if run.completed else "failed"
    _write_json(manifest_path, manifest)
