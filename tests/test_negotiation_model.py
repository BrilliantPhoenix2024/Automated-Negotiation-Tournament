"""Verify the Phase 02 model without a protocol or strategy."""

import tomllib
from pathlib import Path

import pytest

from negotiation_tournament.agents import AgentRole, BuyerAgent, SellerAgent
from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.scenario import NegotiationScenario
from negotiation_tournament.utility import buyer_utility, seller_utility

DOMAIN = PriceDomain(0, 100)


@pytest.mark.parametrize(
    ("price", "expected_buyer", "expected_seller"),
    [(0, 1, -0.25), (20, 0.75, 0), (50, 0.375, 0.375), (80, 0, 0.75), (100, -0.25, 1)],
)
def test_linear_utility(
    price: float, expected_buyer: float, expected_seller: float
) -> None:
    assert buyer_utility(DOMAIN, 80, price) == pytest.approx(expected_buyer)
    assert seller_utility(DOMAIN, 20, price) == pytest.approx(expected_seller)


def test_utility_is_strictly_monotonic() -> None:
    prices = range(0, 101, 10)
    buyer_values = [buyer_utility(DOMAIN, 80, price) for price in prices]
    seller_values = [seller_utility(DOMAIN, 20, price) for price in prices]
    assert all(first > second for first, second in zip(buyer_values, buyer_values[1:]))
    assert all(first < second for first, second in zip(seller_values, seller_values[1:]))


def test_agent_reservation_boundaries_and_disagreement() -> None:
    buyer, seller = NegotiationScenario(DOMAIN, 80, 20, 20).create_agents()
    assert buyer.is_acceptable(80)
    assert not buyer.is_acceptable(81)
    assert buyer.utility(81) < 0
    assert seller.is_acceptable(20)
    assert not seller.is_acceptable(19)
    assert seller.utility(19) < 0
    assert buyer.disagreement_utility == seller.disagreement_utility == 0


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [(5, 5), (10, 5), (float("nan"), 100), (0, float("inf")), (-1e308, 1e308)],
)
def test_invalid_price_bounds(minimum: float, maximum: float) -> None:
    with pytest.raises(ValueError):
        PriceDomain(minimum, maximum)


@pytest.mark.parametrize("price", [-1, 101, float("nan"), float("inf"), -float("inf")])
def test_invalid_prices_and_reservations(price: float) -> None:
    buyer, seller = NegotiationScenario(DOMAIN, 80, 20, 20).create_agents()
    for agent in (buyer, seller):
        with pytest.raises(ValueError):
            agent.utility(price)
        with pytest.raises(ValueError):
            agent.is_acceptable(price)
    with pytest.raises(ValueError):
        BuyerAgent(DOMAIN, 20, price)
    with pytest.raises(ValueError):
        SellerAgent(DOMAIN, 20, price)


def test_zero_denominators_are_rejected() -> None:
    with pytest.raises(ValueError, match="denominator"):
        NegotiationScenario(DOMAIN, 0, 20, 20)
    with pytest.raises(ValueError, match="denominator"):
        NegotiationScenario(DOMAIN, 80, 100, 20)


def test_reservations_at_the_other_end_of_the_domain_are_valid() -> None:
    buyer, seller = NegotiationScenario(DOMAIN, 100, 0, 1).create_agents()
    assert buyer.utility(100) == seller.utility(0) == 0
    assert buyer.utility(0) == seller.utility(100) == 1


@pytest.mark.parametrize("rounds", [0, -1, 1.5, True, float("nan"), float("inf")])
def test_invalid_deadlines(rounds: int) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        NegotiationScenario(DOMAIN, 80, 20, rounds)
    with pytest.raises(ValueError, match="positive integer"):
        BuyerAgent(DOMAIN, rounds, 80)
    with pytest.raises(ValueError, match="positive integer"):
        SellerAgent(DOMAIN, rounds, 20)


@pytest.mark.parametrize(
    ("buyer_price", "seller_price", "overlap"), [(80, 20, True), (50, 50, True), (20, 80, False)]
)
def test_reservation_overlap(
    buyer_price: float, seller_price: float, overlap: bool
) -> None:
    scenario = NegotiationScenario(DOMAIN, buyer_price, seller_price, 20)
    buyer, seller = scenario.create_agents()
    assert scenario.has_reservation_overlap is overlap
    assert (buyer.is_acceptable(50) and seller.is_acceptable(50)) is overlap


def test_agents_are_independent_of_opponent_configuration() -> None:
    buyer_a, seller_a = NegotiationScenario(DOMAIN, 80, 20, 20).create_agents()
    buyer_b, seller_b = NegotiationScenario(DOMAIN, 80, 40, 20).create_agents()
    assert buyer_a.role is buyer_b.role is AgentRole.BUYER
    assert seller_a.role is seller_b.role is AgentRole.SELLER
    assert len({buyer_a.agent_id, buyer_b.agent_id, seller_a.agent_id, seller_b.agent_id}) == 4
    assert buyer_a.utility(30) == buyer_b.utility(30)
    assert buyer_a.is_acceptable(30) == buyer_b.is_acceptable(30)
    assert seller_a.is_acceptable(30)
    assert not seller_b.is_acceptable(30)
    assert "_reservation_price" not in repr(buyer_a)
    assert "_reservation_price" not in repr(seller_a)
    assert set(vars(buyer_a)) == {"domain", "max_rounds", "_reservation_price", "agent_id"}


def test_agents_can_have_independent_round_limits() -> None:
    assert BuyerAgent(DOMAIN, 1, 80).max_rounds == 1
    assert SellerAgent(DOMAIN, 30, 20).max_rounds == 30


def test_example_configuration() -> None:
    config_path = Path(__file__).resolve().parents[1] / "configs" / "example_negotiation.toml"
    with config_path.open("rb") as file:
        settings = tomllib.load(file)
    scenario = NegotiationScenario(domain=PriceDomain(**settings.pop("domain")), **settings)
    buyer, seller = scenario.create_agents()
    assert scenario.domain == DOMAIN
    assert buyer.max_rounds == seller.max_rounds == 20
    assert buyer.utility(80) == seller.utility(20) == 0
