"""Verify the tournament schedule, session isolation and raw exports."""

import csv
import hashlib
import json
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest

import negotiation_tournament.tournament as engine
from negotiation_tournament.agents import AgentRole, BuyerAgent, SellerAgent
from negotiation_tournament.cli import main
from negotiation_tournament.domain import PriceDomain
from negotiation_tournament.tournament import (
    derive_seed,
    execute_session,
    run_tournament,
    schedule_tournament,
)
from negotiation_tournament.tournament_config import (
    StartingPolicy,
    TournamentConfig,
    load_config,
)
from negotiation_tournament.tournament_export import export_tournament

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "tournament.toml"


@pytest.fixture
def config() -> TournamentConfig:
    return load_config(CONFIG)


def test_default_config_and_schedule(config: TournamentConfig) -> None:
    assert config.domain == PriceDomain(0, 100)
    assert (config.buyer_reservation_price, config.seller_reservation_price) == (80, 20)
    assert config.buyer_deadline == config.seller_deadline == 20
    assert config.master_seed == 42
    assert config.output_dir == Path("results/phase05")
    assert config.strategies == (
        "fast_conceder",
        "slow_conceder",
        "tit_for_tat",
        "random",
    )
    assert config.strategy_parameters["fast_conceder"] == {"beta": 0.5}
    schedule = schedule_tournament(config)
    assert (
        len({spec.session_id for spec in schedule})
        == len(schedule)
        == config.session_count
        == 480
    )
    assert schedule == schedule_tournament(config)
    ordered = Counter((s.buyer_strategy, s.seller_strategy) for s in schedule)
    assert ordered == dict.fromkeys(product(config.strategies, repeat=2), 30)
    starts = Counter(
        (s.buyer_strategy, s.seller_strategy, s.starting_role) for s in schedule
    )
    assert starts == {
        (b, s, role): 15
        for b, s in product(config.strategies, repeat=2)
        for role in AgentRole
    }
    labels = {(s.buyer_strategy, s.seller_strategy, s.repetition) for s in schedule}
    assert labels == set(product(config.strategies, config.strategies, range(1, 31)))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("strategies", ("unknown",)),
        ("strategies", ("random", "random")),
        ("strategies", ()),
        ("repetitions", 0),
        ("repetitions", True),
        ("repetitions", 1.5),
        ("master_seed", -1),
        ("master_seed", 2**64),
        ("master_seed", True),
        ("master_seed", 1.5),
        ("starting_agent", "invalid"),
        ("buyer_reservation_price", 0),
        ("seller_reservation_price", float("nan")),
        ("buyer_deadline", 0),
        ("seller_deadline", 1.5),
        ("strategy_parameters", {"fast_conceder": {"beta": -1}}),
        ("strategy_parameters", {"random": {"seed": 1}}),
        ("strategy_parameters", {"missing": {}}),
    ],
)
def test_invalid_config_fields(
    config: TournamentConfig, field: str, value: object
) -> None:
    if field == "strategies":
        config = replace(config, strategy_parameters={})
    with pytest.raises(ValueError):
        replace(config, **{field: value})


@pytest.mark.parametrize(
    ("policy", "counts"),
    [
        (StartingPolicy.BALANCED, (2, 1)),
        (StartingPolicy.BUYER, (3, 0)),
        (StartingPolicy.SELLER, (0, 3)),
    ],
)
def test_odd_repetitions_and_starting_policies(
    config: TournamentConfig, policy: StartingPolicy, counts: tuple[int, int]
) -> None:
    schedule = schedule_tournament(
        replace(config, repetitions=3, starting_agent=policy)
    )
    for buyer, seller in product(config.strategies, repeat=2):
        roles = Counter(
            s.starting_role
            for s in schedule
            if (s.buyer_strategy, s.seller_strategy) == (buyer, seller)
        )
        assert (roles[AgentRole.BUYER], roles[AgentRole.SELLER]) == counts


def test_stable_common_seeds_and_order_independent_random_sessions(
    config: TournamentConfig,
) -> None:
    expected = hashlib.sha256(
        b'["tournament-seed-v1",42,"synthetic-baseline",1,"buyer"]'
    ).digest()
    assert derive_seed(42, "synthetic-baseline", 1, AgentRole.BUYER) == int.from_bytes(
        expected[:8], "big"
    )
    tiny = replace(config, repetitions=2)
    schedule = schedule_tournament(tiny)
    assert len({s.buyer_seed for s in schedule if s.repetition == 1}) == 1
    assert len({s.seller_seed for s in schedule if s.repetition == 1}) == 1
    assert len({s.buyer_seed for s in schedule}) == 2
    assert all(s.buyer_seed != s.seller_seed for s in schedule)
    assert (
        schedule_tournament(replace(tiny, master_seed=43))[0].buyer_seed
        != schedule[0].buyer_seed
    )
    assert (
        schedule_tournament(replace(tiny, scenario_id="other"))[0].buyer_seed
        != schedule[0].buyer_seed
    )
    first = run_tournament(tiny)
    assert first.completed and first == run_tournament(tiny)
    reverse = tuple(execute_session(tiny, spec) for spec in reversed(schedule))
    assert reverse == first.records[::-1]


def test_agents_and_policies_are_fresh(
    config: TournamentConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    tiny = replace(
        config,
        strategies=("random",),
        strategy_parameters={},
        repetitions=2,
    )
    agents = []
    policies = []
    original_factory = engine.create_strategy

    def buyer(*args, **kwargs):
        agent = BuyerAgent(*args, **kwargs)
        agents.append(agent)
        return agent

    def seller(*args, **kwargs):
        agent = SellerAgent(*args, **kwargs)
        agents.append(agent)
        return agent

    def factory(*args, **kwargs):
        policy = original_factory(*args, **kwargs)
        policies.append(policy)
        return policy

    monkeypatch.setattr(engine, "BuyerAgent", buyer)
    monkeypatch.setattr(engine, "SellerAgent", seller)
    monkeypatch.setattr(engine, "create_strategy", factory)
    run = run_tournament(tiny)
    assert run.completed
    assert (
        len({id(agent) for agent in agents})
        == len({agent.agent_id for agent in agents})
        == 4
    )
    assert len({id(policy) for policy in policies}) == 4


def test_valid_disagreement_and_deadline(config: TournamentConfig) -> None:
    tiny = replace(
        config,
        repetitions=1,
        buyer_reservation_price=30,
        seller_reservation_price=70,
        buyer_deadline=2,
        seller_deadline=5,
    )
    run = run_tournament(tiny)
    assert run.completed and len(run.records) == 16
    for record in run.records:
        assert record.rounds == record.offers == record.effective_deadline == 2
        assert record.termination_reason == "deadline_expired"
        assert not record.agreed and record.agreed_price is None
        assert record.buyer_utility == record.seller_utility == 0


def test_session_error_is_reported_with_partial_export(
    config: TournamentConfig,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    tiny = replace(config, repetitions=2, output_dir=tmp_path)
    original = engine.execute_session

    def broken(settings, spec):
        if spec.repetition == 2:
            raise RuntimeError("test failure")
        return original(settings, spec)

    monkeypatch.setattr(engine, "execute_session", broken)
    run = run_tournament(tiny)
    assert not run.completed and len(run.records) == len(run.errors) == 1
    assert run.errors[0].session_id == schedule_tournament(tiny)[1].session_id
    assert (
        main(
            [
                "tournament",
                "--config",
                str(CONFIG),
                "--output",
                str(tmp_path),
                "--repetitions",
                "2",
            ]
        )
        == 1
    )
    assert "RuntimeError: test failure" in capsys.readouterr().err
    manifest = json.loads(
        (tmp_path / "tournament_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["status"] == "failed"
    assert manifest["completed_session_count"] == 1
    assert manifest["expected_session_count"] == 32
    assert manifest["execution_errors"][0]["error_type"] == "RuntimeError"


@pytest.mark.parametrize("nonfinite", [float("nan"), float("inf"), -float("inf")])
def test_record_rejects_nonfinite_values(
    config: TournamentConfig, nonfinite: float
) -> None:
    record = execute_session(config, schedule_tournament(config)[0])
    with pytest.raises(ValueError, match="buyer_utility"):
        replace(record, buyer_utility=nonfinite)
    with pytest.raises(ValueError, match="agreed price"):
        replace(record, agreed_price=nonfinite)


def test_export_schemas_and_histories(config: TournamentConfig, tmp_path: Path) -> None:
    tiny = replace(config, repetitions=1, buyer_deadline=3, output_dir=tmp_path)
    run = run_tournament(tiny)
    assert run.completed
    export_tournament(tiny, run)
    details = json.loads(
        (tmp_path / "tournament_details.json").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (tmp_path / "tournament_manifest.json").read_text(encoding="utf-8")
    )
    with (tmp_path / "tournament_sessions.csv").open(
        newline="", encoding="utf-8"
    ) as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len(details) == 16
    assert {row["agreed"] for row in details} == {True, False}
    assert manifest["status"] == "completed" and manifest["schema_version"] == 1
    assert (
        manifest["completed_session_count"]
        == manifest["expected_session_count"]
        == len(rows)
    )
    assert manifest["configuration"]["buyer_deadline"] == 3
    assert manifest["execution_errors"] == []
    for row, detail in zip(rows, details, strict=True):
        history = detail.pop("history")
        assert row == {
            field: "" if value is None else str(value)
            for field, value in detail.items()
        }
        assert len(history) == detail["messages"] == detail["offers"] + 1
        assert [msg["message_number"] for msg in history] == list(
            range(1, len(history) + 1)
        )
        assert history[-1]["reply_to"] == history[-2]["message_number"]
        if detail["agreed"]:
            assert history[-1]["kind"] == "accept"
            assert detail["agreed_price"] == history[-2]["price"]
            assert detail["buyer_utility"] >= 0 and detail["seller_utility"] >= 0
        else:
            assert detail["agreed_price"] is None and row["agreed_price"] == ""


def test_cli_tournament_help_and_overrides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as help_exit:
        main(["tournament", "--help"])
    assert help_exit.value.code == 0
    assert "--master-seed" in capsys.readouterr().out
    assert (
        main(
            [
                "tournament",
                "--config",
                str(CONFIG),
                "--output",
                str(tmp_path),
                "--repetitions",
                "1",
                "--master-seed",
                "123",
            ]
        )
        == 0
    )
    assert "Completed 16/16 sessions" in capsys.readouterr().out
    manifest = json.loads(
        (tmp_path / "tournament_manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["master_seed"] == 123


def test_cli_invalid_config(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    invalid = tmp_path / "invalid.toml"
    invalid.write_text(
        CONFIG.read_text(encoding="utf-8").replace('"balanced"', '"unknown"'),
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as failure:
        main(["tournament", "--config", str(invalid)])
    assert failure.value.code == 2
    assert "unknown" in capsys.readouterr().err
