"""Time-dependent strategy that concedes slowly with its default exponent."""

from .base import TimeConceder


class SlowConceder(TimeConceder):
    def __init__(self, beta: float = 2.0) -> None:
        super().__init__(beta)
