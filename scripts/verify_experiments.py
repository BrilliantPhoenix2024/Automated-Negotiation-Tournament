"""Independently verify Phase 07 from raw CSV prices and detailed histories."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def _read_json(path: Path):
    return json.loads(path.read_bytes())


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _mean(values: list[Decimal]) -> Decimal | None:
    return sum(values) / len(values) if values else None


def _equal(actual, expected: Decimal | int | None, label: str) -> None:
    if expected is None:
        _check(actual is None or actual == "", f"{label} should be undefined")
    else:
        _check(
            abs(Decimal(str(actual)) - expected) <= Decimal("1e-12"),
            f"{label} mismatch",
        )


def _raw_metrics(
    rows: list[dict], strategy: str | None = None, role: str | None = None
) -> dict:
    agreement_rounds, fairness = [], []
    utilities = {
        (seat, condition): []
        for seat in ("buyer", "seller", "agent", "joint")
        for condition in ("all", "agreed")
    }
    for row in rows:
        buyer = seller = Decimal(0)
        if row["agreed"] == "True":
            price, rb, rs, lower, upper = (
                Decimal(row[key])
                for key in (
                    "agreed_price",
                    "buyer_reservation_price",
                    "seller_reservation_price",
                    "min_price",
                    "max_price",
                )
            )
            _check(
                lower <= rs <= price <= rb <= upper,
                f"infeasible agreement {row['session_id']}",
            )
            gb, gs = rb - price, price - rs
            buyer, seller = gb / (rb - lower), gs / (upper - rs)
            agreement_rounds.append(Decimal(row["rounds"]))
            if gb or gs:
                fairness.append((gb + gs) ** 2 / (2 * (gb**2 + gs**2)))
        else:
            _check(
                row["agreed"] == "False" and row["agreed_price"] == "",
                "invalid disagreement",
            )
        _equal(row["buyer_utility"], buyer, f"{row['session_id']} buyer utility")
        _equal(row["seller_utility"], seller, f"{row['session_id']} seller utility")
        conditions = ("all", "agreed") if row["agreed"] == "True" else ("all",)
        for condition in conditions:
            utilities["joint", condition].append(buyer + seller)
            for seat, value in (("buyer", buyer), ("seller", seller)):
                if role in (None, seat) and strategy in (None, row[f"{seat}_strategy"]):
                    utilities[seat, condition].append(value)
                    utilities["agent", condition].append(value)
    return {
        "sessions": len(rows),
        "agreements": len(agreement_rounds),
        "disagreements": len(rows) - len(agreement_rounds),
        "agreement_rate": Decimal(len(agreement_rounds)) / len(rows) if rows else None,
        **{
            f"{seat}_utility_{condition}_{stat}": value
            for (seat, condition), sample in utilities.items()
            for stat, value in (("mean", _mean(sample)), ("n", len(sample)))
        },
        "rounds_to_agreement_mean": _mean(agreement_rounds),
        "fairness_mean": _mean(fairness),
        "fairness_n": len(fairness),
        "fairness_undefined_sessions": len(rows) - len(fairness),
        "fairness_undefined_agreements": len(agreement_rounds) - len(fairness),
    }


def _verify_groups(raw: list[dict], evaluated: Path, names: list[str]) -> None:
    for file, fieldnames, expected in (
        ("matchup_metrics.csv", ("buyer_strategy", "seller_strategy"), len(names) ** 2),
        ("strategy_metrics.csv", ("strategy",), len(names)),
        ("role_metrics.csv", ("strategy", "role"), 2 * len(names)),
        (
            "starting_role_metrics.csv",
            ("starting_role", "strategy"),
            2 * (len(names) + 1),
        ),
    ):
        reports = _read_csv(evaluated / file)
        keys = {tuple(row[key] for key in fieldnames) for row in reports}
        _check(len(reports) == len(keys) == expected, f"{file}: incorrect group count")
        for row in reports:
            strategy, role = row.get("strategy") or None, row.get("role")
            group = [
                session
                for session in raw
                if all(session[key] == row[key] for key in fieldnames if key in session)
                and (
                    strategy is None
                    or any(
                        session[f"{seat}_strategy"] == strategy
                        for seat in ("buyer", "seller")
                        if role in (None, seat)
                    )
                )
            ]
            for key, value in _raw_metrics(group, strategy, role).items():
                _equal(
                    row[key],
                    value,
                    f"{file} {tuple(row[k] for k in fieldnames)}: {key}",
                )


def _verify_histories(
    rows: list[dict], details: list[dict], metrics: list[dict]
) -> None:
    for row, detail, session in zip(rows, details, metrics, strict=True):
        _check(
            row
            == {
                k: "" if v is None else str(v)
                for k, v in detail.items()
                if k != "history"
            },
            "raw CSV/JSON mismatch",
        )
        _check(row["session_id"] == session["session_id"], "session metric ID mismatch")
        rounds = int(row["rounds"])
        deadline = min(int(row["buyer_deadline"]), int(row["seller_deadline"]))
        history = detail["history"]
        _check(
            1 <= rounds <= deadline
            and rounds == int(row["offers"])
            and len(history) == int(row["messages"]) == rounds + 1,
            "invalid deadline or history length",
        )
        first = row["starting_role"]
        other = "seller" if first == "buyer" else "buyer"
        for number, message in enumerate(history, 1):
            sender, receiver = (first, other) if number % 2 else (other, first)
            _check(
                (
                    message["session_id"],
                    message["sender_id"],
                    message["receiver_id"],
                    message["message_number"],
                    message["round_number"],
                    message["reply_to"],
                )
                == (
                    row["session_id"],
                    row[f"{sender}_id"],
                    row[f"{receiver}_id"],
                    number,
                    min(number, rounds),
                    number - 1 if number > 1 else None,
                ),
                "invalid message chronology or routing",
            )
            if number <= rounds:
                _check(
                    message["kind"] == ("offer" if number == 1 else "counteroffer"),
                    "invalid proposal action",
                )
                price = Decimal(str(message["price"]))
                reservation = Decimal(row[f"{sender}_reservation_price"])
                _check(
                    Decimal(row["min_price"]) <= price <= Decimal(row["max_price"]),
                    "quote outside the domain",
                )
                _check(
                    price <= reservation if sender == "buyer" else price >= reservation,
                    "quote violates sender reservation",
                )
        if row["agreed"] == "True":
            _check(
                history[-1]["kind"] == "accept"
                and row["termination_reason"] == "agreement"
                and detail["agreed_price"] == history[-2]["price"],
                "invalid accepted price or reason",
            )
        else:
            reason = "deadline_expired" if rounds == deadline else "rejected"
            _check(
                history[-1]["kind"] == "reject" and row["termination_reason"] == reason,
                "invalid disagreement reason",
            )
        _check(history[-1]["price"] is None, "terminal response has a price")
        _equal(
            session["fairness"],
            _raw_metrics([row])["fairness_mean"],
            "session fairness",
        )


def _deterministic_signatures(details: list[dict]) -> dict:
    return {
        (row["buyer_strategy"], row["seller_strategy"], row["repetition"]): (
            row["starting_role"],
            row["agreed_price"],
            row["buyer_utility"],
            row["seller_utility"],
            row["termination_reason"],
            tuple(
                (
                    msg["sender_id"] == row["buyer_id"],
                    msg["kind"],
                    msg["round_number"],
                    msg["price"],
                    msg["reply_to"],
                )
                for msg in row["history"]
            ),
        )
        for row in details
        if "random" not in (row["buyer_strategy"], row["seller_strategy"])
    }


def verify(directory: Path) -> dict:
    manifest = _read_json(directory / "experiments_manifest.json")
    _check(manifest["status"] == "completed", "experiment manifest is incomplete")
    totals = Counter()
    seeds = []
    seed_config = {
        case["configuration_id"] for case in manifest["cases"] if case["group"] == "E05"
    }
    for identifier, entry in manifest["configurations"].items():
        payload = json.dumps(
            entry["configuration"],
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        _check(
            hashlib.sha256(payload.encode("ascii")).hexdigest() == identifier,
            "configuration identifier mismatch",
        )
        raw = directory / entry["raw"]
        evaluated = directory / entry["evaluation"]
        rows = _read_csv(raw / "tournament_sessions.csv")
        details = _read_json(raw / "tournament_details.json")
        _check(
            len({row["session_id"] for row in rows})
            == len(rows)
            == entry["expected_sessions"],
            f"{identifier}: missing or duplicate sessions",
        )
        metrics = _raw_metrics(rows)
        report = _read_json(evaluated / "overall_metrics.json")
        for key, value in metrics.items():
            _equal(report[key], value, f"{entry['primary_case']}: {key}")
        _verify_groups(rows, evaluated, entry["configuration"]["strategies"])
        _verify_histories(rows, details, _read_csv(evaluated / "session_metrics.csv"))
        pairs = Counter(
            (row["buyer_strategy"], row["seller_strategy"], row["starting_role"])
            for row in rows
        )
        if entry["configuration"]["starting_agent"] == "balanced":
            names, repetitions = (
                entry["configuration"]["strategies"],
                entry["configuration"]["repetitions"],
            )
            for buyer in names:
                for seller in names:
                    _check(
                        pairs[buyer, seller, "buyer"] == (repetitions + 1) // 2,
                        "buyer start imbalance",
                    )
                    _check(
                        pairs[buyer, seller, "seller"] == repetitions // 2,
                        "seller start imbalance",
                    )
        for key in (
            "sessions",
            "agreements",
            "disagreements",
            "fairness_n",
            "fairness_undefined_sessions",
            "fairness_undefined_agreements",
        ):
            totals[key] += metrics[key]
        if (
            entry["configuration"]["buyer_reservation_price"]
            < entry["configuration"]["seller_reservation_price"]
        ):
            _check(metrics["agreements"] == 0, "infeasible scenario had an agreement")
        if identifier in seed_config:
            seeds.append(_deterministic_signatures(details))
    cases = manifest["cases"]
    _check(
        len({case["case_id"] for case in cases}) == manifest["case_count"],
        "duplicate or missing cases",
    )
    reused = sum(
        case["completed_sessions"] for case in cases if case["reuses_case"] is not None
    )
    _check(
        reused == manifest["reused_sessions"]
        and manifest["completed_unique_sessions"] + reused
        == manifest["expected_case_session_references"],
        "incorrect reuse accounting",
    )
    for key, value in totals.items():
        expected = (
            manifest["completed_unique_sessions"]
            if key == "sessions"
            else manifest["unique_totals"][key]
        )
        _check(value == expected, f"unique total mismatch: {key}")
    if seeds:
        _check(
            all(seed == seeds[0] for seed in seeds),
            "non-Random histories vary across master seeds",
        )
        print(
            f"Identical non-Random histories for {len(seeds[0])} matchup repetitions across {len(seeds)} seeds."
        )
    print(
        f"Independent Decimal check: {len(manifest['configurations'])} configurations, {dict(totals)}."
    )
    return manifest


def _compare(first: Path, second: Path, names: tuple[str, ...]) -> None:
    for name in names:
        _check(
            (first / name).read_bytes() == (second / name).read_bytes(),
            f"Different {name}: {first} vs {second}",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("results/phase07"))
    parser.add_argument("--repeat", type=Path)
    parser.add_argument("--phase05", type=Path)
    parser.add_argument("--phase06", type=Path)
    args = parser.parse_args()
    manifest = verify(args.input)
    raw_files = ("tournament_sessions.csv", "tournament_details.json")
    evaluated_files = (
        "session_metrics.csv",
        "overall_metrics.json",
        "matchup_metrics.csv",
        "strategy_metrics.csv",
        "role_metrics.csv",
        "starting_role_metrics.csv",
        "evaluation_summary.md",
    )
    baseline = next(
        (case for case in manifest["cases"] if case["group"] == "E01"), None
    )
    if args.phase05 or args.phase06:
        _check(baseline is not None, "reference comparison requires E01")
        entry = manifest["configurations"][baseline["configuration_id"]]
        if args.phase05:
            _compare(args.input / entry["raw"], args.phase05, raw_files)
            print("E01 raw CSV and detailed JSON match Phase 05 byte for byte.")
        if args.phase06:
            _compare(args.input / entry["evaluation"], args.phase06, evaluated_files)
            print(
                "E01's seven scientific evaluation files match Phase 06 byte for byte."
            )
    if args.repeat:
        repeat = verify(args.repeat)
        for identifier, entry in repeat["configurations"].items():
            original = manifest["configurations"][identifier]
            _compare(
                args.input / original["raw"], args.repeat / entry["raw"], raw_files
            )
            _compare(
                args.input / original["evaluation"],
                args.repeat / entry["evaluation"],
                evaluated_files,
            )
        ids = {case["case_id"] for case in repeat["cases"]}
        for name in (
            "experiment_summary.csv",
            "strategy_summary.csv",
            "matchup_summary.csv",
        ):
            expected = [
                row for row in _read_csv(args.input / name) if row["case_id"] in ids
            ]
            _check(
                expected == _read_csv(args.repeat / name),
                f"Repeated comparative table differs: {name}",
            )
        print(
            f"Scientific outputs match for all {len(repeat['configurations'])} repeated configurations."
        )


if __name__ == "__main__":
    main()
