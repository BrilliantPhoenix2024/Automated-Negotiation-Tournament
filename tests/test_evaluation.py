"""Verify metric definitions and validation of raw tournament exports."""

import csv
import json
from dataclasses import replace
from pathlib import Path
from uuid import UUID

import pytest

from negotiation_tournament.agents import AgentRole
from negotiation_tournament.cli import main
from negotiation_tournament.evaluation import load_evaluation_input
from negotiation_tournament.metrics import (
    evaluate,
    jain_fairness,
    session_metrics,
    summarize,
)
from negotiation_tournament.protocol import TerminationReason
from negotiation_tournament.tournament import SessionRecord, run_tournament
from negotiation_tournament.tournament_config import load_config
from negotiation_tournament.tournament_export import export_tournament

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "tournament.toml"


def manual_record(
    number: int, buyer: str, seller: str, price: int | None, rounds: int
) -> SessionRecord:
    return SessionRecord(
        session_id=UUID(int=number),
        scenario_id="manual",
        repetition=number,
        master_seed=0,
        buyer_seed=1,
        seller_seed=2,
        buyer_strategy=buyer,
        seller_strategy=seller,
        starting_role=AgentRole.BUYER if number % 2 else AgentRole.SELLER,
        min_price=0,
        max_price=100,
        buyer_reservation_price=80,
        seller_reservation_price=20,
        buyer_deadline=20,
        seller_deadline=20,
        effective_deadline=20,
        buyer_id=UUID(int=10 + number),
        seller_id=UUID(int=20 + number),
        agreed=price is not None,
        agreed_price=price,
        rounds=rounds,
        offers=rounds,
        messages=rounds + 1,
        buyer_utility={None: 0, 40: 0.5, 60: 0.25}[price],
        seller_utility={None: 0, 40: 0.25, 60: 0.5}[price],
        termination_reason=TerminationReason.REJECTED
        if price is None
        else TerminationReason.AGREEMENT,
        history=(),
    )


@pytest.fixture
def sample() -> tuple[SessionRecord, ...]:
    return (
        manual_record(1, "fast_conceder", "fast_conceder", 40, 2),
        manual_record(2, "slow_conceder", "fast_conceder", 60, 4),
        manual_record(3, "fast_conceder", "slow_conceder", None, 10),
    )


@pytest.mark.parametrize(
    ("indexes", "rate"), [((), None), ((0, 1), 1.0), ((2,), 0.0), ((0, 1, 2), 2 / 3)]
)
def test_agreement_rate_and_round_counts(sample, indexes, rate) -> None:
    summary = summarize(tuple(session_metrics(sample[index]) for index in indexes))
    assert summary["agreement_rate"] == rate
    assert summary["agreement_percent"] == (None if rate is None else rate * 100)
    if indexes == (0, 1, 2):
        assert summary["rounds_to_agreement_n"] == 2
        assert (
            summary["rounds_to_agreement_mean"]
            == summary["rounds_to_agreement_median"]
            == 3
        )
        assert (
            summary["rounds_to_agreement_min"],
            summary["rounds_to_agreement_max"],
        ) == (2, 4)
        assert summary["rounds_to_termination_mean"] == 16 / 3
    if indexes in ((), (2,)):
        assert summary["rounds_to_agreement_n"] == 0
        assert summary["rounds_to_agreement_mean"] is None


def test_utility_denominators_for_roles_and_self_play(sample) -> None:
    result = evaluate(
        sample, ("fast_conceder", "slow_conceder", "tit_for_tat", "random")
    )
    assert len(result.matchups) == 16 and len(result.strategies) == 4
    assert len(result.roles) == 8 and len(result.starting_roles) == 10
    assert sum(row["sessions"] for row in result.matchups) == 3
    assert (
        len(
            {(row["buyer_strategy"], row["seller_strategy"]) for row in result.matchups}
        )
        == 16
    )
    overall = result.overall
    assert (
        overall["buyer_utility_all_mean"] == overall["seller_utility_all_mean"] == 0.25
    )
    assert (
        overall["agent_utility_all_n"] == 6
        and overall["agent_utility_all_mean"] == 0.25
    )
    assert (
        overall["agent_utility_agreed_n"] == 4
        and overall["agent_utility_agreed_mean"] == 0.375
    )
    assert (
        overall["joint_utility_all_mean"] == 0.5
        and overall["joint_utility_agreed_mean"] == 0.75
    )
    fast = result.strategies[0]
    assert fast["sessions"] == 3 and fast["agreements"] == 2
    assert (
        fast["agent_utility_all_n"] == 4 and fast["agent_utility_all_mean"] == 1.25 / 4
    )
    assert (
        fast["agent_utility_agreed_n"] == 3
        and fast["agent_utility_agreed_mean"] == 1.25 / 3
    )
    assert fast["buyer_utility_all_mean"] == 0.25
    assert fast["seller_utility_all_mean"] == 0.375
    assert (
        result.roles[0]["sessions"] == 2
        and result.roles[0]["seller_utility_all_n"] == 0
    )
    assert (
        result.starting_roles[0]["sessions"] == 2
        and result.starting_roles[5]["sessions"] == 1
    )
    assert result.strategies[2]["agreement_rate"] is None


@pytest.mark.parametrize(
    ("buyer", "seller", "value"),
    [
        (30, 30, 1),
        (60, 0, 0.5),
        (40, 20, 0.9),
        (0, 0, None),
        (1e300, 1e300, 1),
        (5e-324, 5e-324, 1),
        (1, 1e-16, 0.5),
    ],
)
def test_fairness_numerics_and_symmetry(buyer, seller, value) -> None:
    expected = None if value is None else pytest.approx(value, abs=1e-14)
    assert jain_fairness(buyer, seller) == expected
    assert jain_fairness(seller, buyer) == expected


@pytest.mark.parametrize("value", [-0.001, -1e-16, float("nan"), float("inf")])
def test_fairness_rejects_bad_gains(value) -> None:
    with pytest.raises(ValueError, match="non-negative"):
        jain_fairness(value, 30)


def test_fairness_undefined_cases(sample) -> None:
    equal_reservations = replace(
        sample[0],
        buyer_reservation_price=40,
        seller_reservation_price=40,
        buyer_utility=0,
        seller_utility=0,
    )
    zero, disagreement = map(session_metrics, (equal_reservations, sample[2]))
    assert zero.buyer_gain == zero.seller_gain == 0 and zero.fairness is None
    assert (
        disagreement.buyer_gain
        is disagreement.seller_gain
        is disagreement.fairness
        is None
    )
    summary = summarize((zero, disagreement))
    assert summary["fairness_undefined_agreements"] == 1
    assert summary["fairness_undefined_sessions"] == 2
    assert summary["fairness_n"] == 0 and summary["fairness_mean"] is None


@pytest.fixture
def raw(tmp_path: Path) -> Path:
    directory = tmp_path / "raw"
    config = replace(
        load_config(CONFIG), repetitions=1, buyer_deadline=3, output_dir=directory
    )
    run = run_tournament(config)
    assert run.completed
    export_tournament(config, run)
    return directory


@pytest.mark.parametrize(
    "omit", [None, "tournament_sessions.csv", "tournament_details.json"]
)
def test_load_either_format_or_both(raw, omit) -> None:
    if omit:
        (raw / omit).unlink()
    source = load_evaluation_input(raw)
    assert len(source.records) == 16 and len(source.hashes) == (2 if omit else 3)
    assert source.histories_verified is (omit != "tournament_details.json")


@pytest.mark.parametrize(
    ("key", "value", "message"),
    [
        ("schema_version", 2, "schema version"),
        ("status", "failed", "incomplete"),
        ("completed_session_count", 15, "completed_session_count"),
        ("execution_errors", [{"message": "failure"}], "execution errors"),
    ],
)
def test_manifest_validation(raw, key, value, message) -> None:
    path = raw / "tournament_manifest.json"
    manifest = json.loads(path.read_bytes())
    manifest[key] = value
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_evaluation_input(raw)


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        ("duplicate", "duplicate session"),
        ("missing_row", "incorrect session count"),
        ("missing_field", "record fields"),
        ("utility", "utility does not match"),
        ("nonfinite", "non-finite"),
        ("rounds", "counts"),
        ("history", "incomplete message"),
        ("accept_price", "does not match the accepted offer"),
        ("disagreement", "invalid disagreement"),
    ],
)
def test_rejects_corrupt_details(raw, kind, message) -> None:
    path = raw / "tournament_details.json"
    rows = json.loads(path.read_bytes())
    (raw / "tournament_sessions.csv").unlink()
    agreement = next(row for row in rows if row["agreed"])
    if kind == "duplicate":
        rows[-1] = rows[0]
    elif kind == "missing_row":
        rows.pop()
    elif kind == "missing_field":
        del agreement["offers"]
    elif kind == "utility":
        agreement["buyer_utility"] = 0.123
    elif kind == "nonfinite":
        agreement["buyer_utility"] = float("nan")
    elif kind == "rounds":
        agreement["rounds"] = 21
    elif kind == "history":
        agreement["history"].pop()
    elif kind == "accept_price":
        price = 41 if agreement["agreed_price"] != 41 else 42
        agreement.update(
            agreed_price=price,
            buyer_utility=(80 - price) / 80,
            seller_utility=(price - 20) / 80,
        )
    else:
        next(row for row in rows if not row["agreed"])["agreed_price"] = 50
    path.write_text(json.dumps(rows), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_evaluation_input(raw)


def test_rejects_csv_json_mismatch(raw) -> None:
    path = raw / "tournament_sessions.csv"
    with path.open(newline="", encoding="utf-8") as data:
        rows = list(csv.DictReader(data))
    rows[0]["buyer_utility"] = "0.123"
    with path.open("w", newline="", encoding="utf-8") as data:
        writer = csv.DictWriter(data, fieldnames=tuple(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="CSV and detailed JSON"):
        load_evaluation_input(raw)


def test_cli_export_is_deterministic_and_preserves_undefined_fields(
    raw, tmp_path, capsys
) -> None:
    first, second = tmp_path / "one", tmp_path / "two"
    for output in (first, second):
        assert main(["evaluate", "--input", str(raw), "--output", str(output)]) == 0
    assert "Agreements:" in capsys.readouterr().out
    files = {path.name: path.read_bytes() for path in first.iterdir()}
    assert len(files) == 8 and files == {
        path.name: path.read_bytes() for path in second.iterdir()
    }
    manifest = json.loads(files["evaluation_manifest.json"])
    assert (
        manifest["status"] == "completed" and manifest["completed_session_count"] == 16
    )
    assert len(manifest["input_file_sha256"]) == 3
    rows = list(csv.DictReader(files["session_metrics.csv"].decode().splitlines()))
    assert all(
        row["buyer_gain"] == row["seller_gain"] == row["fairness"] == ""
        for row in rows
        if row["agreed"] == "False"
    )
    assert all(
        b"NaN" not in data and b"Infinity" not in data for data in files.values()
    )


def test_cli_rejects_missing_input(tmp_path, capsys) -> None:
    assert main(["evaluate", "--input", str(tmp_path)]) == 2
    assert "Invalid evaluation input" in capsys.readouterr().err


def test_all_disagreements_export_undefined_statistics(tmp_path) -> None:
    directory = tmp_path / "raw"
    output = tmp_path / "evaluation"
    config = replace(
        load_config(CONFIG),
        repetitions=1,
        buyer_reservation_price=30,
        seller_reservation_price=70,
        output_dir=directory,
    )
    export_tournament(config, run_tournament(config))
    assert main(["evaluate", "--input", str(directory), "--output", str(output)]) == 0
    overall = json.loads((output / "overall_metrics.json").read_bytes())
    assert overall["agreement_rate"] == 0
    assert overall["agent_utility_all_mean"] == 0
    assert overall["agent_utility_agreed_mean"] is None
    assert overall["rounds_to_agreement_mean"] is None
    assert overall["fairness_mean"] is None
