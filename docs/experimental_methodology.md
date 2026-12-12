# Experimental methodology

The course requires a full negotiation tournament and four evaluation
metrics. Phase 07 extends that baseline with a one-factor experimental
design over synthetic price domains. The cases, seed choices, aggregation,
and figures are project-specific.

```mermaid
flowchart LR
    C[Experiment configuration] --> T[Tournament engine]
    T --> E[Evaluation pipeline]
    E --> A[Aggregated data]
    A --> F[Scientific figures]
```

## Plan and research questions

The [experiment plan](../configs/experiments.toml) inherits the committed
[tournament configuration](../configs/tournament.toml). The baseline runs
all 16 ordered buyer–seller combinations, including self-play, with 30
repetitions, balanced opening roles, a 0–100 price domain, reservations
80 and 20, a 20-round limit for each agent, and master seed 42. Every
case retains the baseline settings except for the factor listed below.

| Group | Question and changed factor | Session references |
| --- | --- | ---: |
| E01 | Can the baseline be reproduced? Baseline configuration. | 480 |
| E02 | How does available time matter? Equal limits of 5, 10, 20, 40 rounds. | 1,920 |
| E03 | What happens as the bargaining interval narrows? Reservations 90/10, 80/20, 65/35, 55/45, 50/50, 40/60. | 2,880 |
| E04 | How does shifting the same surplus change outcomes? Reservations 70/30, 85/45, 55/15, each with a 40-unit surplus. | 1,440 |
| E05 | Do outcomes vary across seeds? Master seeds 42, 123, 2026, 777, 999. | 2,400 |
| E06 | How do outcomes differ by opener? Reuse the two balanced E01 subsets. | 480 |
| E07 | Why does Tit-for-Tat self-play fail? Reuse E01 histories. | 480 |
| E08 | How sensitive are the policies to one parameter? Fast β 0.25/0.5/0.75, Slow β 1.5/2/3, and Tit-for-Tat rate 0.5/1/1.5. | 4,320 |

There are 30 case rows and 14,400 session references. The 22 distinct
configurations require **10,560 executions**. Eight case rows reuse the
baseline, accounting for the other 3,840 references. Each configuration
is keyed by a SHA-256 digest of sorted compact JSON over scientific
inputs. The key excludes the output path and resolves omitted strategy
parameters to their defaults. The raw session ID is scoped to its
configuration for cross-case analysis. Strategy participations count
both agents per completed session. Case-level tables repeat the baseline
where relevant, so use configuration IDs or the manifest's unique totals
when calculating totals across groups.

The Phase 05 per-role seed uses the scenario identifier, master seed,
repetition, and agent role. The controlled cases retain the same scenario
seed scope. Common seeds align initial draws, though changed negotiation
paths can consume different numbers of draws. E06 compares disjoint
odd/even repetitions with balanced pairings and sample sizes. Its
opening-role analysis is descriptive. E05 reports the sample standard
deviation across five complete master-seed runs. Deterministic
repetitions and seed runs sharing deterministic matchups do not provide
independent observations.

## Metrics and artifacts

The runner writes raw Phase 05 records, validates them, and calls the Phase
06 evaluator. It uses unique completed sessions for agreement rate,
agent participations for combined utility, successful offer-round counts
for mean rounds to agreement, and defined gain-based Jain fairness among
successful sessions. No agreement or zero total gains yields undefined
fairness. Disagreement utilities remain zero. See the [metric definitions](evaluation_metrics.md).

The experiment manifest records each case, research question, effective
settings, configuration identity, completion counts, export paths, input
hashes, reuse, and errors. The experiment, strategy, and matchup tables
give the main comparative data. The deadline, overlap, asymmetry, seed,
opener, and parameter tables retain the corresponding denominators.
`tit_for_tat_analysis.json` contains all baseline self-play traces and
the first available trace for each Tit-for-Tat matchup orientation and
opener. `scientific_findings.md` is generated from evaluated data.

The 20 figures come from those exported tables and traces. Matplotlib's
Agg canvas produces 300 DPI PNG and PDF versions. Gray N/A cells and gaps
denote undefined values. The figure manifest contains captions, exact
source-file hashes, case and configuration IDs, and trajectory session
IDs. The figures use descriptive point estimates without error bars.

## Observed results

Across unique configurations there were **8,584 agreements and 1,976
disagreements**, zero execution errors, and 21,120 agent participations.
Fairness was defined for 8,464 sessions and undefined for 2,096, including
120 zero-gain agreements. The independent Decimal verifier recomputed
metrics from prices and reservations, checked the infeasible case and all
agreement constraints, and verified the starting-role counts.

- **E01:** 450/480 agreements, mean participation utility 0.351563,
  mean agreement rounds 12.071111, mean fairness 0.837251. Both raw
  exports match Phase 05 byte for byte, and all seven scientific
  evaluation files match Phase 06 byte for byte.
- **E02:** Agreement counts at 5, 10, 20 and 40 rounds were 375, 418, 450
  and 450. Mean fairness rose from 0.748558 to 0.843143. Going from 20
  to 40 rounds changed mean agreement rounds from 12.071111 to 20.911111
  with the same agreement count and overall mean utility.
- **E03:** Agreement counts from wide to infeasible overlap were 450,
  450, 395, 186, 120 and 0. The boundary agreements occurred in round
  20 at price 50 and had zero gains and undefined fairness.
- **E04:** The 70/30, 85/45 and 55/15 cases agreed in 438, 410 and 406
  sessions. In the 85/45 case unconditional seller utility exceeded
  buyer utility in both opener groups. The reverse held at 55/15.
  Monetary gain equality and normalized utility equality are different
  outcomes under asymmetric normalization.
- **E05:** Agreement rates ranged from 93.3333% to 93.7500%, with mean
  93.6250% and sample SD 0.1863 percentage points. Overall fairness
  ranged from 0.824436 to 0.837251, with sample SD 0.005299. Random's
  unconditional utility ranged from 0.235327 to 0.254439. All 270
  non-Random matchup repetitions retained the same histories across
  all five seeds when identifiers were disregarded.
- **E06:** Both opener groups agreed in 225 of 240 sessions. Buyer-first
  opener/responder utilities were 0.354331/0.348794. Seller-first
  opener/responder utilities were 0.363147/0.339978. Seller-first
  agreements took 11.933333 rounds on average versus 12.208889.
- **E07:** All 30 Tit-for-Tat self-plays reached round 20 with buyer
  quotes fixed at 0 and seller quotes at 100. Replaying the actual
  histories through the same acceptance-target function gives target 1
  on every turn. Neither opponent offered a favorable change, so the
  fallback and concession rule held both policies at their initial
  positions. The deadline then recorded disagreement. Baseline
  Tit-for-Tat agreed in all six ordered matchups against the other
  strategies.
- **E08:** Fast Conceder β increasing from 0.25 to 0.75 increased its
  mean utility from 0.290963 to 0.355965 and agreement rounds from
  8.380952 to 12.466667. Slow Conceder's tested β values preserved
  agreement coverage while mean agreement rounds increased. Tit-for-Tat
  rates 0.5/1/1.5 yielded 169/180/180 agreements out of 210,
  while mean fairness rose from 0.608224 to 0.920277 and unconditional
  utility fell from 0.477653 to 0.324741.

The generated findings list ties and strategy leaders by case. Speed,
utility, agreement, and fairness can favor different policies. Results
apply to synthetic, single-issue linear utility, a fixed strategy family,
round-based deadlines, and in-process communication. They do not
establish a universal ranking or statistical significance.

## Reproduction

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,analysis]"
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml
.\.venv\Scripts\negotiation-tournament.exe evaluate --input results/phase05 --output results/phase06
.\.venv\Scripts\negotiation-tournament.exe experiments --config configs/experiments.toml --output results/phase07
.\.venv\Scripts\negotiation-tournament.exe experiments --config configs/experiments.toml --group E01 --group E02 --output results/phase07-repeat
.\.venv\Scripts\python.exe scripts/verify_experiments.py --input results/phase07 --repeat results/phase07-repeat --phase05 results/phase05 --phase06 results/phase06
.\.venv\Scripts\negotiation-tournament.exe visualize --input results/phase07
```

The repeated run executes four unique configurations. The verifier
compares raw and scientific per-case files and matching rows from the
combined tables; manifest output paths can differ. The experiments command
reports failed cases explicitly. Visualization requires a completed
experiment manifest and the optional `analysis` dependency.
