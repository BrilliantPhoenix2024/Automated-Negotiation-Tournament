# An Automated Negotiation Tournament

Project 18 for the Distributed Systems course at the University of Messina.
The project compares how negotiation strategies affect agreement, utility,
speed, and fairness when a buyer and seller bargain.

## Interactive Dashboard — Streamlit Live Demo

Compare agreement probability and speed side by side. Explore the four
strategies, all 16 ordered buyer–seller pairs, utility and fairness, then
download the selected sessions. The CLI works without the dashboard extra.

![Full baseline agreement and round comparisons](docs/dashboard.png)

From the repository root, use Python 3.11+ and a fresh environment.
Streamlit and Plotly are in `dashboard`. The commands include development
and analysis tools for reproducing the tests and figures.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,analysis,dashboard]"
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

**macOS / Linux**

The equivalent commands below are provided for Unix environments. Phase 10
was tested on Windows with Python 3.13.16. Linux and macOS have yet to be verified.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev,analysis,dashboard]"
.venv/bin/python -m streamlit run dashboard/app.py
```

Open [localhost:8501](http://localhost:8501) or the local URL printed
by Streamlit if the port is occupied. Stop the server with Ctrl+C.

- **Fresh checkout** — Generated data is excluded from Git. Choose **Live
  Tournament → Quick Demo → Run Tournament** for 16 sessions at seed 42.
  Select **Full Baseline** and run again for 30 repetitions per ordered
  pair (480 sessions). Check the displayed seed and repetitions before
  running. Edits take effect only on the next run. Live results stay in
  the browser session and disappear on a new connection.
- **Existing Results** — Use `results/phase05` or enter another raw
  tournament directory. Choose **Reload results** after replacing files.
  A manifest and at least one valid raw export are required.
- **Explore** — Select buyer, seller and starting role. Open **Session
  explorer → Download filtered CSV** to save the cohort. **Reset filters**
  restores all sessions. Agreement rate divides agreements by completed
  sessions. Mean offer rounds includes agreements only. Lower means faster
  agreement. N/A denotes an undefined value. Check sample counts before
  comparing speed, utility and fairness.

To create reusable baseline files on a fresh checkout, run these commands
from the root in another terminal. Use unused output paths if preserving
an earlier run. On macOS/Linux replace `.\.venv\Scripts\negotiation-tournament.exe`
with `.venv/bin/negotiation-tournament`.

```powershell
.\.venv\Scripts\negotiation-tournament.exe tournament --config configs/tournament.toml --output results/phase05
.\.venv\Scripts\negotiation-tournament.exe evaluate --input results/phase05 --output results/phase06
```

If imports fail, repeat installation with the same interpreter used to
launch Streamlit. For rejected data, check the raw path (Phase 05), avoid
mixing runs and regenerate in a new directory. For an empty view, reset
the filters. See the [dashboard guide](docs/dashboard.md) for validation
and the [defense walkthrough](docs/live_demo.md) for presentation steps.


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

## Research findings and final submission

The study asks which policies reach agreement, how they trade utility
against speed and fairness, and how those comparisons change with deadlines,
reservation prices, opening roles, seeds, and policy parameters. The
[architecture](docs/architecture.md) diagrams the agent interface,
message sequence, tournament workflow, and analysis pipeline.

In the 480-session baseline, Fast Conceder, Slow Conceder, and Random
achieved full agreement coverage within their strategy groups. Slow
Conceder led in unconditional utility and fairness. Tit-for-Tat led in
conditional utility, and Random reached agreements fastest. The 30 failed
Tit-for-Tat self-plays repeatedly quoted opposite endpoints because neither
policy observed the favorable change needed to concede.

The extended study completed 10,560 unique sessions in 22 configurations.
Increasing the limit from 20 to 40 rounds added no agreements in the
deadline experiment. Narrowing overlap reduced agreement, and the
infeasible case had none. The zero-gain boundary agreements have undefined
fairness. In the Tit-for-Tat parameter experiment, higher concession rates
increased fairness and reduced its unconditional utility across the tested
range. See the [methodology and results](docs/experimental_methodology.md)
and [model limitations](docs/limitations.md).

Core negotiation uses the Python standard library. The development extra
provides pytest, Ruff, and coverage.py. The optional analysis extra provides
Matplotlib for charts. See the [dependency snapshot and reproduction guide](docs/reproducibility.md).

### Academic deliverables

| Material | Files |
| --- | --- |
| Scientific report | [Word](deliverables/Final_Report.docx), [PDF](deliverables/Final_Report.pdf) |
| Presentation | [PowerPoint](deliverables/Final_Presentation.pptx), [PDF](deliverables/Final_Presentation.pdf) |
| Speaking notes | [English Word](deliverables/Presentation_Script_EN.docx), [English PDF](deliverables/Presentation_Script_EN.pdf), [Persian Word](deliverables/Presentation_Script_FA.docx), [Persian PDF](deliverables/Presentation_Script_FA.pdf) |
| Examination study materials | [English Word](deliverables/Exam_Questions_and_Answers_EN.docx), [English PDF](deliverables/Exam_Questions_and_Answers_EN.pdf), [Persian Word](deliverables/Exam_Questions_and_Answers_FA.docx), [Persian PDF](deliverables/Exam_Questions_and_Answers_FA.pdf) |
| Defense and handoff | [Live demonstration](docs/live_demo.md), [delivery checklist](docs/final_delivery_checklist.md), [file manifest](deliverables/delivery_manifest.json) |

The student should fill in the identity placeholders and rehearse the
ten-minute defense. The [scientific report](deliverables/Final_Report.pdf)
discloses AI assistance in its limitations and ethical considerations section.

### Research references

- Rubinstein (1982), alternating-offer bargaining. [Perfect Equilibrium in a Bargaining Model](https://doi.org/10.2307/1912531)
- Wooldridge and Jennings (1995), intelligent agent design. [Intelligent agents: theory and practice](https://doi.org/10.1017/S0269888900008122)
- Faratin, Sierra, and Jennings (1998), negotiation decision functions. [Negotiation decision functions for autonomous agents](https://doi.org/10.1016/S0921-8890(98)00029-3)
- Jain, Chiu, and Hawe (1984), fairness index. [DEC Research Report TR-301](https://arxiv.org/abs/cs/9809099)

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
| `dashboard/app.py` | Streamlit controls, session state and single-page layout |
| `src/negotiation_tournament/dashboard_data.py` | Input validation, live runs, filtering and CSV |
| `src/negotiation_tournament/dashboard_charts.py` | Plotly strategy comparisons and matchup grids |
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
| 10 | Phase 10 — Interactive Dashboard & Live Demonstration |
