"""Strategy with independently seeded proposals and acceptance thresholds."""

from random import Random

from ..protocol import DecisionContext
from .base import Strategy, price_for_utility


class RandomStrategy(Strategy):
    def __init__(self, seed: int | None = None) -> None:
        if seed is not None and type(seed) is not int:
            raise ValueError("seed must be an integer or None")
        self._rng = Random(seed)

    def propose(self, context: DecisionContext) -> float:
        favorable = price_for_utility(context, 1)
        reservation = price_for_utility(context, 0)
        lower, upper = sorted((favorable, reservation))
        return min(upper, self._rng.uniform(lower, upper))

    def acceptance_target(self, context: DecisionContext) -> float:
        return self._rng.random()
