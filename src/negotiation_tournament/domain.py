"""Public price bounds and validation for single-issue negotiations."""

import math
from dataclasses import dataclass


def _validate_finite_price(value: float, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        finite = math.isfinite(value)
    except OverflowError as error:
        raise ValueError(f"{name} must be a finite number") from error
    if not finite:
        raise ValueError(f"{name} must be a finite number")


@dataclass(frozen=True)
class PriceDomain:
    """Inclusive price bounds with a positive, finite span."""

    min_price: float
    max_price: float

    def __post_init__(self) -> None:
        _validate_finite_price(self.min_price, "minimum price")
        _validate_finite_price(self.max_price, "maximum price")
        if self.min_price >= self.max_price or not math.isfinite(
            self.max_price - self.min_price
        ):
            raise ValueError("price bounds must have a positive, finite span")

    def validate_price(self, price: float, name: str = "offer price") -> None:
        """Raise ValueError unless the price is finite and inside the domain."""
        _validate_finite_price(price, name)
        if not self.min_price <= price <= self.max_price:
            raise ValueError(f"{name} must be within the price domain")


def validate_max_rounds(max_rounds: int) -> None:
    """Require a positive integer round limit."""
    if isinstance(max_rounds, bool) or not isinstance(max_rounds, int) or max_rounds < 1:
        raise ValueError("maximum rounds must be a positive integer")
