"""Verify strategy decisions through public contexts and protocol sessions."""

from uuid import UUID

import pytest

from negotiation_tournament.agents import AgentRole, BuyerAgent, SellerAgent
from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.protocol import (
    DecisionContext,
    MessageType,
    NegotiationMessage,
    NegotiationResult,
    NegotiationSession,
    TerminationReason,
)
from negotiation_tournament.strategies import (
    FastConceder,
    RandomStrategy,
    SlowConceder,
    TitForTat,
    create_strategy,
)
from negotiation_tournament.strategies.base import TimeConceder, price_for_utility

DOMAIN = PriceDomain(0, 100)
NAMES = ("fast_conceder", "slow_conceder", "tit_for_tat", "random")


def context_for(
    role: AgentRole, *opponent_prices: float, limit: int = 20
) -> DecisionContext:
    agent = (
        BuyerAgent(DOMAIN, limit, 80)
        if role is AgentRole.BUYER
        else SellerAgent(DOMAIN, limit, 20)
    )
    history = tuple(
        NegotiationMessage(
            UUID(int=1),
            UUID(int=2),
            agent.agent_id,
            MessageType.OFFER if index == 0 else MessageType.COUNTEROFFER,
            2 * index + 1,
            2 * index + 1,
            price,
            2 * index if index > 0 else None,
        )
        for index, price in enumerate(opponent_prices)
    )
    offer = history[-1] if history else None
    return DecisionContext(
        role,
        DOMAIN,
        limit,
        offer.round_number if offer else 0,
        history,
        offer,
        agent.utility,
        agent.is_acceptable,
    )


@pytest.mark.parametrize("role", list(AgentRole))
@pytest.mark.parametrize("name", NAMES)
def test_strategies_propose_feasible_prices_and_never_accept_unacceptable_offers(
    role: AgentRole, name: str
) -> None:
    policy = create_strategy(name)
    assert policy is not create_strategy(name)
    opening = context_for(role)
    proposal = policy(opening)
    assert proposal.kind is MessageType.OFFER and proposal.price is not None
    assert opening.is_acceptable(proposal.price)
    assert 0 <= opening.utility(proposal.price) <= 1

    bad_price = 100 if role is AgentRole.BUYER else 0
    ongoing = context_for(role, bad_price)
    counter = policy(ongoing)
    assert counter.kind is MessageType.COUNTEROFFER and counter.price is not None
    assert counter.reply_to == 1
    assert ongoing.utility(counter.price) >= 0
    assert policy(context_for(role, bad_price, limit=1)).kind is MessageType.REJECT


@pytest.mark.parametrize("role", list(AgentRole))
def test_price_conversion_uses_own_utility(role: AgentRole) -> None:
    context = context_for(role)
    expected = [80, 40, 0] if role is AgentRole.BUYER else [20, 60, 100]
    for target, price in zip((0, 0.5, 1), expected, strict=True):
        chosen = price_for_utility(context, target)
        assert chosen == pytest.approx(price)
        assert context.is_acceptable(chosen)
        assert context.utility(chosen) >= target


def test_price_conversion_handles_tiny_feasible_interval() -> None:
    buyer = BuyerAgent(PriceDomain(0, 100), 20, 1e-310)
    context = DecisionContext(
        buyer.role, buyer.domain, 20, 0, (), None, buyer.utility, buyer.is_acceptable
    )
    chosen = price_for_utility(context, 0)
    assert chosen == 1e-310
    assert context.utility(chosen) == 0


@pytest.mark.parametrize("strategy", [FastConceder, SlowConceder])
@pytest.mark.parametrize("beta", [0, -1, True, float("inf"), float("nan"), 10**400])
def test_invalid_exponents(strategy: type[TimeConceder], beta: float) -> None:
    with pytest.raises(ValueError, match="beta"):
        strategy(beta)


def test_concession_curves_and_configuration() -> None:
    fast, slow = FastConceder(), SlowConceder()
    progress = [0, 0.25, 0.5, 0.75, 1]
    fast_targets = [fast.target_utility(t) for t in progress]
    slow_targets = [slow.target_utility(t) for t in progress]
    for targets in (fast_targets, slow_targets):
        assert targets[0] == 1 and targets[-1] == 0
        assert all(a > b for a, b in zip(targets, targets[1:]))
    assert all(
        fast_target < slow_target
        for fast_target, slow_target in zip(
            fast_targets[1:-1], slow_targets[1:-1], strict=True
        )
    )
    assert FastConceder(beta=1).target_utility(0.25) == 0.75
    with pytest.raises(ValueError, match="progress"):
        fast.target_utility(1.1)


@pytest.mark.parametrize("strategy", [FastConceder, SlowConceder])
@pytest.mark.parametrize("role", list(AgentRole))
def test_time_conceder_opening_counter_and_final_response(
    role: AgentRole, strategy: type[TimeConceder]
) -> None:
    policy = strategy()
    reservation = 80 if role is AgentRole.BUYER else 20
    opening = context_for(role, limit=1)
    assert policy(opening).price == (0 if role is AgentRole.BUYER else 100)
    assert policy(context_for(role, reservation, limit=1)).kind is MessageType.ACCEPT
    first_response = context_for(role, reservation, limit=2)
    counter = policy(first_response)
    assert counter.kind is MessageType.COUNTEROFFER
    assert counter.price == pytest.approx(reservation)
    assert (
        policy(context_for(role, 50, reservation, limit=3)).kind is MessageType.ACCEPT
    )


@pytest.mark.parametrize("role", list(AgentRole))
def test_tit_for_tat_tracks_public_concessions_without_time_pressure(
    role: AgentRole,
) -> None:
    policy = TitForTat()
    start, improvement, hardening = (
        (90, 60, 80) if role is AgentRole.BUYER else (10, 40, 20)
    )
    for history in ((), (start,), (start, start)):
        assert policy.acceptance_target(context_for(role, *history)) == 1
    concessions = context_for(role, start, improvement, hardening)
    assert policy.acceptance_target(concessions) == pytest.approx(0.7)
    assert concessions.utility(policy.propose(concessions)) == pytest.approx(0.7)
    assert policy.acceptance_target(context_for(role, start)) == 1
    assert TitForTat(10).acceptance_target(concessions) == 0
    final = context_for(role, 50, limit=1)
    assert policy(final).kind is MessageType.REJECT


@pytest.mark.parametrize("rate", [0, -1, True, float("inf"), float("nan"), 10**400])
def test_invalid_tit_for_tat_rate(rate: float) -> None:
    with pytest.raises(ValueError, match="concession rate"):
        TitForTat(rate)


@pytest.mark.parametrize("role", list(AgentRole))
def test_independent_rngs_and_random_acceptance(role: AgentRole) -> None:
    first, second = RandomStrategy(42), RandomStrategy(42)
    opening = context_for(role)
    draws = [first(opening) for _ in range(10)]
    assert draws == [second(opening) for _ in range(10)]
    assert len({decision.price for decision in draws}) == 10
    for decision in draws:
        assert decision.price is not None and opening.is_acceptable(decision.price)
    feasible = context_for(role, 50, limit=1)
    assert RandomStrategy(1)(feasible).kind is MessageType.ACCEPT
    assert RandomStrategy(42)(feasible).kind is MessageType.REJECT
    with pytest.raises(ValueError, match="seed"):
        RandomStrategy(True)


def test_factory_rejects_unknown_strategies_and_options() -> None:
    with pytest.raises(ValueError, match="unknown"):
        create_strategy("unregistered")
    with pytest.raises(TypeError):
        create_strategy("random", beta=0.5)


@pytest.mark.parametrize(
    ("buyer_name", "seller_name"),
    tuple(zip(NAMES, (*NAMES[1:], NAMES[0]), strict=True)),
)
@pytest.mark.parametrize("starting_role", list(AgentRole))
def test_fresh_strategies_integrate_and_replay(
    buyer_name: str, seller_name: str, starting_role: AgentRole
) -> None:
    buyer, seller = BuyerAgent(DOMAIN, 10, 80), SellerAgent(DOMAIN, 12, 20)

    def run() -> NegotiationResult:
        return NegotiationSession(
            buyer, seller, starting_role=starting_role, session_id=UUID(int=3)
        ).run(
            create_strategy(
                buyer_name, **({"seed": 42} if buyer_name == "random" else {})
            ),
            create_strategy(
                seller_name, **({"seed": 42} if seller_name == "random" else {})
            ),
        )

    result = run()
    assert result == run()
    assert result.rounds <= 10
    agents = {buyer.agent_id: buyer, seller.agent_id: seller}
    for message in result.history:
        if message.price is not None:
            assert agents[message.sender_id].utility(message.price) >= 0


@pytest.mark.parametrize(
    ("buyer_reservation", "seller_reservation", "expected_price"),
    [(80, 20, 80), (50, 50, 50), (30, 70, None)],
)
def test_time_conceders_at_reservation_boundaries(
    buyer_reservation: float, seller_reservation: float, expected_price: float | None
) -> None:
    buyer = BuyerAgent(DOMAIN, 3, buyer_reservation)
    seller = SellerAgent(DOMAIN, 3, seller_reservation)
    result = NegotiationSession(buyer, seller).run(FastConceder(), SlowConceder())
    assert result.rounds == 3
    assert result.agreed_price == expected_price
    if expected_price is None:
        assert result.reason is TerminationReason.DEADLINE_EXPIRED
    else:
        assert result.reason is TerminationReason.AGREEMENT
