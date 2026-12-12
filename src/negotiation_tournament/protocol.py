"""In-process alternating offers with explicit actions and round deadlines."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import UUID, uuid4

from .agents import AgentRole, BuyerAgent, SellerAgent
from .domain import PriceDomain, _validate_finite_price
from .utility import DISAGREEMENT_UTILITY


class MessageType(StrEnum):
    OFFER = "offer"
    COUNTEROFFER = "counteroffer"
    ACCEPT = "accept"
    REJECT = "reject"


class TerminationReason(StrEnum):
    AGREEMENT = "agreement"
    DEADLINE_EXPIRED = "deadline_expired"
    REJECTED = "rejected"


def _validate_action(
    kind: MessageType, price: float | None, reply_to: int | None
) -> None:
    if not isinstance(kind, MessageType):
        raise ValueError("invalid message type")
    if kind in (MessageType.OFFER, MessageType.COUNTEROFFER):
        if price is None:
            raise ValueError("an offer requires a price")
        _validate_finite_price(price, "offer price")
    elif price is not None:
        raise ValueError("a response cannot include a price")
    if kind is MessageType.OFFER:
        if reply_to is not None:
            raise ValueError("the opening offer cannot reference an earlier message")
    elif type(reply_to) is not int or reply_to < 1:
        raise ValueError("a response must reference an offer message number")


@dataclass(frozen=True)
class NegotiationMessage:
    """Public message. Reply numbers are scoped to this session."""

    session_id: UUID
    sender_id: UUID
    receiver_id: UUID
    kind: MessageType
    message_number: int
    round_number: int
    price: float | None = None
    reply_to: int | None = None

    def __post_init__(self) -> None:
        if (
            not all(
                isinstance(value, UUID)
                for value in (self.session_id, self.sender_id, self.receiver_id)
            )
            or self.sender_id == self.receiver_id
        ):
            raise ValueError(
                "message requires a session ID and distinct participant IDs"
            )
        for number in (self.message_number, self.round_number):
            if type(number) is not int or number < 1:
                raise ValueError("message and round numbers must be positive integers")
        _validate_action(self.kind, self.price, self.reply_to)
        if self.reply_to is not None and self.reply_to >= self.message_number:
            raise ValueError("response must refer to an earlier message")


@dataclass(frozen=True)
class Decision:
    """An action chosen by the active policy."""

    kind: MessageType
    price: float | None = None
    reply_to: int | None = None


@dataclass(frozen=True)
class DecisionContext:
    """Public session state and the active agent's own preference queries."""

    role: AgentRole
    domain: PriceDomain
    max_rounds: int
    rounds: int
    history: tuple[NegotiationMessage, ...]
    outstanding_offer: NegotiationMessage | None
    utility: Callable[[float], float]
    is_acceptable: Callable[[float], bool]


class NegotiationPolicy(Protocol):
    def __call__(self, context: DecisionContext, /) -> Decision:
        """Return the next action for the agent represented by the context."""
        ...


@dataclass(frozen=True)
class NegotiationResult:
    """Terminal outcome for the evaluator, including both final utilities."""

    session_id: UUID
    buyer_id: UUID
    seller_id: UUID
    agreed: bool
    agreed_price: float | None
    rounds: int
    offers: int
    buyer_utility: float
    seller_utility: float
    reason: TerminationReason
    history: tuple[NegotiationMessage, ...]


class NegotiationSession:
    """Validate actions and apply them to one buyer-seller negotiation."""

    def __init__(
        self,
        buyer: BuyerAgent,
        seller: SellerAgent,
        *,
        starting_role: AgentRole = AgentRole.BUYER,
        session_id: UUID | None = None,
    ) -> None:
        if not isinstance(buyer, BuyerAgent) or not isinstance(seller, SellerAgent):
            raise ValueError("a session requires a buyer and a seller")
        if buyer.domain != seller.domain or buyer.agent_id == seller.agent_id:
            raise ValueError("agents must share a domain and have distinct IDs")
        if not isinstance(starting_role, AgentRole):
            raise ValueError("starting role must be buyer or seller")
        if session_id is not None and not isinstance(session_id, UUID):
            raise ValueError("session ID must be a UUID")
        self._session_id = session_id if session_id is not None else uuid4()
        self._buyer = buyer
        self._seller = seller
        self._active, self._waiting = (
            (buyer, seller) if starting_role is AgentRole.BUYER else (seller, buyer)
        )
        self._max_rounds = min(buyer.max_rounds, seller.max_rounds)
        self._history: list[NegotiationMessage] = []
        self._outstanding_offer: NegotiationMessage | None = None
        self._rounds = 0
        self._result: NegotiationResult | None = None

    @property
    def session_id(self) -> UUID:
        return self._session_id

    @property
    def history(self) -> tuple[NegotiationMessage, ...]:
        return tuple(self._history)

    @property
    def result(self) -> NegotiationResult | None:
        return self._result

    def _require_active_session(self) -> None:
        if self._result is not None:
            raise ValueError("negotiation has already terminated")

    def create_message(self, decision: Decision) -> NegotiationMessage:
        """Stamp a policy decision with the active session and routing fields."""
        self._require_active_session()
        adds_offer = decision.kind in (MessageType.OFFER, MessageType.COUNTEROFFER)
        return NegotiationMessage(
            self.session_id,
            self._active.agent_id,
            self._waiting.agent_id,
            decision.kind,
            len(self._history) + 1,
            self._rounds + adds_offer,
            decision.price,
            decision.reply_to,
        )

    def submit(self, message: NegotiationMessage) -> NegotiationResult | None:
        """Apply one valid message. Invalid messages leave the session unchanged."""
        self._require_active_session()
        if (
            message.session_id != self.session_id
            or message.sender_id != self._active.agent_id
            or message.receiver_id != self._waiting.agent_id
            or message.message_number != len(self._history) + 1
        ):
            raise ValueError("message does not match the current session turn")
        kind = message.kind
        adds_offer = kind in (MessageType.OFFER, MessageType.COUNTEROFFER)
        if message.round_number != self._rounds + adds_offer:
            raise ValueError("incorrect round number")
        outstanding = self._outstanding_offer
        if outstanding is None:
            if kind is not MessageType.OFFER:
                raise ValueError("the first message must be an offer")
        elif (
            kind is MessageType.OFFER or message.reply_to != outstanding.message_number
        ):
            raise ValueError("response must refer to the current outstanding offer")

        if adds_offer:
            if self._rounds >= self._max_rounds:
                raise ValueError("final offer must be accepted or rejected")
            assert message.price is not None
            self._active.domain.validate_price(message.price)
            self._history.append(message)
            self._rounds += 1
            self._outstanding_offer = message
            self._active, self._waiting = self._waiting, self._active
            return None

        price = None
        buyer_value = seller_value = DISAGREEMENT_UTILITY
        if kind is MessageType.ACCEPT:
            assert outstanding is not None and outstanding.price is not None
            price = outstanding.price
            if not (
                self._buyer.is_acceptable(price) and self._seller.is_acceptable(price)
            ):
                raise ValueError("agreement would give an agent negative utility")
            buyer_value = self._buyer.utility(price)
            seller_value = self._seller.utility(price)
            if buyer_value < 0 or seller_value < 0:
                raise ValueError("agreement would give an agent negative utility")
            reason = TerminationReason.AGREEMENT
        elif self._rounds == self._max_rounds:
            reason = TerminationReason.DEADLINE_EXPIRED
        else:
            reason = TerminationReason.REJECTED

        self._history.append(message)
        self._outstanding_offer = None
        self._result = NegotiationResult(
            self.session_id,
            self._buyer.agent_id,
            self._seller.agent_id,
            kind is MessageType.ACCEPT,
            price,
            self._rounds,
            self._rounds,
            buyer_value,
            seller_value,
            reason,
            self.history,
        )
        return self._result

    def run(
        self, buyer_policy: NegotiationPolicy, seller_policy: NegotiationPolicy
    ) -> NegotiationResult:
        """Drive the remaining turns with the provided policies."""
        self._require_active_session()
        while self._result is None:
            agent = self._active
            policy = buyer_policy if agent.role is AgentRole.BUYER else seller_policy
            context = DecisionContext(
                agent.role,
                agent.domain,
                self._max_rounds,
                self._rounds,
                self.history,
                self._outstanding_offer,
                agent.utility,
                agent.is_acceptable,
            )
            self.submit(self.create_message(policy(context)))
        return self._result
