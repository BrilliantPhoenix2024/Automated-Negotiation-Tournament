"""Evaluator-side setup for a buyer and seller negotiating the same price."""

from dataclasses import dataclass, field

from .agents import BuyerAgent, SellerAgent
from .domain import PriceDomain, validate_max_rounds
from .utility import buyer_utility, seller_utility


@dataclass(frozen=True)
class NegotiationScenario:
    """Complete scenario settings for use by the evaluator."""

    domain: PriceDomain
    buyer_reservation_price: float = field(repr=False)
    seller_reservation_price: float = field(repr=False)
    max_rounds: int

    def __post_init__(self) -> None:
        validate_max_rounds(self.max_rounds)
        buyer_utility(self.domain, self.buyer_reservation_price, self.domain.min_price)
        seller_utility(self.domain, self.seller_reservation_price, self.domain.max_price)

    @property
    def has_reservation_overlap(self) -> bool:
        """Return whether both agents can accept at least one price."""
        return self.seller_reservation_price <= self.buyer_reservation_price

    def create_agents(self) -> tuple[BuyerAgent, SellerAgent]:
        """Create fresh agents, each with its own reservation price."""
        return (
            BuyerAgent(self.domain, self.max_rounds, self.buyer_reservation_price),
            SellerAgent(self.domain, self.max_rounds, self.seller_reservation_price),
        )
