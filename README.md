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

An LLM negotiator is optional. The current CLI supports help and version.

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
| `tests/` | Smoke tests and future behavior tests |
| `configs/` | Future reproducible experiment configurations |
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
