"""Load a declarative, one-factor experiment plan."""

import hashlib
import json
import re
import tomllib
from dataclasses import asdict, dataclass, fields, replace
from inspect import signature
from pathlib import Path

from .strategies import FastConceder, SlowConceder, TitForTat
from .tournament_config import TournamentConfig, load_config

GROUPS = (
    "E01",
    "E02",
    "E03",
    "E04",
    "E05",
    "E06",
    "E07",
    "E08",
)
_OVERRIDES = {
    "E01": set(),
    "E02": {"buyer_deadline", "seller_deadline"},
    "E03": {"buyer_reservation_price", "seller_reservation_price"},
    "E04": {"buyer_reservation_price", "seller_reservation_price"},
    "E05": {"master_seed"},
    "E06": set(),
    "E07": set(),
    "E08": set(),
}
_PARAMETERS = {
    "fast_conceder": (FastConceder, "beta"),
    "slow_conceder": (SlowConceder, "beta"),
    "tit_for_tat": (TitForTat, "concession_rate"),
}


def scientific_config(config: TournamentConfig) -> dict:
    """Return all scientific inputs, without the output path."""
    parameters = {
        name: dict(options) for name, options in config.strategy_parameters.items()
    }
    for name in config.strategies:
        if name in _PARAMETERS:
            policy, option = _PARAMETERS[name]
            default = signature(policy).parameters[option].default
            parameters[name][option] = float(parameters[name].get(option, default))
    return {
        **{
            field.name: getattr(config, field.name)
            for field in fields(config)
            if field.name not in {"domain", "output_dir", "strategy_parameters"}
        },
        "domain": asdict(config.domain),
        "strategy_parameters": parameters,
    }


def _configuration_id(config: TournamentConfig) -> str:
    payload = json.dumps(
        scientific_config(config),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class ExperimentCase:
    identifier: str
    group: str
    label: str
    question: str
    config: TournamentConfig
    configuration_id: str
    focus_strategy: str | None = None
    parameter_name: str | None = None
    parameter_value: float | None = None


@dataclass(frozen=True)
class ExperimentPlan:
    output_dir: Path
    cases: tuple[ExperimentCase, ...]

    @property
    def unique_cases(self) -> tuple[ExperimentCase, ...]:
        unique = {}
        for case in self.cases:
            unique.setdefault(case.configuration_id, case)
        return tuple(unique.values())

    @property
    def expected_unique_sessions(self) -> int:
        return sum(case.config.session_count for case in self.unique_cases)


def _case(
    baseline: TournamentConfig,
    questions: dict,
    *,
    id: str,
    group: str,
    label: str,
    overrides: dict | None = None,
    parameter: dict | None = None,
) -> ExperimentCase:
    if not isinstance(id, str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9_.-]*", id, re.ASCII
    ):
        raise ValueError(
            "case ID must use lowercase letters, digits, dots, underscores or hyphens"
        )
    if group not in GROUPS or group not in questions:
        raise ValueError(
            f"{id}: unsupported group {group!r} or missing research question"
        )
    if not isinstance(label, str) or not label.strip():
        raise ValueError(f"{id}: a non-empty label is required")
    changes = {} if overrides is None else overrides
    if not isinstance(changes, dict) or set(changes) - _OVERRIDES[group]:
        raise ValueError(f"{id}: invalid overrides for {group}")
    focus = name = value = None
    if group == "E08":
        if not isinstance(parameter, dict) or set(parameter) != {
            "strategy",
            "name",
            "value",
        }:
            raise ValueError(f"{id}: E08 requires one strategy parameter")
        focus, name, value = (
            parameter["strategy"],
            parameter["name"],
            parameter["value"],
        )
        if (
            focus not in baseline.strategies
            or focus not in _PARAMETERS
            or _PARAMETERS[focus][1] != name
        ):
            raise ValueError(f"{id}: unsupported strategy parameter")
        if type(value) not in (int, float):
            raise ValueError(f"{id}: parameter value must be numeric")
        options = {
            key: dict(item) for key, item in baseline.strategy_parameters.items()
        }
        options[focus][name] = float(value)
        changes = {"strategy_parameters": options}
    elif parameter is not None:
        raise ValueError(f"{id}: strategy changes are only allowed in E08")
    config = replace(baseline, **changes)
    return ExperimentCase(
        id,
        group,
        label,
        questions[group],
        config,
        _configuration_id(config),
        focus,
        name,
        value,
    )


def load_experiment_plan(path: Path) -> ExperimentPlan:
    """Read an experiment plan, resolving the baseline TOML relative to the plan."""
    with path.open("rb") as stream:
        settings = tomllib.load(stream)
    try:
        if set(settings) != {"baseline", "output_dir", "questions", "cases"}:
            raise ValueError(
                "required sections: baseline, output_dir, questions, cases"
            )
        for key in ("baseline", "output_dir"):
            if not isinstance(settings[key], str) or not settings[key].strip():
                raise ValueError(f"{key} must be a non-empty path string")
        baseline = load_config(path.parent / settings["baseline"])
        questions = settings["questions"]
        if not isinstance(questions, dict) or not all(
            isinstance(value, str) and value.strip() for value in questions.values()
        ):
            raise ValueError("research questions must be non-empty strings")
        definitions = settings["cases"]
        if not isinstance(definitions, list) or not definitions:
            raise ValueError("at least one experimental case is required")
        cases = tuple(
            _case(baseline, questions, **definition) for definition in definitions
        )
        if len({case.identifier for case in cases}) != len(cases):
            raise ValueError("duplicate experiment case identifier")
        for group in ("E01", "E06", "E07"):
            if sum(case.group == group for case in cases) > 1:
                raise ValueError(f"{group} must use a single baseline case")
        for case in cases:
            if (
                case.group == "E02"
                and case.config.buyer_deadline != case.config.seller_deadline
            ):
                raise ValueError(
                    f"{case.identifier}: E02 requires equal buyer and seller deadlines"
                )
        overlaps = {
            case.config.buyer_reservation_price - case.config.seller_reservation_price
            for case in cases
            if case.group == "E04"
        }
        if len(overlaps) > 1 or any(overlap <= 0 for overlap in overlaps):
            raise ValueError(
                "E04 requires the same positive bargaining surplus in each case"
            )
        return ExperimentPlan(Path(settings["output_dir"]), cases)
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{path}: {error}") from error
