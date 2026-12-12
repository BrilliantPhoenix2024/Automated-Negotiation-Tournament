# Project 18 requirements traceability

The table maps the course requirements supplied for Project 18 to repository
evidence. Commands below use the installed `negotiation-tournament` CLI and
the active virtual environment's `python`. Generated data paths use the
Phase 08 output root `results/p08`.

| Requirement | Implementation | Test file | Demonstration | Output and evidence | Status |
| --- | --- | --- | --- | --- | --- |
| Buyer and seller agents | `agents.py`, `scenario.py` | `test_negotiation_model.py` | `python scripts/demo_negotiation.py` | Phase 05 details identify both roles and participant IDs | Validated |
| Private utility functions | `utility.py`, `agents.py` | `test_negotiation_model.py`, `test_protocol.py` | Scripted protocol demo | Feasibility and utilities recalculated from raw results. Policy contexts carry own-agent queries. | Validated |
| Negotiation deadlines | `protocol.py`, `domain.py` | `test_protocol.py`, `test_tournament.py` | Scripted protocol demo | Deadline expiry and final response in histories and E02 | Validated |
| Alternating offers | `protocol.py` | `test_protocol.py` | Scripted protocol demo | Detailed histories independently checked for chronology and reply references | Validated |
| Fast Conceder | `strategies/fast_conceder.py`, `strategies/base.py` | `test_strategies.py` | `python scripts/demo_strategies.py` | E01 strategy rows and E08 parameter table | Validated |
| Slow Conceder | `strategies/slow_conceder.py`, `strategies/base.py` | `test_strategies.py` | Strategy demo | E01 strategy rows and E08 parameter table | Validated |
| Tit-for-Tat | `strategies/tit_for_tat.py` | `test_strategies.py`, `test_experiments.py` | Strategy demo | E01 strategy rows and E07 self-play traces | Validated |
| Random | `strategies/random_strategy.py` | `test_strategies.py`, `test_tournament.py` | Strategy demo | E05 seeds and E01 raw histories | Validated |
| Full tournament | `tournament.py`, `tournament_config.py` | `test_tournament.py`, `test_experiments.py` | `negotiation-tournament tournament --config configs/tournament.toml` | 480 baseline sessions across all 16 ordered pairings | Validated |
| Agreement rate | `metrics.py`, `evaluation.py` | `test_evaluation.py` | `negotiation-tournament evaluate --input results/phase05` | `overall_metrics.json` and independently verified group tables | Validated |
| Average utility | `metrics.py` | `test_evaluation.py` | Evaluation command | Conditional, unconditional, role, and participation denominators checked independently | Validated |
| Rounds to agreement | `metrics.py`, `protocol.py` | `test_evaluation.py`, `test_protocol.py` | Evaluation command | Agreed-session round counts and means checked independently | Validated |
| Fairness | `metrics.py` | `test_evaluation.py`, `test_experiments.py` | Evaluation command | Gain-based Jain fairness recomputed, with zero gains and disagreement undefined | Validated |
| Reproducible source and README | `pyproject.toml`, `configs/`, `scripts/verify_project.py`, `README.md` | `test_smoke.py`, `test_validation_regressions.py` | `python scripts/verify_project.py --reference results --output results/p08` | Fresh editable install and full reproducibility comparison | Validated |
| Four-to-six-page scientific report | Phase 09 | — | — | Pending academic deliverable | Pending |
| Ten-minute final demonstration | Phase 09 | — | — | Local CLI examples supply evidence for the later presentation | Pending |
| Optional LLM negotiator | Outside current scope | — | — | Optional course extension | Out of scope |

See the [validation record](final_validation.md) for measured software and
scientific checks and the [reproduction guide](reproducibility.md) for
fresh-install commands.
