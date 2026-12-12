# Negotiation metrics and comparative evaluation

The course requires agreement rate, average utility, rounds to agreement,
and fairness. The report's choice to separate conditional and unconditional
means, use participation-weighted strategy utilities, and measure fairness
with Jain's index over monetary gains defines this project's evaluation.

```mermaid
flowchart LR
    R[Raw tournament results] --> V[Input validation]
    V --> S[Session metrics]
    S --> G[Grouped aggregation]
    G --> C[Comparative results]
```

## Input validation

Provide a complete Phase 05 manifest and at least one of the raw CSV and
detailed JSON exports. The loader reconstructs the configured schedule and
checks the schema, status, counts, session and participant identifiers,
seeds, order, and record fields. It compares both formats when present.
Each successful session must have a feasible price and both utilities must
match the original functions to within an absolute or relative tolerance
of `1e-12`. A disagreement must have no agreed price and two zero
utilities. The loader verifies terminal reasons and offer-round counts
against the deadlines. When detailed JSON is present it also checks
message order, routing, proposal feasibility, and the final reply's
reference and accepted price. The evaluation manifest records whether
history was verified. Invalid or incomplete input fails the whole
evaluation, with execution errors kept separate from disagreements.

## Definitions and sample counts

For `N` unique completed negotiations and `A` agreements, agreement
rate is `A/N` and the percentage is `100A/N`. An empty group has an
undefined rate. Deadline expiration and explicit rejection count as
disagreements.

For each role, unconditional mean utility is the sum of its utilities
divided by the number of applicable participations, including zeros on
disagreements. The conditional mean uses only participations in agreed
sessions. Combined utility pools the selected buyer and seller
participations. Joint utility is the mean of the sum of both utilities for
each unique selected session, even in a role-specific group. Each mean
reports its denominator. A mean for an empty sample is undefined.

Mean rounds to agreement is the sum of offer-round counts for agreements
divided by `A`. The distribution also reports median and range.
Mean rounds to termination includes all completed sessions. A final
acceptance or rejection does not add a round.

For an agreement at price `p`, buyer gain is `g_b = R_b - p` and seller
gain is `g_s = p - R_s`. Gain-based Jain fairness is
`J = (g_b + g_s)^2 / [2(g_b^2 + g_s^2)]`. Values lie between 0.5 for all positive
gain going to one side and 1 for an equal split. The implementation scales
both gains by the larger one before squaring to avoid overflow or
underflow. A materially out-of-range index or any negative or non-finite
gain is an error. A disagreement has no gains or fairness. When both gains
are zero, fairness is undefined. Fairness statistics summarize only valid,
defined values and report the excluded agreement and session counts.
Equal monetary gains can correspond to different normalized utilities.

## Groups

Overall and ordered-matchup summaries count each session once. A strategy
summary counts each session in which that strategy appears, including
self-play once for session-based statistics. A self-play session supplies
two own-utility observations to the combined strategy mean, one per role.
Role groups select only that strategy's buyer or seller participations.
Starting-role groups report all buyer-first and seller-first sessions, and
break each subset down by strategy.

## Output schema, version 1

| File | Content |
| --- | --- |
| `session_metrics.csv` | Session ID, strategies, opener, outcome, rounds, role utilities, gains, and fairness. |
| `overall_metrics.json` | Overall totals, termination counts, rates, utility means and counts, round statistics, and fairness statistics. |
| `matchup_metrics.csv` | One row per ordered buyer–seller pairing. |
| `strategy_metrics.csv` | One row per strategy, with unique-session and participation counts. |
| `role_metrics.csv` | One row per strategy and agent role. |
| `starting_role_metrics.csv` | One row per opener overall and one per opener and strategy. An empty strategy field denotes the overall opener row. |
| `evaluation_manifest.json` | Input configuration and SHA-256 hashes, schema and definition versions, counts, undefined metrics, and software versions. |
| `evaluation_summary.md` | Descriptive strategy comparisons, role and opener summaries, and disagreement matchups. |

Utility fields use `buyer`, `seller`, `agent` (combined participations),
or `joint`, followed by `utility_all` or `utility_agreed`. The suffix
`_n` records sample size and `_mean` the mean. Distribution fields use
`_median`, `_min`, and `_max` as applicable. Undefined numeric values
are JSON `null` or empty CSV cells. Data are written in stable order
without timestamps, elapsed durations, or the evaluation output path.
The evaluation publishes a completed manifest after the tables and summary
are written. Generated outputs under `results/` are ignored by Git.

## Reproduction

From the repository root in PowerShell, with the package installed:

```powershell
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml
.\.venv\Scripts\negotiation-tournament.exe evaluate --input results/phase05 --output results/phase06
.\.venv\Scripts\negotiation-tournament.exe evaluate --input results/phase05 --output results/phase06-repeat
Get-FileHash results/phase06/*, results/phase06-repeat/*
```

The evaluation CLI exits with 0 for success, 2 for invalid inputs or
arguments, and 1 for evaluation or export errors.

## Observed results for the default synthetic scenario

450 of 480 sessions reached agreement (93.75%). All 30 disagreements
were deadline expirations in Tit-for-Tat self-play. Mean rounds to
agreement were 12.071111 (median 14, range 1–19). Mean rounds to
termination were 12.566667. Mean defined fairness was 0.837251
(median 0.851093, range 0.501366–0.999997). Fairness was defined for
all 450 agreements and undefined for the 30 disagreements.

| Utility mean | All sessions | Agreements only |
| --- | ---: | ---: |
| Buyer | 0.347155 | 0.370298 |
| Seller | 0.355970 | 0.379702 |
| Per participation | 0.351563 | 0.375000 |
| Joint | 0.703125 | 0.750000 |

Fast Conceder, Slow Conceder, and Random tied at 100% in the unique-session
strategy groups. Slow Conceder had the highest unconditional participation
utility (0.419207) and the highest defined fairness (0.847680). Tit-for-Tat
had the highest conditional utility (0.531650) and an 85.71% session
agreement rate. Random reached agreement in the fewest rounds on average
(9.580952) and had the lowest unconditional utility (0.253349).

All four strategies had slightly higher mean own utility as sellers.
Both opening groups agreed in 225 of 240 sessions. The opening side earned
the higher mean utility within each group. Seller-first agreements were
slightly faster on average (11.933333 vs 12.208889), while buyer-first
agreements had slightly higher defined fairness (0.839224 vs 0.835278).

An independent Decimal recomputation from raw prices and reservations
verified the mandatory metrics and their group denominators. All eight
output files matched byte for byte across repeated evaluations.

The data describe one synthetic scenario. Repetitions of a deterministic
matchup with the same opener repeat the same decisions, and common role
seeds link corresponding stochastic conditions across matchups. The
observed differences establish neither statistical significance nor a
general strategy ranking.
