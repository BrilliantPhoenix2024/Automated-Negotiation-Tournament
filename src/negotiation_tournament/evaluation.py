"""Load and validate complete Phase 05 raw tournament exports."""

import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass, fields, replace
from pathlib import Path
from uuid import UUID, uuid5

from .agents import AgentRole
from .domain import PriceDomain
from .protocol import MessageType, NegotiationMessage, TerminationReason
from .tournament import ScheduledSession, SessionRecord, schedule_tournament
from .tournament_config import TournamentConfig, config_from_mapping
from .tournament_export import CSV_COLUMNS
from .utility import buyer_utility, seller_utility


@dataclass(frozen=True)
class EvaluationInput:
    config: TournamentConfig
    records: tuple[SessionRecord, ...]
    manifest: dict
    hashes: dict[str, str]
    histories_verified: bool


def _reject_constant(token: str) -> None:
    raise ValueError(f"non-finite JSON value: {token}")


def _finite_json_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"non-finite JSON value: {token}")
    return value


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON object key")
    return result


def _json(data: bytes):
    return json.loads(
        data,
        parse_constant=_reject_constant,
        parse_float=_finite_json_float,
        object_pairs_hook=_unique_object,
    )


def _number(value, from_csv: bool) -> int | float:
    if from_csv:
        try:
            value = int(value)
        except ValueError:
            value = float(value)
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("expected a finite number")
    return value


def _parse_record(row: dict, from_csv: bool) -> SessionRecord:
    expected = set(CSV_COLUMNS) if from_csv else set(CSV_COLUMNS) | {"history"}
    if not isinstance(row, dict) or set(row) != expected:
        raise ValueError("invalid session record fields")
    values = {}
    for field in fields(SessionRecord):
        name, kind = field.name, field.type
        if name == "history":
            continue
        value = row[name]
        if kind is int:
            value = int(value) if from_csv else value
            if type(value) is not int:
                raise ValueError(f"{name} must be an integer")
        elif kind is float or name == "agreed_price":
            if name == "agreed_price" and value == ("" if from_csv else None):
                value = None
            else:
                value = _number(value, from_csv)
        elif kind is bool:
            if from_csv and value in ("True", "False"):
                value = value == "True"
            if type(value) is not bool:
                raise ValueError("agreed must be a boolean")
        elif kind is str:
            if not isinstance(value, str) or not value:
                raise ValueError(f"{name} must be a non-empty string")
        else:
            if not isinstance(value, str):
                raise ValueError(f"{name} must be a string")
            value = kind(value)
        values[name] = value
    history = ()
    if not from_csv:
        if not isinstance(row["history"], list):
            raise ValueError("history must be an array")
        history = tuple(_parse_message(message) for message in row["history"])
    return SessionRecord(**values, history=history)


def _parse_message(message: dict) -> NegotiationMessage:
    if not isinstance(message, dict) or set(message) != {
        field.name for field in fields(NegotiationMessage)
    }:
        raise ValueError("invalid history message fields")
    for key in ("session_id", "sender_id", "receiver_id", "kind"):
        if not isinstance(message[key], str):
            raise ValueError(f"message {key} must be a string")
    return NegotiationMessage(
        **{
            **message,
            "session_id": UUID(message["session_id"]),
            "sender_id": UUID(message["sender_id"]),
            "receiver_id": UUID(message["receiver_id"]),
            "kind": MessageType(message["kind"]),
        }
    )


def _validate_history(record: SessionRecord, domain: PriceDomain) -> None:
    if len(record.history) != record.messages:
        raise ValueError("incomplete message history")
    active, waiting = record.buyer_id, record.seller_id
    if record.starting_role is AgentRole.SELLER:
        active, waiting = waiting, active
    for number, message in enumerate(record.history, 1):
        if (
            message.session_id != record.session_id
            or message.sender_id != active
            or message.receiver_id != waiting
            or message.message_number != number
            or message.round_number != min(number, record.rounds)
            or message.reply_to != (number - 1 if number > 1 else None)
        ):
            raise ValueError("invalid chronological history or reply reference")
        if number <= record.offers:
            kind = MessageType.OFFER if number == 1 else MessageType.COUNTEROFFER
            if message.kind is not kind or message.price is None:
                raise ValueError("invalid proposal in history")
            domain.validate_price(message.price)
            reservation_ok = (
                message.price <= record.buyer_reservation_price
                if active == record.buyer_id
                else message.price >= record.seller_reservation_price
            )
            if not reservation_ok:
                raise ValueError("proposal violates the sender's reservation")
        else:
            kind = MessageType.ACCEPT if record.agreed else MessageType.REJECT
            if message.kind is not kind:
                raise ValueError("history does not match the terminal outcome")
        active, waiting = waiting, active
    if record.agreed and record.history[-2].price != record.agreed_price:
        raise ValueError("agreed price does not match the accepted offer")


def _validate_record(
    record: SessionRecord,
    config: TournamentConfig,
    spec: ScheduledSession,
    has_history: bool,
) -> None:
    for field in fields(ScheduledSession):
        if getattr(record, field.name) != getattr(spec, field.name):
            raise ValueError(f"record does not match schedule field {field.name}")
    for name in (
        "scenario_id",
        "master_seed",
        "buyer_deadline",
        "seller_deadline",
        "effective_deadline",
        "buyer_reservation_price",
        "seller_reservation_price",
    ):
        if getattr(record, name) != getattr(config, name):
            raise ValueError(f"record does not match configuration field {name}")
    if (record.min_price, record.max_price) != (
        config.domain.min_price,
        config.domain.max_price,
    ):
        raise ValueError("record price bounds do not match configuration")
    if record.buyer_id != uuid5(
        record.session_id, AgentRole.BUYER
    ) or record.seller_id != uuid5(record.session_id, AgentRole.SELLER):
        raise ValueError("invalid participant identifiers")
    if not (
        1 <= record.rounds <= record.effective_deadline
        and record.rounds == record.offers == record.messages - 1
    ):
        raise ValueError("invalid round, offer, message, or deadline counts")
    price = record.agreed_price
    if record.agreed:
        if (
            record.termination_reason is not TerminationReason.AGREEMENT
            or price is None
            or not record.seller_reservation_price
            <= price
            <= record.buyer_reservation_price
        ):
            raise ValueError(
                "invalid agreement price, reservation constraint, or outcome"
            )
        expected_buyer = buyer_utility(
            config.domain, record.buyer_reservation_price, price
        )
        expected_seller = seller_utility(
            config.domain, record.seller_reservation_price, price
        )
        for observed, expected in (
            (record.buyer_utility, expected_buyer),
            (record.seller_utility, expected_seller),
        ):
            if not 0 <= observed <= 1 or not math.isclose(
                observed, expected, abs_tol=1e-12, rel_tol=1e-12
            ):
                raise ValueError("agreement utility does not match the utility model")
    else:
        reason = (
            TerminationReason.DEADLINE_EXPIRED
            if record.rounds == record.effective_deadline
            else TerminationReason.REJECTED
        )
        if (
            price is not None
            or record.buyer_utility != 0
            or record.seller_utility != 0
            or record.termination_reason is not reason
        ):
            raise ValueError(
                "invalid disagreement price, utility, or termination reason"
            )
    if has_history:
        _validate_history(record, config.domain)


def _read_records(data: bytes, *, from_csv: bool) -> tuple[SessionRecord, ...]:
    if from_csv:
        reader = csv.DictReader(
            io.StringIO(data.decode("utf-8"), newline=""), strict=True
        )
        if tuple(reader.fieldnames or ()) != CSV_COLUMNS:
            raise ValueError("invalid CSV header")
        rows = reader
    else:
        rows = _json(data)
        if not isinstance(rows, list):
            raise ValueError("detailed results must be an array")
    records = []
    seen = set()
    for index, row in enumerate(rows, 1):
        try:
            record = _parse_record(row, from_csv)
        except (ValueError, KeyError, TypeError, OverflowError) as error:
            raise ValueError(f"invalid record {index}: {error}") from error
        if record.session_id in seen:
            raise ValueError(
                f"duplicate session identifier at record {index}: {record.session_id}"
            )
        seen.add(record.session_id)
        records.append(record)
    return tuple(records)


def load_evaluation_input(directory: Path) -> EvaluationInput:
    """Validate a complete manifest, schedule and one or both raw record formats."""
    hashes = {}

    def read(name: str) -> bytes:
        data = (directory / name).read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        return data

    try:
        manifest = _json(read("tournament_manifest.json"))
        if (
            not isinstance(manifest, dict)
            or type(manifest.get("schema_version")) is not int
            or manifest["schema_version"] != 1
        ):
            raise ValueError("unsupported tournament schema version")
        if (
            manifest.get("status") != "completed"
            or manifest.get("execution_errors") != []
        ):
            raise ValueError("tournament is incomplete or contains execution errors")
        for name in ("python_version", "package_version"):
            if not isinstance(manifest.get(name), str) or not manifest[name]:
                raise ValueError(f"missing manifest {name}")
        config = config_from_mapping(manifest["configuration"])
        for key, expected in (
            ("expected_session_count", config.session_count),
            ("completed_session_count", config.session_count),
            ("master_seed", config.master_seed),
        ):
            if type(manifest.get(key)) is not int or manifest[key] != expected:
                raise ValueError(f"manifest {key} does not match configuration")
        csv_name, json_name = "tournament_sessions.csv", "tournament_details.json"
        csv_records = (
            _read_records(read(csv_name), from_csv=True)
            if (directory / csv_name).exists()
            else None
        )
        details = (
            _read_records(read(json_name), from_csv=False)
            if (directory / json_name).exists()
            else None
        )
        records = details if details is not None else csv_records
        if records is None or len(records) != config.session_count:
            raise ValueError("missing records or incorrect session count")
        if (
            details is not None
            and csv_records is not None
            and (
                tuple(replace(record, history=()) for record in details) != csv_records
            )
        ):
            raise ValueError("CSV and detailed JSON session records differ")
        for record, spec in zip(records, schedule_tournament(config), strict=True):
            try:
                _validate_record(record, config, spec, details is not None)
            except ValueError as error:
                raise ValueError(f"session {record.session_id}: {error}") from error
    except (csv.Error, KeyError, TypeError, OverflowError) as error:
        raise ValueError(f"invalid tournament export: {error}") from error
    return EvaluationInput(config, records, manifest, hashes, details is not None)
