"""Linear utilities for valid offers in a bounded price domain.

Each reservation price gives zero utility. The preferred domain endpoint
gives one. Prices beyond the reservation price retain their negative utility.
Disagreement gives zero utility to both agents.
"""

import math
from typing import Final

from .domain import PriceDomain

DISAGREEMENT_UTILITY: Final[float] = 0.0


def _normalized_utility(gain: float, maximum_gain: float) -> float:
    if maximum_gain <= 0 or not math.isfinite(maximum_gain):
        raise ValueError("utility denominator must be positive and finite")
    utility = gain / maximum_gain
    if not math.isfinite(utility):
        raise ValueError("utility exceeds the finite floating-point range")
    return utility


def buyer_utility(domain: PriceDomain, reservation_price: float, price: float) -> float:
    """Return (reservation_price - price) / (reservation_price - min_price)."""
    domain.validate_price(reservation_price, "buyer reservation price")
    domain.validate_price(price)
    return _normalized_utility(
        reservation_price - price, reservation_price - domain.min_price
    )


def seller_utility(domain: PriceDomain, reservation_price: float, price: float) -> float:
    """Return (price - reservation_price) / (max_price - reservation_price)."""
    domain.validate_price(reservation_price, "seller reservation price")
    domain.validate_price(price)
    return _normalized_utility(
        price - reservation_price, domain.max_price - reservation_price
    )
