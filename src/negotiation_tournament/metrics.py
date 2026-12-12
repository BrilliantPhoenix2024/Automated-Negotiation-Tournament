"""Descriptive metrics for validated tournament session records."""

import math
from dataclasses import dataclass
from itertools import product
from statistics import median

from .agents import AgentRole
from .protocol import TerminationReason
from .tournament import SessionRecord


def jain_fairness(buyer_gain: float, seller_gain: float) -> float | None:
    """Return gain-based fairness, undefined when both gains are zero."""
    for gain in (buyer_gain, seller_gain):
        if not math.isfinite(gain) or gain < 0:
            raise ValueError("fairness requires finite non-negative gains")
    scale = max(buyer_gain, seller_gain)
    if scale == 0:
        return None
    buyer, seller = buyer_gain / scale, seller_gain / scale
    value = (buyer + seller) ** 2 / (2 * (buyer**2 + seller**2))
    if not 0.5 - 1e-12 <= value <= 1 + 1e-12:
        raise ValueError("fairness is outside [0.5, 1]")
    return min(1.0, max(0.5, value))


@dataclass(frozen=True)
class SessionMetrics:
    record: SessionRecord
    buyer_gain: float | None
    seller_gain: float | None
    fairness: float | None


def session_metrics(record: SessionRecord) -> SessionMetrics:
    if not record.agreed:
        return SessionMetrics(record, None, None, None)
    if record.agreed_price is None:
        raise ValueError("agreement requires a price")
    buyer_gain = record.buyer_reservation_price - record.agreed_price
    seller_gain = record.agreed_price - record.seller_reservation_price
    return SessionMetrics(
        record, buyer_gain, seller_gain, jain_fairness(buyer_gain, seller_gain)
    )


def _mean(values: list[float]) -> float | None:
    return math.fsum(values) / len(values) if values else None


def _distribution(name: str, values: list[float]) -> dict[str, int | float | None]:
    return {
        f"{name}_n": len(values),
        f"{name}_mean": _mean(values),
        f"{name}_median": median(values) if values else None,
        f"{name}_min": min(values, default=None),
        f"{name}_max": max(values, default=None),
    }


def summarize(
    sessions: tuple[SessionMetrics, ...],
    *,
    strategy: str | None = None,
    role: AgentRole | None = None,
) -> dict[str, int | float | None]:
    """Summarize unique sessions and use only selected agent participations for utility."""
    selected = []
    for item in sessions:
        record = item.record
        buyer = role in (None, AgentRole.BUYER) and strategy in (
            None,
            record.buyer_strategy,
        )
        seller = role in (None, AgentRole.SELLER) and strategy in (
            None,
            record.seller_strategy,
        )
        if buyer or seller:
            selected.append((item, buyer, seller))
    n = len(selected)
    agreements = [
        (item, buyer, seller) for item, buyer, seller in selected if item.record.agreed
    ]
    rate = len(agreements) / n if n else None
    fairness = [item.fairness for item, _, _ in agreements if item.fairness is not None]
    result = {
        "sessions": n,
        "agreements": len(agreements),
        "disagreements": n - len(agreements),
        "agreement_rate": rate,
        "agreement_percent": 100 * rate if rate is not None else None,
        "fairness_undefined_agreements": len(agreements) - len(fairness),
        "fairness_undefined_sessions": n - len(fairness),
        **_distribution(
            "rounds_to_agreement", [item.record.rounds for item, _, _ in agreements]
        ),
        **_distribution("fairness", fairness),
        "rounds_to_termination_n": n,
        "rounds_to_termination_mean": _mean(
            [item.record.rounds for item, _, _ in selected]
        ),
    }
    for reason in TerminationReason:
        result[f"termination_{reason}"] = sum(
            item.record.termination_reason is reason for item, _, _ in selected
        )
    for condition, sample in (("all", selected), ("agreed", agreements)):
        buyers = [item.record.buyer_utility for item, buyer, _ in sample if buyer]
        sellers = [item.record.seller_utility for item, _, seller in sample if seller]
        for name, values in (
            ("buyer", buyers),
            ("seller", sellers),
            ("agent", buyers + sellers),
            (
                "joint",
                [
                    item.record.buyer_utility + item.record.seller_utility
                    for item, _, _ in sample
                ],
            ),
        ):
            result[f"{name}_utility_{condition}_n"] = len(values)
            result[f"{name}_utility_{condition}_mean"] = _mean(values)
    return result


@dataclass(frozen=True)
class Evaluation:
    sessions: tuple[SessionMetrics, ...]
    overall: dict
    matchups: list[dict]
    strategies: list[dict]
    roles: list[dict]
    starting_roles: list[dict]


def evaluate(
    records: tuple[SessionRecord, ...], strategy_names: tuple[str, ...]
) -> Evaluation:
    """Produce summaries in configuration order, including explicitly empty groups."""
    sessions = tuple(map(session_metrics, records))
    return Evaluation(
        sessions=sessions,
        overall=summarize(sessions),
        matchups=[
            {
                "buyer_strategy": buyer,
                "seller_strategy": seller,
                **summarize(
                    tuple(
                        item
                        for item in sessions
                        if (item.record.buyer_strategy, item.record.seller_strategy)
                        == (buyer, seller)
                    )
                ),
            }
            for buyer, seller in product(strategy_names, repeat=2)
        ],
        strategies=[
            {"strategy": name, **summarize(sessions, strategy=name)}
            for name in strategy_names
        ],
        roles=[
            {
                "strategy": name,
                "role": role,
                **summarize(sessions, strategy=name, role=role),
            }
            for name, role in product(strategy_names, AgentRole)
        ],
        starting_roles=[
            {
                "starting_role": role,
                "strategy": name,
                **summarize(
                    tuple(
                        item for item in sessions if item.record.starting_role is role
                    ),
                    strategy=name,
                ),
            }
            for role, name in product(AgentRole, (None, *strategy_names))
        ],
    )
