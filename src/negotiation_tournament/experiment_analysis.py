"""Derived analyses across Phase 07 configurations and verified histories."""

import math
from collections import defaultdict
from collections.abc import Iterable
from statistics import mean, stdev

from .agents import AgentRole, BuyerAgent, SellerAgent
from .domain import PriceDomain
from .metrics import Evaluation
from .protocol import DecisionContext
from .strategies import TitForTat
from .tournament import SessionRecord

METRICS = (
    "agreement_rate",
    "agent_utility_all_mean",
    "agent_utility_agreed_mean",
    "rounds_to_agreement_mean",
    "fairness_mean",
)


def opening_analysis(result: Evaluation, metadata: dict) -> list[dict]:
    """Report descriptive balanced groups and opener/responder utility."""
    rows = []
    for row in result.starting_roles:
        opener = row["starting_role"]
        responder = AgentRole.SELLER if opener is AgentRole.BUYER else AgentRole.BUYER
        # Strategy-filtered rows show the focal policy's utility in each role.
        rows.append(
            {
                **metadata,
                **row,
                "opener_utility_mean": row[f"{opener}_utility_all_mean"],
                "opener_utility_n": row[f"{opener}_utility_all_n"],
                "responder_utility_mean": row[f"{responder}_utility_all_mean"],
                "responder_utility_n": row[f"{responder}_utility_all_n"],
                "comparison": "descriptive; balanced repetitions are disjoint",
            }
        )
    return rows


def seed_analysis(
    overall: list[dict], strategies: list[dict], matchups: list[dict]
) -> list[dict]:
    """Describe variation across master-seed runs, including matchup invariance."""
    groups = defaultdict(list)
    for scope, rows, keys in (
        ("overall", overall, ()),
        ("strategy", strategies, ("strategy",)),
        ("matchup", matchups, ("buyer_strategy", "seller_strategy")),
    ):
        for row in rows:
            if row["group"] == "E05":
                groups[(scope, *(row[key] for key in keys))].append(row)
    result = []
    for group, rows in groups.items():
        scope, *names = group
        for metric in METRICS:
            values = [row[metric] for row in rows if row[metric] is not None]
            result.append(
                {
                    "scope": scope,
                    "strategy": names[0] if scope == "strategy" else None,
                    "buyer_strategy": names[0] if scope == "matchup" else None,
                    "seller_strategy": names[1] if scope == "matchup" else None,
                    "metric": metric,
                    "master_seed_runs": len(rows),
                    "defined_runs": len(values),
                    "mean": mean(values) if values else None,
                    "sample_sd": stdev(values) if len(values) > 1 else None,
                    "min": min(values, default=None),
                    "max": max(values, default=None),
                    "invariant": None
                    if len(values) < 2
                    else max(values) == min(values),
                }
            )
    return result


def _trace(record: SessionRecord, concession_rate: float) -> dict:
    domain = PriceDomain(record.min_price, record.max_price)
    agents = {
        record.buyer_id: BuyerAgent(
            domain, record.buyer_deadline, record.buyer_reservation_price
        ),
        record.seller_id: SellerAgent(
            domain, record.seller_deadline, record.seller_reservation_price
        ),
    }
    policies = {
        AgentRole.BUYER: record.buyer_strategy,
        AgentRole.SELLER: record.seller_strategy,
    }
    previous_quotes = {}
    steps = []
    tft = TitForTat(concession_rate)
    for index, message in enumerate(record.history):
        agent = agents[message.sender_id]
        previous = record.history[index - 1] if index else None
        context = DecisionContext(
            agent.role,
            domain,
            record.effective_deadline,
            index,
            record.history[:index],
            previous,
            agent.utility,
            agent.is_acceptable,
        )
        quote = message.price
        previous_quote = previous_quotes.get(agent.role)
        change = None
        if quote is not None:
            if previous_quote is not None:
                change = (
                    quote - previous_quote
                    if agent.role is AgentRole.BUYER
                    else previous_quote - quote
                )
            previous_quotes[agent.role] = quote
        steps.append(
            {
                "message_number": message.message_number,
                "round": message.round_number,
                "sender_role": agent.role,
                "action": message.kind,
                "quote": quote,
                "outstanding_price": previous.price if previous else None,
                "own_quote_concession": change,
                "tit_for_tat_target": (
                    tft.acceptance_target(context)
                    if policies[agent.role] == "tit_for_tat"
                    else None
                ),
            }
        )
    return {
        "session_id": str(record.session_id),
        "repetition": record.repetition,
        "starting_role": record.starting_role,
        "buyer_strategy": record.buyer_strategy,
        "seller_strategy": record.seller_strategy,
        "opening_offer": steps[0]["quote"],
        "agreed": record.agreed,
        "termination_reason": record.termination_reason,
        "rounds": record.rounds,
        "buyer_utility": record.buyer_utility,
        "seller_utility": record.seller_utility,
        "steps": steps,
    }


def tit_for_tat_analysis(
    result: Evaluation, metadata: dict, concession_rate: float
) -> dict:
    """Audit every self-play trace and sample each orientation and opener in other matchups."""
    self_play = []
    representatives = {}
    for item in result.sessions:
        record = item.record
        pairing = (record.buyer_strategy, record.seller_strategy)
        if "tit_for_tat" not in pairing:
            continue
        key = (*pairing, record.starting_role)
        if pairing == ("tit_for_tat", "tit_for_tat"):
            self_play.append(_trace(record, concession_rate))
        if key not in representatives:
            representatives[key] = _trace(record, concession_rate)
    failures = [trace for trace in self_play if not trace["agreed"]]
    waiting = sum(
        all(
            step["own_quote_concession"] in (None, 0)
            and step["tit_for_tat_target"] == 1
            for step in trace["steps"]
        )
        for trace in failures
    )
    return {
        **metadata,
        "self_play_sessions": len(self_play),
        "failed_self_play_sessions": len(failures),
        "failed_with_constant_quotes_and_target_one": waiting,
        "matchups": [
            row
            for row in result.matchups
            if "tit_for_tat" in (row["buyer_strategy"], row["seller_strategy"])
        ],
        "self_play": self_play,
        "representatives": list(representatives.values()),
    }


def _fmt(value: float | None) -> str:
    return "undefined" if value is None else f"{value:.6f}"


def _table(headers: tuple[str, ...], rows: Iterable[Iterable[object]]) -> str:
    return "\n".join(
        "| " + " | ".join(map(str, row)) + " |"
        for row in (headers, ("---",) * len(headers), *rows)
    )


def scientific_findings(
    overall: list[dict],
    strategies: list[dict],
    opening: list[dict],
    seed_stats: list[dict],
    traces: dict,
    parameters: list[dict],
) -> str:
    """Render descriptive comparisons and ties directly from evaluated records."""
    lines = ["# Scientific findings", ""]
    headings = {
        "E01": "Baseline",
        "E02": "Deadline sensitivity",
        "E03": "Reservation overlap",
        "E04": "Reservation asymmetry",
        "E05": "Master seeds",
        "E06": "Starting role",
        "E07": "Tit-for-Tat traces",
        "E08": "Strategy parameter sensitivity",
    }
    by_group = defaultdict(list)
    for row in overall:
        by_group[row["group"]].append(row)
    for group, heading in headings.items():
        selected = by_group[group]
        if not selected:
            continue
        lines += [
            f"## {group} {heading}",
            "",
            _table(
                (
                    "Case",
                    "Agreements / sessions",
                    "Buyer utility",
                    "Seller utility",
                    "Per agent",
                    "Agreement rounds",
                    "Fairness",
                    "Defined fairness n",
                ),
                (
                    (
                        r["label"],
                        f"{r['agreements']} / {r['sessions']}",
                        *(
                            _fmt(r[key])
                            for key in (
                                "buyer_utility_all_mean",
                                "seller_utility_all_mean",
                                "agent_utility_all_mean",
                                "rounds_to_agreement_mean",
                                "fairness_mean",
                            )
                        ),
                        r["fairness_n"],
                    )
                    for r in selected
                ),
            ),
            "",
        ]
    deadlines = sorted(by_group["E02"], key=lambda row: row["buyer_deadline"])
    if deadlines:
        lines += [
            "## Interpretation of scenario changes",
            "",
            "At successive deadline settings, the agreement counts were "
            + ", ".join(
                f"{r['agreements']} at {r['buyer_deadline']} rounds" for r in deadlines
            )
            + ". Compare the round and fairness columns before choosing a deadline. An equal agreement count can accompany markedly different negotiation lengths.",
            "",
        ]
    boundary = next((r for r in by_group["E03"] if r["reservation_overlap"] == 0), None)
    infeasible = [r for r in by_group["E03"] if r["reservation_overlap"] < 0]
    if boundary:
        lines += [
            f"The zero-overlap case reached {boundary['agreements']} agreements, with "
            f"{boundary['fairness_undefined_agreements']} undefined agreement fairness values. "
            "At the shared reservation price both agents gain zero.",
            "",
        ]
    if infeasible:
        lines += [
            f"The negative-overlap cases reached {sum(r['agreements'] for r in infeasible)} "
            f"agreements in {sum(r['sessions'] for r in infeasible)} sessions.",
            "",
        ]
    if by_group["E04"]:
        lines += [
            "Moving a fixed monetary surplus changes normalized utilities because the buyer and seller normalize "
            "against different endpoint distances. The asymmetry and opening-role tables describe this pattern "
            "without identifying a general bargaining-power effect.",
            "",
        ]
    labels = (
        "Agreement rate",
        "Unconditional utility",
        "Conditional utility",
        "Fewest rounds",
        "Fairness",
    )
    winners = []
    for case in overall:
        candidate = [r for r in strategies if r["case_id"] == case["case_id"]]
        best_names = []
        for key in METRICS:
            values = [r[key] for r in candidate if r[key] is not None]
            best = (
                (min if key == "rounds_to_agreement_mean" else max)(values)
                if values
                else None
            )
            names = [
                r["strategy"]
                for r in candidate
                if best is not None
                and r[key] is not None
                and math.isclose(r[key], best, rel_tol=1e-12, abs_tol=1e-12)
            ]
            best_names.append(", ".join(names) if names else "undefined")
        winners.append((case["case_id"], *best_names))
    lines += [
        "## Observed strategy leaders and ties",
        "",
        _table(("Case", *labels), winners),
        "",
    ]
    if seed_stats:
        lines += [
            "## Descriptive variation across master seeds",
            "",
            _table(
                (
                    "Scope",
                    "Strategy",
                    "Metric",
                    "Mean",
                    "Sample SD",
                    "Min",
                    "Max",
                    "Runs",
                ),
                (
                    (
                        r["scope"],
                        r["strategy"] or "all",
                        r["metric"],
                        *(_fmt(r[k]) for k in ("mean", "sample_sd", "min", "max")),
                        r["defined_runs"],
                    )
                    for r in seed_stats
                    if r["scope"] != "matchup"
                ),
            ),
            "",
            "The matchup rows of the seed table report metric invariance separately. Seed-run SD is descriptive.",
            "",
        ]
        invariant = [
            row
            for row in seed_stats
            if row["scope"] == "matchup"
            and row["metric"] == "agreement_rate"
            and "random" not in (row["buyer_strategy"], row["seller_strategy"])
        ]
        if invariant:
            lines += [
                f"Agreement rates were invariant across seeds in {sum(row['invariant'] is True for row in invariant)} "
                f"of {len(invariant)} non-Random ordered pairings. Compare the Random strategy row to the overall seed range.",
                "",
            ]
    if opening:
        lines += [
            "## Opening-role analysis",
            "",
            _table(
                (
                    "Opener",
                    "Sessions",
                    "Agreement rate",
                    "Opener utility",
                    "Responder utility",
                    "Rounds",
                    "Fairness",
                ),
                (
                    (
                        r["starting_role"],
                        r["sessions"],
                        *(
                            _fmt(r[k])
                            for k in (
                                "agreement_rate",
                                "opener_utility_mean",
                                "responder_utility_mean",
                                "rounds_to_agreement_mean",
                                "fairness_mean",
                            )
                        ),
                    )
                    for r in opening
                    if r["group"] == "E06" and r["strategy"] is None
                ),
            ),
            "",
            "Odd and even repetitions have disjoint seeds. These comparisons are descriptive, with balanced matchups.",
            "",
        ]
    if traces:
        n = traces["failed_self_play_sessions"]
        waiting = traces["failed_with_constant_quotes_and_target_one"]
        lines += [
            "## Trace evidence",
            "",
            f"{waiting} of {n} failed Tit-for-Tat self-play sessions kept both quotes constant and the Tit-for-Tat target at one.",
            "",
        ]
        if n and n == waiting:
            lines += [
                "The trace supports mutual waiting: each policy held its preferred endpoint while observing no favorable change. "
                "The fallback and hardening rules supplied no concession, and the final reply recorded deadline expiration.",
                "",
            ]
    if parameters:
        lines += [
            "## Policy parameter sensitivity",
            "",
            _table(
                (
                    "Policy",
                    "Parameter",
                    "Value",
                    "Agreement rate",
                    "Utility",
                    "Agreement rounds",
                    "Fairness",
                ),
                (
                    (
                        r["focus_strategy"],
                        r["parameter_name"],
                        r["parameter_value"],
                        *(
                            _fmt(r[k])
                            for k in (
                                "agreement_rate",
                                "agent_utility_all_mean",
                                "rounds_to_agreement_mean",
                                "fairness_mean",
                            )
                        ),
                    )
                    for r in parameters
                ),
            ),
            "",
        ]
    lines += [
        "## Interpretation limits",
        "",
        "These are synthetic single-price negotiations with linear utility, a fixed strategy family, round deadlines, "
        "and in-process communication. Equal monetary gains do not imply equal normalized utility. "
        "Deterministic repetitions do not give independent stochastic observations. "
        "The tables support comparisons within the tested conditions; parameter settings were varied one at a time.",
        "",
    ]
    return "\n".join(lines)
