"""Shared strategy behavior for the alternating-offers policy interface."""

from abc import ABC, abstractmethod

from ..agents import AgentRole
from ..domain import _validate_finite_price
from ..protocol import Decision, DecisionContext, MessageType


def price_for_utility(context: DecisionContext, target: float) -> float:
    """Find the least favorable representable price that meets the target."""
    if not 0 <= target <= 1:
        raise ValueError("target utility must be within [0, 1]")
    favorable, unfavorable = context.domain.min_price, context.domain.max_price
    if context.role is AgentRole.SELLER:
        favorable, unfavorable = unfavorable, favorable
    if target == 1:
        return favorable

    def meets_target(price: float) -> bool:
        return context.is_acceptable(price) and context.utility(price) >= target

    if meets_target(unfavorable):
        return unfavorable
    # Invert the monotone utility by bracketing the target. Keeping one
    # feasible endpoint avoids rounding across the reservation boundary.
    while True:
        midpoint = favorable + (unfavorable - favorable) / 2
        if midpoint in (favorable, unfavorable):
            return favorable
        if meets_target(midpoint):
            favorable = midpoint
        else:
            unfavorable = midpoint


class Strategy(ABC):
    """Callable policy with shared reservation and deadline checks."""

    def __call__(self, context: DecisionContext, /) -> Decision:
        offer = context.outstanding_offer
        if offer is None:
            return Decision(MessageType.OFFER, price=self.propose(context))

        assert offer.price is not None
        threshold = self.acceptance_target(context)
        if (
            context.is_acceptable(offer.price)
            and context.utility(offer.price) >= threshold
        ):
            return Decision(MessageType.ACCEPT, reply_to=offer.message_number)
        if context.rounds >= context.max_rounds:
            return Decision(MessageType.REJECT, reply_to=offer.message_number)
        return Decision(
            MessageType.COUNTEROFFER,
            price=self.propose(context),
            reply_to=offer.message_number,
        )

    @abstractmethod
    def propose(self, context: DecisionContext) -> float:
        """Return a reservation-feasible price for the next round."""

    @abstractmethod
    def acceptance_target(self, context: DecisionContext) -> float:
        """Return the minimum utility required to accept the current offer."""


class TimeConceder(Strategy):
    """Shared time-dependent concession curve for the two conceders."""

    def __init__(self, beta: float) -> None:
        _validate_finite_price(beta, "beta")
        if beta <= 0:
            raise ValueError("beta must be positive and finite")
        self._beta = beta

    def target_utility(self, progress: float) -> float:
        """Return the target utility at normalized progress in [0, 1]."""
        if not 0 <= progress <= 1:
            raise ValueError("progress must be within [0, 1]")
        return 1 - progress**self._beta

    def propose(self, context: DecisionContext) -> float:
        progress = context.rounds / max(1, context.max_rounds - 1)
        return price_for_utility(context, self.target_utility(progress))

    def acceptance_target(self, context: DecisionContext) -> float:
        if context.max_rounds == 1:
            return 0.0
        progress = (context.rounds - 1) / (context.max_rounds - 1)
        return self.target_utility(progress)
