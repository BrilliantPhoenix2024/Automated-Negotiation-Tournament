# Round-robin tournament engine

The course requires a full tournament across the four baseline strategies.
Ordered buyer–seller matchups, self-play, repetitions, role balance, and
the numerical values in the example are project design choices.

```mermaid
flowchart LR
    C[Configuration] --> S[Scheduler]
    S --> E[Session executor]
    E --> P[Alternating-offers protocol]
    P --> R[Raw results]
    R --> X[CSV and JSON export]
```

## Configuration and scheduling

[The default TOML](../configs/tournament.toml) sets the price domain to
0–100, the buyer and seller reservations to 80 and 20, and both deadlines
to 20 rounds. It schedules 30 repetitions per ordered matchup under master
seed 42 and writes to `results/phase05`. Use a distinct `scenario_id` for a
different scenario when it needs distinct session identities and seed groups.

The scheduler takes the Cartesian product of the configured buyer
strategies, seller strategies, and one-based repetitions. The default has
16 ordered matchups, including four self-plays, and 480 sessions.
`balanced` starts the buyer on odd-numbered repetitions and the seller on
even-numbered repetitions, so every even-sized matchup has a 50/50 split.
With an odd number, the buyer opens one extra session. Choose `buyer` or
`seller` to fix the opener. The CLI can override repetitions, master seed,
and output path. Relative paths resolve from the working directory.

Strategy parameters use tables such as
`[strategy_parameters.fast_conceder]`. Omitted parameters use the factory
defaults. For Random, set the tournament's master seed. The runner owns
the per-role seed and rejects a seed in Random's parameter table.

## Execution and reproducibility

For each scheduled session, the executor constructs two fresh agents, two
fresh policies, and a fresh protocol session. Each policy receives the
same restricted view as in an individual negotiation. The effective
deadline is the smaller agent deadline. Disagreement is a normal result.
The runner uses sequential in-process execution.

For each role, the seed is the first eight bytes of SHA-256, interpreted
as an unsigned big-endian integer. The input is the ASCII compact JSON
array `["tournament-seed-v1", master_seed, scenario_id, repetition, role]`
with JSON ASCII escaping and no separator whitespace. The master seed
must be an unsigned 64-bit integer. Buyer and seller have their own
streams. A given scenario, repetition, and role intentionally share a
seed across matchups. Only policies that use randomness consume it.
Fresh state makes each session's outcome independent of execution order.
Identical deterministic matchups under identical starting conditions can
repeat the same outcome, so these repeats are not independent stochastic
observations.

Session IDs use UUIDv5 over the compact JSON array of scenario ID, master
seed, buyer strategy, seller strategy, repetition, and starting role in a
fixed project namespace. Participant IDs derive from the session ID and
role. These IDs make complete message histories reproducible. Configuration
and environment metadata live in the manifest, outside the two raw
files.

## Output schema, version 1

| File | Content |
| --- | --- |
| `tournament_sessions.csv` | One row per completed session, in schedule order. |
| `tournament_details.json` | The same ordered records as a JSON array, with complete message histories. |
| `tournament_manifest.json` | Effective configuration including overrides, schema and software versions, master seed, expected and completed counts, run status, and execution errors. |

Both raw formats include session and participant UUIDs, scenario ID,
one-based repetition, seeds, ordered strategy identifiers, opener, price
bounds, reservations, agent and effective deadlines, agreement and price,
round/offer/message counts, utilities, and termination reason. The detailed
history includes session and participant routing IDs, action types, sequence
numbers, proposed prices, and references to prior offers. The synthetic
reservations are evaluator-side metadata. Policies cannot read the exports
through the policy interface.

CSV uses an empty agreed-price field for disagreement and `True` or
`False` for the agreement flag. JSON uses `null` and JSON booleans. A
disagreement has zero utility for both parties. Numeric prices and
utilities retain Python's round-trip precision, and non-finite numbers are
rejected. Readers should preserve all digits when processing the 64-bit
integer seeds. Generated files under `results/` are ignored by Git.

## Running and checking the tournament

From the repository root in PowerShell, with the project installed:

```powershell
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml --output results/phase05-repeat
Get-FileHash results/phase05/tournament_sessions.csv, results/phase05-repeat/tournament_sessions.csv
Get-FileHash results/phase05/tournament_details.json, results/phase05-repeat/tournament_details.json
```

CLI exit code `0` means the run and export completed. Code `2` means invalid
arguments or configuration. Code `1` means an execution or export failure.
An unexpected session exception stops execution, reports the affected
session and error, and keeps previously completed records. The manifest
marks partial execution as `failed`. During export, the manifest reads
`incomplete` until both raw files are published. Use separate output
directories for concurrent invocations.

## Observed validation

The two default-config runs each completed 480 sessions with zero execution
errors. Each produced 450 agreements and 30 deadline expirations. An
independent export check verified all 16 ordered matchups, 15 starts per role
per matchup, 480 distinct session IDs, 6,512 chronological messages, accepted
prices, utility values, and CSV/JSON consistency. Both raw files matched
byte for byte across the two runs.

The engine retains the schedule and histories in memory. It runs one
synthetic scenario at a time. Phase 06 computes agreement rate, utility,
rounds to agreement, and fairness from the raw exports. See the
[evaluation documentation](evaluation_metrics.md) for those results.
