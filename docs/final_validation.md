# Phase 08 final software validation

The audit started on clean `main` at
`724fae9c07368fb35bb92cd48364edec327c6b95` (Phase 07). The review covered
package and CLI entry points, domain and policy APIs, private-information
boundaries, round handling, random stream ownership, artifact schemas,
configurations, tests, scripts, documentation, and ignore rules.

## Audit findings

| Severity | Finding | Disposition |
| --- | --- | --- |
| Critical | No critical software or scientific defect identified in the tested workflow. | Complete pipeline and independent audit passed. |
| Major | A changed comparative table could be plotted as if it were the original experiment output. | New experiment manifests store table SHA-256 digests. Visualization verifies the digests before rendering. Regression tests cover missing and changed input. Legacy manifests remain readable. |
| Major | The independent verifier previously concentrated on overall metrics and sampled seed histories. | Extended it to all configurations' CSV/JSON parity and chronological histories, and to conditional and unconditional means, strategy/role/starting-role denominators, self-play, feasibility, and per-session undefined fairness. |
| Minor | Malformed raw files, inconsistent manifest counts, unknown CLI commands, and file-versus-directory output errors lacked focused end-to-end checks. | Added regression tests. Export errors use a software-error exit and leave an existing destination file intact. |
| Informational | The simulation runs in one process. Its round limit cannot forcibly interrupt a non-returning policy. | Documented in [limitations](limitations.md). |
| Informational | Python 3.11 was unavailable locally. | The supported minimum remains declared as 3.11. Only 3.13.16 was tested here. |

These changes preserve strategy behavior, the protocol, the metric
definitions, and the experiment configuration. The integrity field adds
metadata only. All previous scientific data reproduced.

## Environment and dependencies

Windows 10 x64, build 19045, CPython 3.13.16, and pip 26.2.1.
The clean editable environment was created under `results/phase08-venv`.
The original `.venv` was preserved. Core installation, development extras,
analysis extras, and the constrained editable reinstall succeeded.
`pip check` reported `No broken requirements found.` Core import and
the CLI worked with the optional packages absent.

The installed project was `negotiation-tournament==0.1.0`.
The [dependency snapshot](../configs/constraints-windows-py313.txt)
records each resolved development and analysis package. Direct validation
tools were pytest 9.2.0, Ruff 0.17.7, coverage.py 7.18.0, and Matplotlib
3.11.2. The snapshot is specific to the tested platform and interpreter.

## Regression and coverage

The full suite collected and passed **203 tests** (195 existing and 8 new)
in 32.97 seconds. The instrumented run passed the same 203 tests in 82.33
seconds. Both runs had zero failures, skips, or warnings. Ruff reported
`All checks passed!`. Both demos and the CLI help and version checks also
passed.

Coverage.py measured all 23 modules in the package with branch
instrumentation. It covered **1,524/1,602 lines (95.13%)** and
**461/536 branches (86.01%)**. The terminal report's combined score was
93%. No package-module exclusions were added. Scripts and tests are
outside the package coverage scope. The JSON report with missed lines
and branches is `results/p08/coverage-final.json`.

| Module | Line % | Branch % |
| --- | ---: | ---: |
| `__init__` | 100.00 | — |
| `agents` | 97.56 | 50.00 |
| `cli` | 89.17 | 83.33 |
| `domain` | 100.00 | 100.00 |
| `evaluation` | 88.66 | 81.03 |
| `evaluation_export` | 100.00 | 100.00 |
| `experiment_analysis` | 100.00 | 94.64 |
| `experiment_config` | 89.42 | 76.09 |
| `experiments` | 96.47 | 86.36 |
| `metrics` | 97.14 | 90.91 |
| `protocol` | 93.98 | 82.14 |
| `scenario` | 100.00 | — |
| `strategies.__init__` | 100.00 | — |
| `strategies.base` | 96.49 | 91.67 |
| `strategies.fast_conceder` | 100.00 | — |
| `strategies.random_strategy` | 100.00 | 100.00 |
| `strategies.slow_conceder` | 100.00 | — |
| `strategies.tit_for_tat` | 100.00 | 100.00 |
| `tournament` | 100.00 | 100.00 |
| `tournament_config` | 92.31 | 78.12 |
| `tournament_export` | 100.00 | 100.00 |
| `utility` | 94.74 | 75.00 |
| `visualization` | 97.36 | 90.43 |

Remaining gaps include malformed input variants in evaluation and experiment
configuration, rare export failures, and unusual CLI and protocol error
branches. Malformed CSV and JSON, manifest counts, corrupt figure inputs,
and inaccessible output types have dedicated tests. The one-round,
stale-offer, equality, infeasibility, and seeded isolation checks remain
in the existing suite.

## Scientific reproducibility

The fresh environment rebuilt the default tournament, evaluation,
complete experiment suite, and all figures under `results/p08`.
The baseline had 480 completed sessions in 16 ordered matchups,
450 agreements, 30 deadline expirations, and zero execution errors.
Independent Decimal calculations confirmed the agreement rate of
93.75%, unconditional mean agent utility 0.3515625, mean rounds to
agreement 12.071111111111112, and mean fairness 0.8372509189310076.

| Phase 07 check | Observed |
| --- | ---: |
| Groups / cases / distinct configurations | 8 / 30 / 22 |
| Completed unique sessions | 10,560 |
| Reused session references | 3,840 |
| Agreements / disagreements | 8,584 / 1,976 |
| Execution errors | 0 |
| Defined / undefined fairness | 8,464 / 2,096 |
| Zero-gain agreements with undefined fairness | 120 |

The infeasible case had zero agreements. Every observed agreement
respected both reservations. Disagreements had zero utility. The SHA-256
comparison matched the raw CSV and detailed JSON, all per-configuration
evaluation tables, case summaries, trace analysis, and scientific
findings. Manifest comparison normalizes output paths and their dependent
hashes after verification. The new table-digest field was checked against
the data and is the only experiment manifest schema addition.

All 20 regenerated plots were opened using five contact sheets. The
inspection checked labels, legends, scales, overlap, and missing values.
All 20 PNG/PDF pairs passed source-hash, decoded PNG content, 300 DPI,
pixel-size, and PDF page-size checks. The machine-readable audit is
`results/p08/artifact_verification.json`.

The experiments use synthetic data. Tit-for-Tat's self-play failure is
reported as observed, and no universal ranking or statistical significance
is inferred. Gain-based Jain fairness describes positive monetary gains.
This project uses Python, setuptools, pytest, Ruff, coverage.py,
Matplotlib, and their declared dependencies. AI assistance was used for
implementation, documentation, and validation scripting. The recorded
academic disclosure remains Phase 09 work.

The [requirements matrix](requirements_traceability.md) documents the
validated software requirements. The final academic report and ten-minute
demonstration remain pending.

Tracked and untracked whitespace checks passed. Git emitted LF-to-CRLF
conversion warnings. No critical validation blockers remain.
