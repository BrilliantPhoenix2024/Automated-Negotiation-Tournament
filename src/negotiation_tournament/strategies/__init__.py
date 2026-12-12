"""Production negotiation policies and their per-session factory."""

from collections.abc import Callable
from types import MappingProxyType

from .base import Strategy
from .fast_conceder import FastConceder
from .random_strategy import RandomStrategy
from .slow_conceder import SlowConceder
from .tit_for_tat import TitForTat

_FACTORIES = MappingProxyType[str, Callable[..., Strategy]](
    {
        "fast_conceder": FastConceder,
        "slow_conceder": SlowConceder,
        "tit_for_tat": TitForTat,
        "random": RandomStrategy,
    }
)


def create_strategy(name: str, **options: object) -> Strategy:
    """Create a fresh policy using the chosen strategy's keyword options."""
    try:
        factory = _FACTORIES[name]
    except KeyError as error:
        raise ValueError(f"unknown negotiation strategy: {name!r}") from error
    return factory(**options)
