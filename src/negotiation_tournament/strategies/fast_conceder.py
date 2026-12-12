"""Time-dependent strategy that concedes quickly with its default exponent."""

from .base import TimeConceder


class FastConceder(TimeConceder):
    def __init__(self, beta: float = 0.5) -> None:
        super().__init__(beta)
