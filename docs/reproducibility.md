# Reproducibility guide

The package declares Python 3.11 or newer. Phase 08 was tested locally
on Windows 10 build 19045 with CPython 3.13.16. Python 3.11 was unavailable
in the validation environment, so its compatibility was not tested.

## Set up a fresh environment

Run from the repository root in PowerShell. Use an unused environment path.

```powershell
python -m venv results/phase08-venv
$python = ".\results\phase08-venv\Scripts\python.exe"
$cli = ".\results\phase08-venv\Scripts\negotiation-tournament.exe"
$ruff = ".\results\phase08-venv\Scripts\ruff.exe"
& $python -m pip install -e .
& $python -m pip install -e ".[dev]"
& $python -m pip install -c configs/constraints-windows-py313.txt -e ".[dev,analysis]"
& $python -m pip check
& $python -m pip list --format=freeze
& $cli --help
& $cli --version
```

Core installation has no runtime dependencies. The development extra
adds pytest, Ruff, and coverage.py. The optional analysis extra provides
Matplotlib and its dependencies. The snapshot pins the Windows CPython
3.13 tools and resolved analysis dependencies. It leaves the pip
frontend and isolated setuptools build environment separate. On another
platform or Python version use `pip install -e ".[dev,analysis]"` without
the Windows snapshot. Figure fonts and rendering can depend on the
environment.

## One-command verification

```powershell
& $python scripts/verify_project.py --reference results --output results/p08
```

`--reference results` expects verified `phase05`, `phase06`, and `phase07`
subdirectories. On a fresh checkout omit `--reference` to generate both
sets, with the reference under the new output directory. The script runs
pip check, CLI probes, both demonstrations, all tests with branch
instrumentation, Ruff, the full pipeline, and the independent verifier.
It exits 0 on success and 1 for a failed check. Use a new output directory
for every run. Generated results and coverage artifacts are ignored by
Git and must be reproduced locally.

## Individual commands

```powershell
& $python scripts/demo_negotiation.py
& $python scripts/demo_strategies.py
& $cli tournament --config configs/tournament.toml --output results/phase05
& $cli evaluate --input results/phase05 --output results/phase06
& $cli experiments --config configs/experiments.toml --output results/phase07
& $cli visualize --input results/phase07
& $python scripts/verify_experiments.py --input results/phase07 --phase05 results/phase05 --phase06 results/phase06
& $python -m pytest --basetemp ".pytest_cache/p08-$([guid]::NewGuid().ToString('N'))"
& $ruff check .
New-Item -ItemType Directory -Force results/phase08-coverage | Out-Null
$env:COVERAGE_FILE = (Join-Path $PWD "results/phase08-coverage/.coverage")
& $python -m coverage run --branch --source=negotiation_tournament -m pytest --basetemp ".pytest_cache/p08-cov-$([guid]::NewGuid().ToString('N'))"
& $python -m coverage report -m
& $python -m coverage json -o results/phase08-coverage/coverage.json
```

The tournament produces raw records, complete histories, and a manifest.
The evaluator produces overall and grouped tables. Experiments produce
per-configuration raw/evaluation files and case-level summaries, followed
by the figure pairs and figure manifest. The verification directory
also contains `coverage.json` and `artifact_verification.json`.

Seeds derive from SHA-256 over the scenario identifier, master seed,
repetition, and role. Scientific files use stable ordering. SHA-256
comparisons of raw and evaluated outputs account for different output
paths in manifests and the dependent raw-manifest digests, after
checking those digests against their files. Phase 08 adds a
`table_sha256` integrity field to the experiment manifest. Earlier
manifests remain readable and comparison verifies the underlying tables
directly. The figure comparison checks source hashes, PNG dimensions, DPI,
decoded pixels, and PDF page dimensions. It permits different file
metadata.

If pytest reports Windows temp-directory access errors, use a unique
workspace-local `--basetemp` as shown above. If visualization cannot
import Matplotlib, install the analysis extra in the interpreter used
by the CLI. If visual or scientific hashes differ, inspect the input
configuration, manifest, Python and dependency versions before comparing
the result sets. See [limitations](limitations.md).
