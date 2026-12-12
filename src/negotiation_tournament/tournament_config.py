"""Validated configuration for the sequential tournament runner."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType

from .domain import PriceDomain, validate_max_rounds
from .scenario import NegotiationScenario
from .strategies import create_strategy


class StartingPolicy(StrEnum):
    BALANCED = "balanced"
    BUYER = "buyer"
    SELLER = "seller"


@dataclass(frozen=True)
class TournamentConfig:
    scenario_id: str
    domain: PriceDomain
    buyer_reservation_price: float
    seller_reservation_price: float
    buyer_deadline: int
    seller_deadline: int
    repetitions: int
    master_seed: int
    starting_agent: StartingPolicy
    output_dir: Path
    strategies: tuple[str, ...]
    strategy_parameters: Mapping[str, Mapping[str, object]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        if not isinstance(self.scenario_id, str) or not self.scenario_id.strip():
            raise ValueError("scenario_id must be a non-empty string")
        if not isinstance(self.domain, PriceDomain):
            raise ValueError("domain must be a PriceDomain")
        for deadline in (self.buyer_deadline, self.seller_deadline):
            validate_max_rounds(deadline)
        NegotiationScenario(
            self.domain,
            self.buyer_reservation_price,
            self.seller_reservation_price,
            self.effective_deadline,
        )
        if type(self.repetitions) is not int or self.repetitions < 1:
            raise ValueError("repetitions must be a positive integer")
        if type(self.master_seed) is not int or not 0 <= self.master_seed < 2**64:
            raise ValueError("master_seed must be an unsigned 64-bit integer")
        if not isinstance(self.starting_agent, StartingPolicy):
            raise ValueError("starting_agent must be balanced, buyer, or seller")
        if not isinstance(self.output_dir, Path):
            raise ValueError("output_dir must be a path")
        if (
            not isinstance(self.strategies, (tuple, list))
            or not self.strategies
            or not all(isinstance(name, str) for name in self.strategies)
        ):
            raise ValueError("strategies must be a non-empty sequence of names")
        if len(set(self.strategies)) != len(self.strategies):
            raise ValueError("duplicate strategy identifiers")
        if not isinstance(self.strategy_parameters, Mapping):
            raise ValueError("strategy_parameters must be a table")
        unused = self.strategy_parameters.keys() - set(self.strategies)
        if unused:
            raise ValueError(f"parameters for unconfigured strategies: {unused}")
        parameters = {}
        for name in self.strategies:
            supplied = self.strategy_parameters.get(name, {})
            if not isinstance(supplied, Mapping):
                raise ValueError(f"parameters for {name} must be a table")
            options = dict(supplied)
            if name == "random" and "seed" in options:
                raise ValueError(
                    "configure master_seed instead of a random strategy seed"
                )
            try:
                create_strategy(name, **options)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"invalid strategy configuration for {name}: {error}"
                ) from error
            parameters[name] = MappingProxyType(options)
        object.__setattr__(self, "strategies", tuple(self.strategies))
        object.__setattr__(self, "strategy_parameters", MappingProxyType(parameters))

    @property
    def effective_deadline(self) -> int:
        return min(self.buyer_deadline, self.seller_deadline)

    @property
    def session_count(self) -> int:
        return len(self.strategies) ** 2 * self.repetitions


def load_config(path: Path) -> TournamentConfig:
    """Load a tournament TOML file. Relative output paths use the working directory."""
    with path.open("rb") as source:
        values = tomllib.load(source)
    try:
        return config_from_mapping(values)
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"{path}: {error}") from error


def config_from_mapping(settings: Mapping[str, object]) -> TournamentConfig:
    """Validate the configuration shared by TOML and tournament manifests."""
    values = dict(settings)
    bounds = values.pop("domain")
    if not isinstance(bounds, Mapping):
        raise ValueError("domain must be a table")
    domain = PriceDomain(**bounds)
    starting_agent = StartingPolicy(values.pop("starting_agent"))
    output = values.pop("output_dir")
    if not isinstance(output, str) or not output.strip():
        raise ValueError("output_dir must be a non-empty path string")
    return TournamentConfig(
        domain=domain, starting_agent=starting_agent, output_dir=Path(output), **values
    )
