"""Verify session transitions, policy isolation, and terminal results."""

import json
from dataclasses import asdict, replace
from uuid import uuid4

import pytest

from negotiation_tournament.agents import AgentRole, BuyerAgent, SellerAgent
from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.protocol import (
    Decision,
    DecisionContext,
    MessageType,
    NegotiationMessage,
    NegotiationSession,
    TerminationReason,
)

DOMAIN = PriceDomain(0, 100)


def new_session(
    buyer_rounds: int = 20,
    seller_rounds: int = 20,
    buyer_reservation: float = 80,
    seller_reservation: float = 20,
    starting_role: AgentRole = AgentRole.BUYER,
) -> NegotiationSession:
    return NegotiationSession(
        BuyerAgent(DOMAIN, buyer_rounds, buyer_reservation),
        SellerAgent(DOMAIN, seller_rounds, seller_reservation),
        starting_role=starting_role,
    )


def act(
    session: NegotiationSession,
    kind: MessageType,
    price: float | None = None,
) -> None:
    history = session.history
    reply_to = history[-1].message_number if history else None
    session.submit(session.create_message(Decision(kind, price, reply_to)))


@pytest.mark.parametrize("role", list(AgentRole))
def test_immediate_agreement_from_either_starting_role(role: AgentRole) -> None:
    buyer = BuyerAgent(DOMAIN, 1, 80)
    seller = SellerAgent(DOMAIN, 1, 20)
    session = NegotiationSession(buyer, seller, starting_role=role)
    act(session, MessageType.OFFER, 40)
    act(session, MessageType.ACCEPT)
    result = session.result
    assert result is not None
    assert result.agreed and result.agreed_price == 40
    assert result.reason is TerminationReason.AGREEMENT
    assert result.offers == result.rounds == 1
    assert result.buyer_utility == 0.5
    assert result.seller_utility == 0.25
    opener = buyer if role is AgentRole.BUYER else seller
    assert result.history[0].sender_id == opener.agent_id
    assert result.history[1].receiver_id == opener.agent_id
    serialized = json.loads(json.dumps(asdict(result), default=str))
    assert serialized["session_id"] == str(session.session_id)
    assert serialized["history"][1]["reply_to"] == 1


def test_counteroffers_alternate_and_final_offer_can_be_accepted() -> None:
    session = new_session(buyer_rounds=3, seller_rounds=8)
    act(session, MessageType.OFFER, 10)
    act(session, MessageType.COUNTEROFFER, 90)
    act(session, MessageType.COUNTEROFFER, 50)
    assert session.result is None
    act(session, MessageType.ACCEPT)

    result = session.result
    assert result is not None and result.agreed_price == 50
    assert result.offers == result.rounds == 3
    assert result.history == session.history
    assert [message.sender_id for message in result.history] == [
        result.buyer_id,
        result.seller_id,
        result.buyer_id,
        result.seller_id,
    ]
    assert [message.message_number for message in result.history] == [1, 2, 3, 4]
    assert [message.round_number for message in result.history] == [1, 2, 3, 3]
    assert [message.reply_to for message in result.history] == [None, 1, 2, 3]


@pytest.mark.parametrize("price", [None, -1, 101, float("nan"), float("inf"), True])
def test_invalid_prices_preserve_state(price: float | None) -> None:
    session = new_session()
    with pytest.raises(ValueError):
        act(session, MessageType.OFFER, price)
    assert session.history == () and session.result is None
    act(session, MessageType.OFFER, 0)


def test_acceptance_requires_an_offer() -> None:
    session = new_session()
    with pytest.raises(ValueError):
        session.submit(session.create_message(Decision(MessageType.ACCEPT, reply_to=1)))
    assert session.history == () and session.result is None


def test_acceptance_cannot_supply_a_replacement_price() -> None:
    session = new_session()
    act(session, MessageType.OFFER, 50)
    with pytest.raises(ValueError, match="cannot include a price"):
        session.create_message(Decision(MessageType.ACCEPT, 60, reply_to=1))
    assert len(session.history) == 1


def test_stale_offer_cannot_be_accepted() -> None:
    session = new_session()
    act(session, MessageType.OFFER, 40)
    act(session, MessageType.COUNTEROFFER, 60)
    with pytest.raises(ValueError, match="current outstanding offer"):
        session.submit(session.create_message(Decision(MessageType.ACCEPT, reply_to=1)))
    assert session.result is None and len(session.history) == 2
    act(session, MessageType.ACCEPT)
    assert session.result is not None and session.result.agreed_price == 60


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sender_id", uuid4()),
        ("receiver_id", uuid4()),
        ("session_id", uuid4()),
        ("message_number", 3),
        ("round_number", 2),
    ],
)
def test_incorrect_turn_metadata(field: str, value: object) -> None:
    session = new_session()
    act(session, MessageType.OFFER, 50)
    message = session.create_message(Decision(MessageType.ACCEPT, reply_to=1))
    with pytest.raises(ValueError):
        session.submit(replace(message, **{field: value}))
    assert len(session.history) == 1 and session.result is None


@pytest.mark.parametrize(("buyer_limit", "seller_limit"), [(1, 5), (5, 1), (1, 1)])
def test_earliest_deadline_allows_a_response_but_no_counteroffer(
    buyer_limit: int, seller_limit: int
) -> None:
    session = new_session(buyer_limit, seller_limit)
    act(session, MessageType.OFFER, 40)
    with pytest.raises(ValueError, match="final offer"):
        act(session, MessageType.COUNTEROFFER, 50)
    assert session.result is None and len(session.history) == 1
    act(session, MessageType.REJECT)
    result = session.result
    assert result is not None and result.reason is TerminationReason.DEADLINE_EXPIRED
    assert not result.agreed and result.agreed_price is None
    assert result.buyer_utility == result.seller_utility == 0
    assert result.offers == result.rounds == 1


def test_policy_can_reject_a_reservation_feasible_offer_early() -> None:
    session = new_session()
    act(session, MessageType.OFFER, 50)
    act(session, MessageType.REJECT)
    result = session.result
    assert result is not None and result.reason is TerminationReason.REJECTED
    assert not result.agreed and result.agreed_price is None
    assert result.buyer_utility == result.seller_utility == 0


@pytest.mark.parametrize("price", [20, 50, 80])
def test_non_overlapping_reservations_cannot_yield_agreement(price: float) -> None:
    session = new_session(buyer_reservation=30, seller_reservation=70)
    act(session, MessageType.OFFER, price)
    with pytest.raises(ValueError, match="negative utility"):
        act(session, MessageType.ACCEPT)
    assert session.result is None and len(session.history) == 1
    act(session, MessageType.REJECT)


def test_equal_reservations_allow_a_zero_utility_agreement() -> None:
    session = new_session(buyer_reservation=50, seller_reservation=50)
    act(session, MessageType.OFFER, 50)
    act(session, MessageType.ACCEPT)
    result = session.result
    assert result is not None and result.agreed and result.agreed_price == 50
    assert result.buyer_utility == result.seller_utility == 0


def test_actions_after_termination_are_refused() -> None:
    session = new_session()
    act(session, MessageType.OFFER, 50)
    acceptance = session.create_message(Decision(MessageType.ACCEPT, reply_to=1))
    session.submit(acceptance)
    with pytest.raises(ValueError, match="terminated"):
        session.submit(acceptance)
    with pytest.raises(ValueError, match="terminated"):
        session.create_message(Decision(MessageType.OFFER, 50))


def test_policies_receive_only_public_state_and_own_preferences() -> None:
    buyer = BuyerAgent(DOMAIN, 4, 80)
    seller = SellerAgent(DOMAIN, 2, 20)

    def buy(context: DecisionContext) -> Decision:
        assert context.role is AgentRole.BUYER
        assert context.max_rounds == 2 and context.rounds == 0
        assert context.history == () and context.outstanding_offer is None
        assert context.utility == buyer.utility
        assert context.is_acceptable == buyer.is_acceptable
        return Decision(MessageType.OFFER, 50)

    def sell(context: DecisionContext) -> Decision:
        assert context.role is AgentRole.SELLER
        assert context.utility == seller.utility
        assert context.is_acceptable == seller.is_acceptable
        assert set(vars(context)) == {
            "role",
            "domain",
            "max_rounds",
            "rounds",
            "history",
            "outstanding_offer",
            "utility",
            "is_acceptable",
        }
        offer = context.outstanding_offer
        assert offer is not None and context.history == (offer,)
        assert set(vars(offer)) == {
            "session_id",
            "sender_id",
            "receiver_id",
            "kind",
            "message_number",
            "round_number",
            "price",
            "reply_to",
        }
        return Decision(MessageType.ACCEPT, reply_to=offer.message_number)

    first = NegotiationSession(buyer, seller)
    second = NegotiationSession(buyer, seller)
    result = first.run(buy, sell)
    assert second.history == () and second.result is None
    assert first.session_id != second.session_id
    replay = NegotiationSession(buyer, seller, session_id=first.session_id).run(
        buy, sell
    )
    assert replay == result


def test_message_rejects_invalid_identifiers() -> None:
    participant = uuid4()
    with pytest.raises(ValueError, match="distinct participant"):
        NegotiationMessage(
            uuid4(), participant, participant, MessageType.OFFER, 1, 1, 50
        )
