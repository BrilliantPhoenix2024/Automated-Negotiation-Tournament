"""Run deterministic protocol demonstrations from the repository root."""

import tomllib
from dataclasses import replace
from pathlib import Path

from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.protocol import (
    Decision,
    DecisionContext,
    MessageType,
    NegotiationPolicy,
    NegotiationSession,
)
from negotiation_tournament.scenario import NegotiationScenario


def scripted(*steps: tuple[MessageType, float | None]) -> NegotiationPolicy:
    """Return a one-session fixture that follows a predefined action sequence."""
    remaining = iter(steps)

    def decide(context: DecisionContext) -> Decision:
        kind, price = next(remaining)
        offer = context.outstanding_offer
        return Decision(kind, price, offer.message_number if offer else None)

    return decide


def show(
    label: str,
    scenario: NegotiationScenario,
    buyer_policy: NegotiationPolicy,
    seller_policy: NegotiationPolicy,
) -> None:
    buyer, seller = scenario.create_agents()
    result = NegotiationSession(buyer, seller).run(buyer_policy, seller_policy)
    roles = {buyer.agent_id: buyer.role, seller.agent_id: seller.role}
    print(f"\n{label}")
    for message in result.history:
        price = "" if message.price is None else f" {message.price:g}"
        print(
            f"  round {message.round_number} | "
            f"{roles[message.sender_id]} -> {roles[message.receiver_id]} | "
            f"{message.kind}{price}"
        )
    print(
        f"  {result.reason} | price={result.agreed_price} | "
        f"buyer utility={result.buyer_utility:.3f} | seller utility={result.seller_utility:.3f}"
    )


def main() -> None:
    with Path("configs/example_negotiation.toml").open("rb") as file:
        settings = tomllib.load(file)
    base = NegotiationScenario(domain=PriceDomain(**settings.pop("domain")), **settings)
    offer, counter, accept, reject = MessageType
    print("Scripted protocol test fixtures")
    show(
        "Agreement after counteroffers",
        base,
        scripted((offer, 10), (counter, 50)),
        scripted((counter, 90), (accept, None)),
    )
    show(
        "Deadline expiration",
        replace(base, max_rounds=2),
        scripted((offer, 10), (reject, None)),
        scripted((counter, 90)),
    )
    show(
        "Non-overlapping reservations (buyer 30, seller 70)",
        replace(base, buyer_reservation_price=30, seller_reservation_price=70),
        scripted((offer, 30), (reject, None)),
        scripted((counter, 70)),
    )
    show(
        "Boundary agreement (both reservations 50)",
        replace(base, buyer_reservation_price=50, seller_reservation_price=50),
        scripted((offer, 50)),
        scripted((accept, None)),
    )
    show(
        "Explicit rejection despite reservation feasibility",
        base,
        scripted((offer, 50)),
        scripted((reject, None)),
    )


if __name__ == "__main__":
    main()
