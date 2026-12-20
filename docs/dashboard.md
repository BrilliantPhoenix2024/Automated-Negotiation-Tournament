# Interactive dashboard

Install the optional dashboard extra and launch from the repository root
using the [platform instructions](../README.md#interactive-dashboard--streamlit-live-demo).
Python 3.11+ is required. Streamlit serves one local page and Plotly
renders charts in the browser. The core engine uses neither dependency.
After installation, the dashboard needs no external data service.

## Data flow and operating modes

1. `dashboard/app.py` reads the reference TOML with `load_config`.
   Existing Results defaults to `results/phase05`. Relative paths resolve
   from the project root. Select trusted local directories only.
2. `dashboard_data.load_results` calls `load_evaluation_input` for the
   manifest, raw CSV and/or detailed JSON. Both exports must agree when
   present. The loader checks schedule, completion, utilities and any
   supplied histories. Invalid data stops the view. Phase 06 summaries
   alone cannot supply an interactive cohort.
3. Each browser session caches one validated source by path, size, file
   identity and nanosecond modification time. Reload results forces
   revalidation, including after replacements preserving all metadata.
4. Live Tournament replaces only repetition count and master seed on
   the loaded configuration. Quick Demo defaults to 1 repetition,
   Full Baseline to 30. Both use seed 42 in the supplied configuration.
   Run Tournament executes one batch using `run_tournament`. Incomplete
   batches and execution errors are rejected. The last completed batch survives filter reruns
   in memory. A new run clears it before execution. No raw or evaluation
   files are written. Use the CLI for persistent experiments.
5. Buyer, seller and starting role filters intersect before `metrics.evaluate`.
   Its session metrics and summaries feed every card, table and chart.
   `dashboard_charts.py` uses a fixed display order for the four
   baseline strategies. Rows are buyers and columns are sellers.
   The explorer exports the same selection as UTF-8 CSV, with blank
   prices for disagreements. It does not display offer histories.

## Reading the evidence

Agreement percentage is 100 × agreements / completed sessions. Rejections
and deadline expirations count as disagreements. Empty samples show N/A.
Mean and median agreement rounds count offers in successful sessions only.
With zero agreements the rate is zero for a nonempty sample and speed is
undefined. A fast conditional mean can coexist with frequent failure.

Each session contributes once overall and once to each distinct strategy
involved. Never sum strategy totals. Unconditional utility includes both
participations in self-play and zero utility for disagreement. Mean Jain
fairness uses only defined monetary gain pairs. Disagreements and pairs
with both gains zero are undefined. See [evaluation](evaluation_metrics.md).

## Reproduction and checks

Keep the TOML, seed, repetition count and filters with any comparison.
Reset filters before comparing a run with the CLI. From the installed
environment with dev, analysis and dashboard extras, run

```text
python -m pytest -q
python -m ruff check .
```

Check that the Streamlit test runs without a skip. With seed 42 expect
15/16 agreements and 12.266667 mean rounds in Quick Demo. Full Baseline
gives 450/480 and 12.071111. Compare with a separately generated
Phase 06 overall_metrics.json. Filter both roles to Tit-for-Tat for
0/30 agreements and N/A speed. Reset and verify 480 CSV data rows.

## Limits

Phase 10 was tested on Windows with Python 3.13.16. Linux and macOS
execution remains unverified.

Quick Demo does not balance opening roles within each pair. The synthetic
single-price simulation runs sequentially in one process. Deterministic
repetitions do not provide independent observations or significance
tests. The interface limits runs to 100 repetitions and 32-bit unsigned
seeds to bound memory and avoid browser integer precision loss. Large
detailed inputs can still consume substantial memory. Use a local trusted
machine. The directory selector accesses the server filesystem.
