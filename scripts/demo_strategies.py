"""Run four individual sessions with the production policies."""

import tomllib
from pathlib import Path

from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.protocol import NegotiationSession
from negotiation_tournament.scenario import NegotiationScenario
from negotiation_tournament.strategies import create_strategy


def main() -> None:
    with Path("configs/example_negotiation.toml").open("rb") as file:
        settings = tomllib.load(file)
    scenario = NegotiationScenario(
        domain=PriceDomain(**settings.pop("domain")), **settings
    )
    matchups = (
        ("fast_conceder", "slow_conceder"),
        ("slow_conceder", "tit_for_tat"),
        ("tit_for_tat", "random"),
        ("random", "fast_conceder"),
    )
    seed = 42
    print("Individual strategy demonstrations")
    for buyer_name, seller_name in matchups:
        buyer, seller = scenario.create_agents()
        buyer_policy = create_strategy(
            buyer_name, **({"seed": seed} if buyer_name == "random" else {})
        )
        seller_policy = create_strategy(
            seller_name, **({"seed": seed} if seller_name == "random" else {})
        )
        result = NegotiationSession(buyer, seller).run(buyer_policy, seller_policy)
        roles = {buyer.agent_id: buyer.role, seller.agent_id: seller.role}
        seed_label = seed if "random" in (buyer_name, seller_name) else "none"
        print(f"\nbuyer={buyer_name} | seller={seller_name} | seed={seed_label}")
        for message in result.history:
            price = "" if message.price is None else f" {message.price:.6f}"
            print(
                f"  round {message.round_number} | {roles[message.sender_id]} | {message.kind}{price}"
            )
        price_label = (
            "none" if result.agreed_price is None else f"{result.agreed_price:.6f}"
        )
        print(
            f"  rounds={result.rounds} | agreed={result.agreed} | price={price_label} | "
            f"buyer utility={result.buyer_utility:.6f} | seller utility={result.seller_utility:.6f} | "
            f"reason={result.reason}"
        )


if __name__ == "__main__":
    main()
