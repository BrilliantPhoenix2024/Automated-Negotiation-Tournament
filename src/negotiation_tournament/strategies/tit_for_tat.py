"""Concede in response to favorable changes in public opponent prices."""

from ..agents import AgentRole
from ..domain import _validate_finite_price
from ..protocol import DecisionContext
from .base import Strategy, price_for_utility


class TitForTat(Strategy):
    def __init__(self, concession_rate: float = 1.0) -> None:
        _validate_finite_price(concession_rate, "concession rate")
        if concession_rate <= 0:
            raise ValueError("concession rate must be positive and finite")
        self._concession_rate = concession_rate

    def acceptance_target(self, context: DecisionContext) -> float:
        offer = context.outstanding_offer
        if offer is None:
            return 1.0
        opponent_prices = (
            message.price
            for message in context.history
            if message.sender_id == offer.sender_id and message.price is not None
        )
        span = context.domain.max_price - context.domain.min_price
        direction = -1 if context.role is AgentRole.BUYER else 1
        target = 1.0
        previous = next(opponent_prices, None)
        for price in opponent_prices:
            assert previous is not None
            improvement = direction * (price - previous) / span
            if improvement > 0:
                target = max(0.0, target - self._concession_rate * improvement)
            previous = price
        return target

    def propose(self, context: DecisionContext) -> float:
        return price_for_utility(context, self.acceptance_target(context))
