# Negotiation strategies

The course requires four baseline strategies. The concession formulas,
defaults, acceptance thresholds, and seed handling below are project design
choices. The demonstrations exercise individual sessions.

## Policy interface

Create a separate policy for each agent and session, then pass the policies
to `NegotiationSession.run(buyer_policy, seller_policy)`. All four policies
support both roles. They use the public domain, effective round limit,
message history, and the active agent's own utility and reservation queries.
The evaluator checks both agents' preferences when validating agreement.
Information isolation is logical within the local Python process.

On an opening turn, a strategy proposes a feasible price. On a response
turn, it accepts only when its reservation constraint holds and its own
utility meets the current threshold. Otherwise it counteroffers while
rounds remain and rejects on the last round. The protocol records that
final rejection as deadline expiration.

For a target utility `u`, the buyer's ideal price is
`R_b - u(R_b - P_min)` and the seller's is `R_s + u(P_max - R_s)`.
The shared price search inverts the same monotone utility through the
agent's queries. It keeps the result within the feasible interval when
floating-point rounding places the mathematical price between two
representable values.

## Fast Conceder and Slow Conceder

Both use `U_target(t) = 1 - t^beta`. The default exponents are 0.5 for
Fast Conceder and 2.0 for Slow Conceder. With those defaults, Fast Conceder
sets a lower utility target at every interior progress value.

For an offer in round `r` with effective deadline `D > 1`, progress is
`(r - 1) / (D - 1)`. The strategy uses the outstanding offer's round to
set the acceptance threshold and the upcoming round to price a
counteroffer. Round 1 has target one and round `D` has target zero. For
`D = 1`, the opener asks for utility one and the responder uses threshold
zero. The strategies use the effective limit supplied by the session.

## Tit-for-Tat

Start at target one. For each pair of consecutive public opponent prices,
calculate the improvement as `(previous - current) / span` for the buyer
or `(current - previous) / span` for the seller, where
`span = P_max - P_min`. Reduce the target by `concession_rate` times each
positive improvement and clamp it at zero. A repeated offer or a
hardening move leaves the target unchanged. With fewer than two opponent
offers the target stays at one.

The same target sets the acceptance threshold and the counteroffer. This
strategy has no time-dependent concession and retains its behavior-based
threshold on the final response. Its decisions follow the public history
of the current session, so it needs no mutable history of its own.

## Random

Sample prices uniformly from the interval between the current agent's
preferred endpoint and its reservation price. Sample a new utility
threshold from `[0, 1)` on every response, including the final response and
responses to unacceptable prices. If an offer fails the reservation or
threshold check and a counteroffer is permitted, sample a separate random
price. On the final response, reject if either check fails.

Each instance owns a `random.Random` generator. Passing the same integer
seed to fresh instances reproduces the decisions given the same inputs.
Omitting the seed lets Python initialize the generator. Agent and session
UUIDs are assigned separately by the Phase 03 model.

## Configuration and demonstrations

| Factory name | Keyword option | Default |
| --- | --- | --- |
| `fast_conceder` | `beta`, positive and finite | `0.5` |
| `slow_conceder` | `beta`, positive and finite | `2.0` |
| `tit_for_tat` | `concession_rate`, positive and finite | `1.0` |
| `random` | `seed`, integer or `None` | `None` |

For example, `create_strategy("random", seed=42)` gives one fresh policy.
The demo loads the Phase 02 synthetic scenario, uses seed 42 for its
Random policies, and prints each action and final outcome.

```powershell
.\.venv\Scripts\python.exe scripts/demo_strategies.py
```

Observed outcomes for the example scenario:

| Buyer | Seller | Random seed | Rounds | Agreed price | Buyer utility | Seller utility |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fast Conceder | Slow Conceder | | 14 | 62.548476 | 0.218144 | 0.531856 |
| Slow Conceder | Tit-for-Tat | | 17 | 56.731302 | 0.290859 | 0.459141 |
| Tit-for-Tat | Random | 42 | 8 | 26.955107 | 0.663061 | 0.086939 |
| Random | Fast Conceder | 42 | 7 | 71.374365 | 0.107820 | 0.642180 |

Reservation-feasible offers can still be declined. Agreement rates,
utility, speed, and fairness across matchups remain questions for the
formal tournament and experiments.
