"""Rebuild and compare the complete negotiation project in a new output directory."""

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import sysconfig
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RAW = ("tournament_sessions.csv", "tournament_details.json")
EVALUATED = (
    "session_metrics.csv",
    "overall_metrics.json",
    "matchup_metrics.csv",
    "strategy_metrics.csv",
    "role_metrics.csv",
    "starting_role_metrics.csv",
    "evaluation_summary.md",
)
TABLES = {
    "experiment_summary.csv",
    "strategy_summary.csv",
    "matchup_summary.csv",
    "deadline_sensitivity.csv",
    "overlap_sensitivity.csv",
    "asymmetry_analysis.csv",
    "seed_runs.csv",
    "seed_robustness.csv",
    "starting_role_analysis.csv",
    "parameter_sensitivity.csv",
    "tit_for_tat_analysis.json",
    "scientific_findings.md",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _json(path: Path) -> dict:
    return json.loads(path.read_bytes())


def _hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _run(*command: str, env: dict | None = None) -> None:
    print(subprocess.list2cmdline(command), flush=True)
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def _generate(cli: str, output: Path) -> None:
    _run(
        cli,
        "tournament",
        "--config",
        "configs/tournament.toml",
        "--output",
        str(output / "phase05"),
    )
    _run(
        cli,
        "evaluate",
        "--input",
        str(output / "phase05"),
        "--output",
        str(output / "phase06"),
    )
    _run(
        cli,
        "experiments",
        "--config",
        "configs/experiments.toml",
        "--output",
        str(output / "phase07"),
    )
    _run(cli, "visualize", "--input", str(output / "phase07"))


def _compare_files(first: Path, second: Path, names) -> None:
    for name in sorted(names):
        _require(
            _hash(first / name) == _hash(second / name),
            f"SHA-256 mismatch: {first / name}",
        )


def _raw_and_evaluation(
    reference: Path, rebuilt: Path, raw_dir: str, eval_dir: str
) -> None:
    _compare_files(reference / raw_dir, rebuilt / raw_dir, RAW)
    _compare_files(reference / eval_dir, rebuilt / eval_dir, EVALUATED)
    raw_manifests, eval_manifests = [], []
    for root in (reference, rebuilt):
        raw_path = root / raw_dir / "tournament_manifest.json"
        manifest = _json(raw_path)
        _require(
            manifest["status"] == "completed", f"incomplete raw manifest: {raw_path}"
        )
        manifest["configuration"].pop("output_dir")
        raw_manifests.append(manifest)
        evaluated = _json(root / eval_dir / "evaluation_manifest.json")
        _require(
            evaluated["status"] == "completed",
            f"incomplete evaluation: {root / eval_dir}",
        )
        for name, digest in evaluated["input_file_sha256"].items():
            _require(
                _hash(root / raw_dir / name) == digest,
                f"invalid evaluation input hash: {name}",
            )
        evaluated["input_configuration"].pop("output_dir")
        evaluated["input_file_sha256"].pop("tournament_manifest.json")
        eval_manifests.append(evaluated)
    _require(
        raw_manifests[0] == raw_manifests[1], f"different raw manifests: {raw_dir}"
    )
    _require(
        eval_manifests[0] == eval_manifests[1],
        f"different evaluation manifests: {eval_dir}",
    )


def _verify_figures(root: Path) -> tuple[dict, list[dict]]:
    folder = root / "figures"
    manifest = _json(folder / "figure_manifest.json")
    _require(manifest["backend"] == "Agg", "expected Agg figure backend")
    _require(
        manifest.pop("experiment_manifest_sha256")
        == _hash(root / "experiments_manifest.json"),
        "incorrect figure manifest source hash",
    )
    figures = manifest["figures"]
    _require(
        len(figures) == len({row["figure"] for row in figures}) == 20,
        "expected 20 distinct plots",
    )
    png = {path.name for path in folder.glob("*.png")}
    pdf = {path.name for path in folder.glob("*.pdf")}
    _require(
        png == {row["png"] for row in figures}
        and pdf == {row["pdf"] for row in figures},
        "unexpected PNG or PDF inventory",
    )
    audit = []
    for row in figures:
        name = row["figure"]
        _require(
            bool(row["caption"]) and bool(row["cases"]),
            f"{name}: missing caption or case",
        )
        _require(row["dpi"] == 300, f"{name}: incorrect manifest DPI")
        for filename, digest in row["sources"].items():
            _require(
                _hash(root / filename) == digest,
                f"{name}: source hash mismatch for {filename}",
            )
        with Image.open(folder / row["png"]) as image:
            expected = tuple(round(dimension * 300) for dimension in row["size_inches"])
            _require(
                all(abs(a - b) <= 1 for a, b in zip(image.size, expected, strict=True)),
                f"{name}: incorrect pixel size",
            )
            _require(
                all(abs(v - 300) < 0.02 for v in image.info.get("dpi", (0, 0))),
                f"{name}: incorrect PNG DPI",
            )
            pixels = hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
            dimensions = image.size
        data = (folder / row["pdf"]).read_bytes()
        page = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", data)
        _require(
            data.startswith(b"%PDF") and page is not None, f"{name}: invalid PDF page"
        )
        pdf_points = tuple(float(value) for value in page.groups())
        _require(
            all(
                abs(a - b * 72) < 0.01
                for a, b in zip(pdf_points, row["size_inches"], strict=True)
            ),
            f"{name}: incorrect PDF page size",
        )
        audit.append(
            {
                "figure": name,
                "png_size": dimensions,
                "png_dpi": row["dpi"],
                "pdf_points": pdf_points,
                "decoded_rgb_sha256": pixels,
                "source_sha256": row["sources"],
            }
        )
    return manifest, audit


def _verify_headers(directory: Path, manifest: dict) -> None:
    for name, expected in (
        ("experiment_summary.csv", manifest["case_count"]),
        (
            "strategy_summary.csv",
            sum(
                len(
                    manifest["configurations"][case["configuration_id"]][
                        "configuration"
                    ]["strategies"]
                )
                for case in manifest["cases"]
            ),
        ),
        (
            "matchup_summary.csv",
            sum(
                len(
                    manifest["configurations"][case["configuration_id"]][
                        "configuration"
                    ]["strategies"]
                )
                ** 2
                for case in manifest["cases"]
            ),
        ),
    ):
        with (directory / name).open(newline="", encoding="utf-8") as file:
            count = sum(1 for _ in csv.DictReader(file))
        _require(count == expected, f"{name}: unexpected row count")


def compare(reference: Path, rebuilt: Path) -> list[dict]:
    """Compare deterministic science and rendered content, normalizing output paths."""
    _raw_and_evaluation(reference, rebuilt, "phase05", "phase06")
    first, second = reference / "phase07", rebuilt / "phase07"
    manifests = [_json(root / "experiments_manifest.json") for root in (first, second)]
    for root, manifest in zip((first, second), manifests, strict=True):
        _require(
            manifest["status"] == "completed" and set(manifest["tables"]) == TABLES,
            "incomplete experiment tables",
        )
        hashes = manifest.pop("table_sha256", None)
        if hashes is not None:
            _require(
                hashes == {name: _hash(root / name) for name in TABLES},
                "experiment table hash mismatch",
            )
        _verify_headers(root, manifest)
    _compare_files(first, second, TABLES)
    for identifier, original in manifests[0]["configurations"].items():
        replay = manifests[1]["configurations"][identifier]
        _raw_and_evaluation(first, second, original["raw"], original["evaluation"])
        for root, entry in ((first, original), (second, replay)):
            digest = entry["raw_sha256"].pop("tournament_manifest.json")
            _require(
                digest == _hash(root / entry["raw"] / "tournament_manifest.json"),
                "raw manifest hash mismatch",
            )
    _require(manifests[0] == manifests[1], "scientific experiment manifests differ")
    old_figures, old_content = _verify_figures(first)
    new_figures, new_content = _verify_figures(second)
    _require(
        old_figures == new_figures and old_content == new_content,
        "figure data, dimensions, or rendered content differ",
    )
    print(
        f"Matched scientific exports for {len(manifests[1]['configurations'])} configurations and all {len(new_content)} plots."
    )
    return new_content


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="new directory for generated outputs"
    )
    parser.add_argument(
        "--reference",
        type=Path,
        help="parent of existing phase05, phase06 and phase07 directories",
    )
    arguments = parser.parse_args()
    output = arguments.output.resolve()
    script_dir = Path(sysconfig.get_path("scripts"))
    suffix = ".exe" if os.name == "nt" else ""
    cli = str(script_dir / f"negotiation-tournament{suffix}")
    ruff = str(script_dir / f"ruff{suffix}")
    python = sys.executable
    try:
        output.mkdir(parents=True, exist_ok=False)
        _run(python, "--version")
        _run(python, "-m", "pip", "check")
        _run(cli, "--help")
        _run(cli, "--version")
        _run(python, "scripts/demo_negotiation.py")
        _run(python, "scripts/demo_strategies.py")
        env = dict(os.environ, COVERAGE_FILE=str(output / ".coverage"))
        _run(
            python,
            "-m",
            "coverage",
            "run",
            "--branch",
            "--source=negotiation_tournament",
            "-m",
            "pytest",
            "--basetemp",
            str(output / "pytest"),
            "-p",
            "no:cacheprovider",
            env=env,
        )
        _run(python, "-m", "coverage", "report", "-m", env=env)
        _run(
            python,
            "-m",
            "coverage",
            "json",
            "-o",
            str(output / "coverage.json"),
            env=env,
        )
        _run(ruff, "check", ".", "--no-cache")
        reference = (
            arguments.reference.resolve()
            if arguments.reference
            else output / "reference"
        )
        if arguments.reference is None:
            _generate(cli, reference)
        _generate(cli, output)
        _run(
            python,
            "scripts/verify_experiments.py",
            "--input",
            str(output / "phase07"),
            "--repeat",
            str(reference / "phase07"),
            "--phase05",
            str(reference / "phase05"),
            "--phase06",
            str(reference / "phase06"),
        )
        figures = compare(reference, output)
        (output / "artifact_verification.json").write_text(
            json.dumps({"status": "verified", "figures": figures}, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(f"Project verification failed: {error}", file=sys.stderr)
        return 1
    print(f"Project verification passed: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
