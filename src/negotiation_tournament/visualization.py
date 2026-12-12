"""Headless scientific figures from a completed experiment export."""

import csv
import hashlib
import json
import math
from pathlib import Path

from matplotlib import __version__ as matplotlib_version
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from .tournament_export import _write_json

_COLORS = {
    "fast_conceder": "#0072B2",
    "slow_conceder": "#D55E00",
    "tit_for_tat": "#009E73",
    "random": "#AA4499",
}
_MISSING = "#E6E6E6"
_INK = "#26344A"
_MEASURES = (
    ("agreement_rate", "Agreement rate (%)", (0, 105)),
    ("agent_utility_all_mean", "Mean utility per participation", (0, 1.02)),
    ("rounds_to_agreement_mean", "Mean rounds to agreement", None),
    ("fairness_mean", "Mean Jain fairness", (0.5, 1.02)),
)


def _label(name: str) -> str:
    return name.replace("_", " ").title().replace("Tit For Tat", "Tit-for-Tat")


def plot_number(value: str | float | None) -> float:
    """Translate empty values into plot gaps and reject invalid numeric input."""
    if value in ("", None):
        return math.nan
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"non-finite plot value: {value}")
    return result


def _value(row: dict, metric: str) -> float:
    factor = 100 if metric == "agreement_rate" else 1
    return factor * plot_number(row[metric])


def _figure(title: str, width: float = 7.2, height: float = 4.5) -> Figure:
    figure = Figure(
        figsize=(width, height), layout="constrained", facecolor="white", dpi=100
    )
    FigureCanvasAgg(figure)
    figure.suptitle(
        title, x=0.02, ha="left", fontsize=15, fontweight="bold", color=_INK
    )
    return figure


def _style(axis, ylabel: str, limits=None) -> None:
    axis.set_ylabel(ylabel)
    if limits:
        axis.set_ylim(*limits)
    elif ylabel.startswith("Mean rounds"):
        axis.set_ylim(0, max(1, axis.get_ylim()[1]) * 1.10)
    axis.set_axisbelow(True)
    axis.grid(axis="y", color="#E3E8EF", linewidth=0.7)
    axis.spines[["top", "right"]].set_visible(False)


class _Figures:
    def __init__(self, source: Path, output: Path, manifest: dict) -> None:
        self.source = source
        self.output = output
        self.manifest = manifest
        self.entries = []

    def save(
        self,
        name: str,
        figure: Figure,
        caption: str,
        files: tuple[str, ...],
        group: str,
    ) -> None:
        for extension in ("png", "pdf"):
            metadata = (
                {"CreationDate": None, "ModDate": None} if extension == "pdf" else None
            )
            figure.savefig(
                self.output / f"{name}.{extension}",
                dpi=300,
                facecolor="white",
                metadata=metadata,
            )
        self.entries.append(
            {
                "figure": name,
                "png": f"{name}.png",
                "pdf": f"{name}.pdf",
                "dpi": 300,
                "size_inches": figure.get_size_inches().tolist(),
                "caption": caption,
                "group": group,
                "sources": {
                    file: hashlib.sha256((self.source / file).read_bytes()).hexdigest()
                    for file in files
                },
                "cases": [
                    {
                        "case_id": case["case_id"],
                        "configuration_id": case["configuration_id"],
                    }
                    for case in self.manifest["cases"]
                    if case["group"] == group
                ],
            }
        )
        figure.clear()


def _baseline(book: _Figures, strategies: list[dict], matchups: list[dict]) -> None:
    if not strategies:
        return
    names = [row["strategy"] for row in strategies]
    ticks = [_label(name) for name in names]
    for metric, ylabel, limits in _MEASURES:
        suffix = {
            "agreement_rate": "agreement",
            "agent_utility_all_mean": "utility",
            "rounds_to_agreement_mean": "rounds",
            "fairness_mean": "fairness",
        }[metric]
        figure = _figure(f"Baseline {suffix} by strategy")
        axis = figure.subplots()
        positions = range(len(names))
        values = [_value(row, metric) for row in strategies]
        colors = [_COLORS[name] for name in names]
        if suffix == "utility":
            axis.bar([i - 0.19 for i in positions], values, 0.36, color=colors)
            axis.bar(
                [i + 0.19 for i in positions],
                [_value(row, "agent_utility_agreed_mean") for row in strategies],
                0.36,
                facecolor="white",
                edgecolor=colors,
                hatch="//",
                linewidth=1.5,
            )
            axis.legend(
                handles=[
                    Patch(facecolor=_INK, label="All sessions"),
                    Patch(
                        facecolor="white",
                        edgecolor=_INK,
                        hatch="//",
                        label="Agreements only",
                    ),
                ],
                loc="upper right",
                frameon=False,
            )
        else:
            axis.bar(positions, values, color=colors)
        axis.set_xticks(list(positions), ticks)
        _style(axis, ylabel, (0, 1.05) if suffix == "fairness" else limits)
        book.save(
            f"baseline_{suffix}",
            figure,
            "Strategy summaries use unique sessions for agreement, rounds and fairness, and agent participations for utility.",
            ("strategy_summary.csv",),
            "E01",
        )

    lookup = {(row["buyer_strategy"], row["seller_strategy"]): row for row in matchups}
    for key, title, low, high, metrics in (
        ("agreement", "Agreement rate (%)", 0, 100, ("agreement_rate",)),
        (
            "utility",
            "Unconditional mean utility by role",
            0,
            1,
            ("buyer_utility_all_mean", "seller_utility_all_mean"),
        ),
        ("rounds", "Mean rounds to agreement", 0, None, ("rounds_to_agreement_mean",)),
        ("fairness", "Mean Jain fairness", 0.5, 1, ("fairness_mean",)),
    ):
        figure = _figure(
            f"Baseline matchups: {title}", 11.5 if len(metrics) == 2 else 7, 5.2
        )
        axes = figure.subplots(1, len(metrics), squeeze=False)[0]
        for axis, metric in zip(axes, metrics, strict=True):
            grid = [[_value(lookup[b, s], metric) for s in names] for b in names]
            scale_max = (
                high
                if high is not None
                else max(
                    (v for row in grid for v in row if math.isfinite(v)), default=1
                )
            )
            image = axis.imshow(grid, cmap="cividis", vmin=low, vmax=scale_max)
            image.cmap = image.cmap.with_extremes(bad=_MISSING)
            axis.set_xticks(range(len(names)), ticks, rotation=24, ha="right")
            axis.set_yticks(range(len(names)), ticks)
            axis.set_xlabel("Seller strategy")
            axis.set_ylabel("Buyer strategy")
            if len(metrics) == 2:
                axis.set_title(
                    _label(metric.split("_", 1)[0]) + " utility", fontsize=11
                )
            for i, row in enumerate(grid):
                for j, value in enumerate(row):
                    missing = math.isnan(value)
                    foreground = (
                        _INK
                        if missing or value > low + (scale_max - low) * 0.53
                        else "white"
                    )
                    axis.text(
                        j,
                        i,
                        "N/A"
                        if missing
                        else f"{value:.{3 if key == 'fairness' else 2}f}",
                        ha="center",
                        va="center",
                        color=foreground,
                    )
        figure.colorbar(image, ax=list(axes), shrink=0.75, label=title)
        book.save(
            f"matchup_{key}",
            figure,
            "Rows are buyer strategies and columns are seller strategies. Gray N/A cells indicate undefined metrics.",
            ("matchup_summary.csv",),
            "E01",
        )


def _sensitivity(
    book: _Figures, group: str, overall: list[dict], strategies: list[dict]
) -> None:
    if not overall:
        return
    deadline = group == "E02"
    xkey, xlabel, prefix = (
        ("buyer_deadline", "Effective round limit", "deadline")
        if deadline
        else (
            "reservation_overlap",
            "Buyer reservation − seller reservation (price units)",
            "overlap",
        )
    )
    x = sorted({float(row[xkey]) for row in overall})
    for metric, ylabel, limits in _MEASURES:
        if not deadline and metric == "rounds_to_agreement_mean":
            continue
        suffix = {
            "agreement_rate": "agreement",
            "agent_utility_all_mean": "utility",
            "rounds_to_agreement_mean": "rounds",
            "fairness_mean": "fairness",
        }[metric]
        figure = _figure(f"{_label(prefix)} sensitivity: {suffix}", 7.8, 4.8)
        axis = figure.subplots()
        series = [("Overall", overall, _INK)] + [
            (name, [row for row in strategies if row["strategy"] == name], color)
            for name, color in _COLORS.items()
            if any(row["strategy"] == name for row in strategies)
        ]
        for index, (name, rows, color) in enumerate(series):
            ordered = sorted(rows, key=lambda row: float(row[xkey]))
            axis.plot(
                [float(row[xkey]) for row in ordered],
                [_value(row, metric) for row in ordered],
                color=color,
                linestyle="--" if index == 0 else "-",
                marker="os^Dv"[index],
                lw=1.55,
                ms=4.5,
                label=name if index == 0 else _label(name),
            )
        axis.set_xticks(x)
        axis.set_xlabel(xlabel)
        _style(axis, ylabel, limits)
        axis.legend(frameon=False, loc="upper left", bbox_to_anchor=(1, 1))
        source = "deadline_sensitivity.csv" if deadline else "overlap_sensitivity.csv"
        book.save(
            f"{prefix}_{suffix}",
            figure,
            "Each point describes one controlled case. Undefined values are gaps, including zero-gain and infeasible fairness.",
            (source, "strategy_summary.csv"),
            group,
        )


def _comparison(
    book: _Figures, group: str, rows: list[dict], strategies: list[dict]
) -> None:
    if not rows:
        return
    spec = {
        "E04": (
            "reservation_asymmetry",
            "Equal surplus at different price positions",
            "asymmetry_analysis.csv",
        ),
        "E05": ("seed_robustness", "Outcomes across master seeds", "seed_runs.csv"),
        "E06": (
            "starting_role",
            "Balanced starting-role comparison",
            "starting_role_analysis.csv",
        ),
    }
    name, title, file = spec[group]
    if group == "E04":
        rows = sorted(rows, key=lambda row: float(row["buyer_reservation_price"]))
        labels = [
            f"{float(row['buyer_reservation_price']):g} / {float(row['seller_reservation_price']):g}"
            for row in rows
        ]
    elif group == "E05":
        labels = [row["master_seed"] for row in rows]
    else:
        labels = [_label(row["starting_role"]) + " first" for row in rows]
    figure = _figure(title, 8.5, 6.7)
    for axis, (metric, ylabel, limits) in zip(
        figure.subplots(2, 2).flat, _MEASURES, strict=True
    ):
        positions = list(range(len(rows)))
        if group in ("E04", "E06") and metric == "agent_utility_all_mean":
            role_keys = (
                ("buyer_utility_all_mean", "seller_utility_all_mean")
                if group == "E04"
                else ("opener_utility_mean", "responder_utility_mean")
            )
            role_labels = (
                ("Buyer", "Seller") if group == "E04" else ("Opener", "Responder")
            )
            for change, key, label, color in zip(
                (-0.18, 0.18),
                role_keys,
                role_labels,
                ("#0072B2", "#D55E00"),
                strict=True,
            ):
                axis.bar(
                    [i + change for i in positions],
                    [_value(row, key) for row in rows],
                    width=0.34,
                    label=label,
                    color=color,
                )
            axis.legend(frameon=False)
        else:
            axis.plot(
                positions,
                [_value(row, metric) for row in rows],
                "o" if group == "E05" else "o-",
                color=_INK,
                label="Overall",
            )
            if group == "E05":
                random = {
                    row["case_id"]: row
                    for row in strategies
                    if row["strategy"] == "random"
                }
                if all(row["case_id"] in random for row in rows):
                    axis.plot(
                        positions,
                        [_value(random[row["case_id"]], metric) for row in rows],
                        "s",
                        color=_COLORS["random"],
                        label="Random",
                    )
                    axis.legend(frameon=False)
        axis.set_xticks(positions, labels)
        if group == "E04":
            axis.set_xlabel("Buyer / seller reservation")
        _style(
            axis,
            ylabel,
            (0, 1.02) if metric == "fairness_mean" and group == "E06" else limits,
        )
    files = (file, "strategy_summary.csv") if group == "E05" else (file,)
    book.save(
        name,
        figure,
        "Each point or bar summarizes completed sessions in the stated group. Seed runs and starting-role groups are descriptive; no uncertainty bars are used.",
        files,
        group,
    )


def _trajectories(book: _Figures, analyses: dict) -> None:
    analysis = next(iter(analyses.values()), None)
    if not analysis or not analysis["representatives"]:
        return
    examples = {}
    for trace in analysis["representatives"]:
        if trace["buyer_strategy"] == "tit_for_tat":
            examples.setdefault(trace["seller_strategy"], trace)
    if not examples:
        return
    figure = _figure("Tit-for-Tat trajectories as buyer", 9.0, 7.2)
    all_quotes = [
        step["quote"]
        for trace in examples.values()
        for step in trace["steps"]
        if step["quote"] is not None
    ]
    minimum, maximum = min(all_quotes), max(all_quotes)
    padding = max((maximum - minimum) * 0.06, 0.01)
    axes = list(figure.subplots(2, 2).flat)
    for axis in axes[len(examples) :]:
        axis.set_visible(False)
    for axis, trace in zip(axes, examples.values()):
        axis.set_title(
            f"vs {_label(trace['seller_strategy'])} · {_label(trace['termination_reason'])}",
            fontsize=10,
        )
        for role, color, marker in (
            ("buyer", "#0072B2", "o"),
            ("seller", "#D55E00", "s"),
        ):
            quotes = [
                step
                for step in trace["steps"]
                if step["sender_role"] == role and step["quote"] is not None
            ]
            axis.plot(
                [step["round"] for step in quotes],
                [step["quote"] for step in quotes],
                marker=marker,
                ms=4,
                color=color,
                label=_label(role),
            )
        axis.axvline(trace["rounds"], color="#596579", linestyle=":", lw=1)
        axis.set_xlabel("Offer round")
        axis.set_xlim(0.5, max(2, trace["rounds"]) + 0.5)
        _style(axis, "Proposed price", (minimum - padding, maximum + padding))
        axis.legend(frameon=False, fontsize=8)
    book.save(
        "tit_for_tat_trajectories",
        figure,
        "First observed opener for each buyer-side Tit-for-Tat pairing. Dotted lines indicate the terminal offer round; lines join each agent's own offers.",
        ("tit_for_tat_analysis.json",),
        "E07",
    )
    book.entries[-1]["session_ids"] = [
        trace["session_id"] for trace in examples.values()
    ]


def _parameters(book: _Figures, rows: list[dict]) -> None:
    if not rows:
        return
    policies = list(dict.fromkeys(row["focus_strategy"] for row in rows))
    figure = _figure(
        "One-factor strategy parameter sensitivity", 12, 2.8 * len(policies) + 1
    )
    max_rounds = max(
        (
            float(row["rounds_to_agreement_mean"])
            for row in rows
            if row["rounds_to_agreement_mean"]
        ),
        default=1,
    )
    for index, axes in enumerate(figure.subplots(len(policies), 4, squeeze=False)):
        policy = policies[index]
        selected = sorted(
            (row for row in rows if row["focus_strategy"] == policy),
            key=lambda row: float(row["parameter_value"]),
        )
        x = [float(row["parameter_value"]) for row in selected]
        for axis, (metric, ylabel, limits) in zip(axes, _MEASURES, strict=True):
            axis.plot(
                x,
                [_value(row, metric) for row in selected],
                "o-",
                color=_COLORS[policy],
            )
            axis.set_xticks(x)
            axis.set_xlabel(
                f"{_label(policy)} · {selected[0]['parameter_name'].replace('_', ' ')}"
            )
            _style(axis, ylabel, (0, max_rounds * 1.10) if limits is None else limits)
    book.save(
        "strategy_parameter_sensitivity",
        figure,
        "Rows show the affected strategy; each point changes only its indicated parameter.",
        ("parameter_sensitivity.csv",),
        "E08",
    )


def render_figures(source: Path, output: Path) -> list[dict]:
    """Read completed scientific tables and export 300 DPI PNG and vector PDF."""
    manifest = json.loads((source / "experiments_manifest.json").read_bytes())
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema_version") != 1
        or manifest.get("status") != "completed"
    ):
        raise ValueError(
            "visualization requires a completed experiment manifest, schema version 1"
        )
    hashes = manifest.get("table_sha256")
    if hashes is not None:
        if not isinstance(hashes, dict) or set(hashes) != set(manifest["tables"]):
            raise ValueError(
                "experiment table hashes do not match the manifest table list"
            )
        for name, digest in hashes.items():
            if (
                not isinstance(name, str)
                or Path(name).name != name
                or name in (".", "..")
            ):
                raise ValueError("invalid experiment table filename")
            if hashlib.sha256((source / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f"experiment table hash mismatch: {name}")
    output.mkdir(parents=True, exist_ok=True)
    book = _Figures(source, output, manifest)

    def read(name: str) -> list[dict]:
        if name not in manifest["tables"]:
            return []
        with (source / name).open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    strategies = read("strategy_summary.csv")
    _baseline(
        book,
        [row for row in strategies if row["group"] == "E01"],
        [row for row in read("matchup_summary.csv") if row["group"] == "E01"],
    )
    for group, filename in (
        ("E02", "deadline_sensitivity.csv"),
        ("E03", "overlap_sensitivity.csv"),
    ):
        _sensitivity(
            book,
            group,
            read(filename),
            [row for row in strategies if row["group"] == group],
        )
    for group, filename in (
        ("E04", "asymmetry_analysis.csv"),
        ("E05", "seed_runs.csv"),
        ("E06", "starting_role_analysis.csv"),
    ):
        rows = read(filename)
        if group == "E06":
            rows = [
                row for row in rows if row["group"] == group and not row["strategy"]
            ]
        _comparison(
            book, group, rows, [row for row in strategies if row["group"] == group]
        )
    if "tit_for_tat_analysis.json" in manifest["tables"]:
        _trajectories(
            book, json.loads((source / "tit_for_tat_analysis.json").read_bytes())
        )
    _parameters(book, read("parameter_sensitivity.csv"))
    _write_json(
        output / "figure_manifest.json",
        {
            "schema_version": 1,
            "backend": "Agg",
            "matplotlib": matplotlib_version,
            "experiment_manifest_sha256": hashlib.sha256(
                (source / "experiments_manifest.json").read_bytes()
            ).hexdigest(),
            "figures": book.entries,
        },
    )
    return book.entries
