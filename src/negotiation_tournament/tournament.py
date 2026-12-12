"""Schedule and run ordered round-robin negotiations."""

import hashlib
import json
from dataclasses import dataclass
from itertools import product
from uuid import UUID, uuid5

from .agents import AgentRole, BuyerAgent, SellerAgent
from .domain import _validate_finite_price
from .protocol import NegotiationMessage, NegotiationSession, TerminationReason
from .strategies import create_strategy
from .strategies.base import Strategy
from .tournament_config import StartingPolicy, TournamentConfig

_SESSION_NAMESPACE = UUID("c4267b73-b505-4ee7-9cbd-53993bbab3e7")


@dataclass(frozen=True)
class ScheduledSession:
    session_id: UUID
    buyer_strategy: str
    seller_strategy: str
    repetition: int
    starting_role: AgentRole
    buyer_seed: int
    seller_seed: int


def _stable_key(*parts: str | int) -> str:
    return json.dumps(parts, ensure_ascii=True, separators=(",", ":"))


def derive_seed(
    master_seed: int, scenario_id: str, repetition: int, role: AgentRole
) -> int:
    """Derive a role-specific 64-bit seed shared across pairings."""
    key = _stable_key("tournament-seed-v1", master_seed, scenario_id, repetition, role)
    return int.from_bytes(hashlib.sha256(key.encode("ascii")).digest()[:8], "big")


def schedule_tournament(config: TournamentConfig) -> tuple[ScheduledSession, ...]:
    """Form the Cartesian product of buyer strategies, seller strategies, and repeats."""
    schedule = []
    for buyer, seller, repetition in product(
        config.strategies, config.strategies, range(1, config.repetitions + 1)
    ):
        if config.starting_agent is StartingPolicy.BALANCED:
            starting_role = AgentRole.BUYER if repetition % 2 else AgentRole.SELLER
        else:
            starting_role = AgentRole(config.starting_agent)
        key = _stable_key(
            config.scenario_id,
            config.master_seed,
            buyer,
            seller,
            repetition,
            starting_role,
        )
        schedule.append(
            ScheduledSession(
                uuid5(_SESSION_NAMESPACE, key),
                buyer,
                seller,
                repetition,
                starting_role,
                derive_seed(
                    config.master_seed, config.scenario_id, repetition, AgentRole.BUYER
                ),
                derive_seed(
                    config.master_seed, config.scenario_id, repetition, AgentRole.SELLER
                ),
            )
        )
    return tuple(schedule)


@dataclass(frozen=True)
class SessionRecord:
    """Evaluator-side raw result shared by both export formats."""

    session_id: UUID
    scenario_id: str
    repetition: int
    master_seed: int
    buyer_seed: int
    seller_seed: int
    buyer_strategy: str
    seller_strategy: str
    starting_role: AgentRole
    min_price: float
    max_price: float
    buyer_reservation_price: float
    seller_reservation_price: float
    buyer_deadline: int
    seller_deadline: int
    effective_deadline: int
    buyer_id: UUID
    seller_id: UUID
    agreed: bool
    agreed_price: float | None
    rounds: int
    offers: int
    messages: int
    buyer_utility: float
    seller_utility: float
    termination_reason: TerminationReason
    history: tuple[NegotiationMessage, ...]

    def __post_init__(self) -> None:
        for name in (
            "min_price",
            "max_price",
            "buyer_reservation_price",
            "seller_reservation_price",
            "buyer_utility",
            "seller_utility",
        ):
            _validate_finite_price(getattr(self, name), name)
        if self.agreed_price is not None:
            _validate_finite_price(self.agreed_price, "agreed price")


def _make_policy(config: TournamentConfig, name: str, seed: int) -> Strategy:
    options = dict(config.strategy_parameters[name])
    if name == "random":
        options["seed"] = seed
    return create_strategy(name, **options)


def execute_session(config: TournamentConfig, spec: ScheduledSession) -> SessionRecord:
    """Run one scheduled session with fresh agents and policies."""
    buyer = BuyerAgent(
        config.domain,
        config.buyer_deadline,
        config.buyer_reservation_price,
        agent_id=uuid5(spec.session_id, AgentRole.BUYER),
    )
    seller = SellerAgent(
        config.domain,
        config.seller_deadline,
        config.seller_reservation_price,
        agent_id=uuid5(spec.session_id, AgentRole.SELLER),
    )
    result = NegotiationSession(
        buyer, seller, session_id=spec.session_id, starting_role=spec.starting_role
    ).run(
        _make_policy(config, spec.buyer_strategy, spec.buyer_seed),
        _make_policy(config, spec.seller_strategy, spec.seller_seed),
    )
    return SessionRecord(
        session_id=result.session_id,
        scenario_id=config.scenario_id,
        repetition=spec.repetition,
        master_seed=config.master_seed,
        buyer_seed=spec.buyer_seed,
        seller_seed=spec.seller_seed,
        buyer_strategy=spec.buyer_strategy,
        seller_strategy=spec.seller_strategy,
        starting_role=spec.starting_role,
        min_price=config.domain.min_price,
        max_price=config.domain.max_price,
        buyer_reservation_price=config.buyer_reservation_price,
        seller_reservation_price=config.seller_reservation_price,
        buyer_deadline=config.buyer_deadline,
        seller_deadline=config.seller_deadline,
        effective_deadline=config.effective_deadline,
        buyer_id=result.buyer_id,
        seller_id=result.seller_id,
        agreed=result.agreed,
        agreed_price=result.agreed_price,
        rounds=result.rounds,
        offers=result.offers,
        messages=len(result.history),
        buyer_utility=result.buyer_utility,
        seller_utility=result.seller_utility,
        termination_reason=result.reason,
        history=result.history,
    )


@dataclass(frozen=True)
class ExecutionError:
    session_id: UUID
    buyer_strategy: str
    seller_strategy: str
    repetition: int
    error_type: str
    message: str


@dataclass(frozen=True)
class TournamentRun:
    expected_count: int
    records: tuple[SessionRecord, ...]
    errors: tuple[ExecutionError, ...] = ()

    @property
    def completed(self) -> bool:
        return not self.errors and len(self.records) == self.expected_count


def run_tournament(config: TournamentConfig) -> TournamentRun:
    """Execute the schedule in order, preserving prior results on the first error."""
    records = []
    for spec in schedule_tournament(config):
        try:
            records.append(execute_session(config, spec))
        except Exception as error:
            failure = ExecutionError(
                spec.session_id,
                spec.buyer_strategy,
                spec.seller_strategy,
                spec.repetition,
                type(error).__name__,
                str(error),
            )
            return TournamentRun(config.session_count, tuple(records), (failure,))
    return TournamentRun(config.session_count, tuple(records))
