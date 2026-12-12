# An Automated Negotiation Tournament

Project 18 for the Distributed Systems course at the University of Messina.
The project compares how negotiation strategies affect agreement, utility,
speed, and fairness when a buyer and seller bargain.

## Minimum project requirements

- A buyer and a seller take turns making offers under an alternating-offers
  protocol. Each agent has a private utility function and a deadline.
- Implement at least four strategies: Fast Conceder, Slow Conceder,
  Tit-for-Tat, and Random.
- Run a full tournament in which every strategy meets every other strategy.
- Report agreement rate, average utility, rounds to agreement, and fairness
  of the division of gains.

An LLM negotiator is optional. The project runs four autonomous
strategies in a seeded round robin using the single-price
alternating-offers protocol. Phase 06 evaluates the raw tournament results.

## Negotiation model

A negotiation has one issue, a price `p` in the inclusive interval
`[P_min, P_max]`. The domain requires finite bounds and a positive, finite
span. The buyer's reservation price `R_b` is the maximum price the buyer
can accept. The seller's reservation price `R_s` is the minimum price the
seller can accept. Reservations must be within the domain, with
`P_min < R_b` and `R_s < P_max` so both utility denominators are positive.

| Agent | Utility at price `p` | Reservation constraint |
| --- | --- | --- |
| Buyer | `U_b(p) = (R_b - p) / (R_b - P_min)` | `p <= R_b` |
| Seller | `U_s(p) = (p - R_s) / (P_max - R_s)` | `p >= R_s` |

Buyer utility decreases with price and reaches one at `P_min`. Seller
utility increases with price and reaches one at `P_max`. Both equal zero
at their own reservation price and for disagreement. Valid prices outside
an agent's reservation constraint have negative utility. Non-finite
inputs, out-of-domain offers, and non-finite floating-point results raise
`ValueError`.

The evaluator can construct scenarios with or without reservation overlap.
A price acceptable to both exists when `R_s <= R_b`. At equality, only
the shared reservation price is acceptable, and both utilities are zero.
An agent's `is_acceptable` method checks only the reservation constraint.
Each deadline is a positive integer maximum number of rounds.

### Private information and example configuration

The evaluator owns the full scenario. Each agent receives the shared price
domain, its round limit, and its own reservation price. Agents never receive
the evaluator's scenario or the opposing agent's private inputs. This is
logical isolation. Code with access to another agent object in the same
Python process can still inspect its attributes.

The [example TOML](configs/example_negotiation.toml) uses a domain from 0 to
100, reservations of 80 for the buyer and 20 for the seller, and a 20-round
limit. These synthetic values illustrate the model. Load them from the
repository root after installing the package.

```python
import tomllib
from pathlib import Path

from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.scenario import NegotiationScenario

with Path("configs/example_negotiation.toml").open("rb") as file:
    settings = tomllib.load(file)
scenario = NegotiationScenario(domain=PriceDomain(**settings.pop("domain")), **settings)
buyer, seller = scenario.create_agents()
```

## Alternating-offers session

`NegotiationSession` starts with a buyer offer by default. Set the starting
role when creating the session to let the seller open. Each subsequent turn
belongs to the receiver of the outstanding offer. That agent can send
`COUNTEROFFER` with a replacement price, `ACCEPT` to agree to the current
price, or `REJECT` to end the negotiation. Responses identify the current
offer by its session-scoped message number. Acceptance is a policy choice
and the evaluator validates that both utilities are non-negative.

Each valid price proposal starts a round and increments the offer number.
Each valid message completes a turn and increments the message number.
The effective round limit is the earlier of the agents' deadlines. The
last permitted offer can be accepted or rejected. Rejection at that point
records deadline expiration. Earlier rejection records explicit rejection.
Invalid actions raise `ValueError` without changing session state.

Policies see public progress and their own utility and reservation queries.
The evaluator receives a `NegotiationResult` with participant IDs, agreement
status and price, counts, final utilities, termination reason, and full
message history. The [protocol documentation](docs/negotiation_protocol.md)
details the lifecycle and message fields.

### Scripted demonstration

From the repository root, after installation, run:

```powershell
.\.venv\Scripts\python.exe scripts/demo_negotiation.py
```

The script runs five deterministic test fixtures covering counteroffers,
deadline expiration, incompatible reservations, a zero-utility agreement,
and explicit rejection. The protocol is an in-process simulation and uses
round-based deadlines.

### Strategy demonstrations

The strategy factory creates fresh Fast Conceder, Slow Conceder,
Tit-for-Tat, and Random policies for either role. Run four individual
sessions using the example configuration and a fixed seed for Random.

```powershell
.\.venv\Scripts\python.exe scripts/demo_strategies.py
```

The script prints each offer and response, rounds, agreement status and
price, final utilities, and termination reason. The
[strategy documentation](docs/negotiation_strategies.md) describes the
formulas, acceptance rules, and configuration.

## Run the round-robin tournament

The [default tournament configuration](configs/tournament.toml) runs
30 sessions for each of the 16 ordered buyer–seller matchups, including
self-play. The model runs locally in one Python process. Each matchup
has 15 starts per role, and the seed defaults to 42.

```powershell
.\.venv\Scripts\negotiation-tournament.exe tournament --help
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml --output results/phase05
```

The command writes `tournament_sessions.csv`, `tournament_details.json`,
and `tournament_manifest.json`. Use `--repetitions` and `--master-seed` to
override the TOML values. The [tournament documentation](docs/tournament_engine.md)
describes the output schema, failure handling, and reproduction checks.

## Evaluate a tournament

```powershell
.\.venv\Scripts\negotiation-tournament.exe evaluate --input results/phase05 --output results/phase06
```

The evaluator checks the raw session records before reporting agreement
rate, conditional and unconditional utility, rounds to agreement, and
fairness of monetary gains. It exports overall, ordered-matchup,
strategy, role, and opening-order summaries. The default tournament
agreed in 450 of 480 sessions (93.75%). See the
[evaluation documentation](docs/evaluation_metrics.md) for definitions,
sample counts, reproducibility checks, and observed results.

## Run scientific experiments and generate figures

Phase 07 varies deadlines, reservations, master seeds, opening roles, and
one strategy parameter at a time. The full plan accounts for 30 cases
and executes 22 unique configurations with 10,560 sessions. It reuses
the baseline for identical cases and builds 20 plots from measured data.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,analysis]"
.\.venv\Scripts\negotiation-tournament.exe experiments --config configs/experiments.toml --output results/phase07
.\.venv\Scripts\negotiation-tournament.exe visualize --input results/phase07
```

Use `--group E02` to run a single group. Tables, findings, and both
figure formats are generated under `results/phase07`. See the
[experimental methodology](docs/experimental_methodology.md) for the
design, full reproduction commands, independent checks, and observations.

## Final software validation

Phase 08 audits the full pipeline from a fresh environment. The
[reproduction guide](docs/reproducibility.md) covers installation,
complete rebuilds, and deterministic comparisons. The
[validation record](docs/final_validation.md) reports measured results,
and the [requirements matrix](docs/requirements_traceability.md) links
the course requirements to code, tests, and generated evidence.
Generated experiment and coverage outputs remain local.

## Proposed architecture

The negotiation model defines each agent's private preferences and
deadline. A session manages offer exchange and termination. Strategies
choose actions using information available to their own agent. The
tournament runner schedules sessions and exports raw records for the
future metrics and experiment layers.

| Path | Purpose |
| --- | --- |
| `src/negotiation_tournament/` | Python package and CLI |
| `src/negotiation_tournament/strategies/` | Production policies and strategy factory |
| `tests/` | CLI smoke tests and model unit tests |
| `configs/` | Example scenario and default tournament configuration |
| `results/` | Generated results and reproduction notes |
| `docs/` | Future technical and academic documentation |
| `scripts/` | Protocol and strategy demonstrations |

## Install and verify in Windows PowerShell

Run these commands from the repository root with Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\negotiation-tournament.exe --help
.\.venv\Scripts\negotiation-tournament.exe --version
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check .
```

## Roadmap

| Phase | Deliverable |
| --- | --- |
| 01 | Initialize the package, CLI, smoke tests, and development tooling. |
| 02 | Model buyer and seller agents, private utility, reservation values, and deadlines. |
| 03 | Implement alternating offers, acceptance, termination, and session history. |
| 04 | Implement and test the four baseline strategies for both roles. |
| 05 | Run a seeded round-robin tournament and export session results. |
| 06 | Compute agreement rate, average utility, rounds to agreement, and fairness. |
| 07 | Run reproducible experiments and visualize strategy comparisons. |
| 08 | Validate protocol behavior, metrics, and reproduction from a fresh environment. |
| 09 | Finalize documentation, the scientific report, and the ten-minute demo. |
