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

An LLM negotiator is optional. Phase 02 provides the price and agent models
as a Python API. The CLI supports help and version.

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
Each deadline is a positive integer maximum number of rounds. Phase 02
stores the deadline, and Phase 03 will define and enforce round counting.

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

## Proposed architecture

The negotiation model will define each agent's private preferences and
deadline. A session will manage offer exchange and termination. Strategies
will choose actions using information available to their own agent. The
tournament runner will schedule sessions and pass their outcomes to the
metrics and experiment layers.

| Path | Purpose |
| --- | --- |
| `src/negotiation_tournament/` | Python package and CLI |
| `src/negotiation_tournament/strategies/` | Package for future strategy implementations |
| `tests/` | CLI smoke tests and model unit tests |
| `configs/` | Example scenario and future experiment configurations |
| `results/` | Generated results and reproduction notes |
| `docs/` | Future technical and academic documentation |
| `scripts/` | Future experiment scripts |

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
