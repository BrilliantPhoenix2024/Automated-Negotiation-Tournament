"""Buyer and seller models with logically private preferences.

Each agent holds only its own reservation price. Python object access and
introspection remain available in the local process, so this is not a
security boundary.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import ClassVar
from uuid import UUID, uuid4

from .domain import PriceDomain, validate_max_rounds
from .utility import DISAGREEMENT_UTILITY, buyer_utility, seller_utility


class AgentRole(StrEnum):
    """Roles in a single-issue price negotiation."""

    BUYER = "buyer"
    SELLER = "seller"


@dataclass(frozen=True)
class NegotiationAgent(ABC):
    """An agent's public settings and own private reservation price."""

    domain: PriceDomain
    max_rounds: int
    _reservation_price: float = field(repr=False)
    agent_id: UUID = field(default_factory=uuid4, kw_only=True)
    role: ClassVar[AgentRole]
    disagreement_utility: ClassVar[float] = DISAGREEMENT_UTILITY

    def __post_init__(self) -> None:
        if not isinstance(self.agent_id, UUID):
            raise ValueError("agent ID must be a UUID")
        validate_max_rounds(self.max_rounds)
        self.utility(self._reservation_price)

    @abstractmethod
    def utility(self, price: float) -> float:
        """Evaluate an offer using this agent's private utility."""

    @abstractmethod
    def is_acceptable(self, price: float) -> bool:
        """Check the reservation constraint for a valid offer."""


class BuyerAgent(NegotiationAgent):
    """An agent whose reservation price is the most it is willing to pay."""

    role = AgentRole.BUYER

    def utility(self, price: float) -> float:
        return buyer_utility(self.domain, self._reservation_price, price)

    def is_acceptable(self, price: float) -> bool:
        self.domain.validate_price(price)
        return price <= self._reservation_price


class SellerAgent(NegotiationAgent):
    """An agent whose reservation price is the least it is willing to receive."""

    role = AgentRole.SELLER

    def utility(self, price: float) -> float:
        return seller_utility(self.domain, self._reservation_price, price)

    def is_acceptable(self, price: float) -> bool:
        self.domain.validate_price(price)
        return price >= self._reservation_price
