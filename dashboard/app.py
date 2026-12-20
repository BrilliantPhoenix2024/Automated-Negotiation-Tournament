"""Local Streamlit entry point."""

from dataclasses import replace
from pathlib import Path

import streamlit as st

from negotiation_tournament import dashboard_data as data
from negotiation_tournament.dashboard_charts import (
    RATE,
    ROUNDS,
    comparison,
    matrix,
    number,
)
from negotiation_tournament.tournament_config import load_config

ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Negotiation Tournament", layout="wide")
state = st.session_state


def existing(base):
    path = ROOT / st.text_input("Tournament directory", "results/phase05")
    refresh = st.button("Reload results")
    signature = data.fingerprint(path)
    if refresh or state.get("signature") != signature:
        state.pop("signature", None)
        state.saved = data.load_results(path)
        state.signature = signature
    config, records = state.saved
    baseline = (
        path == ROOT / "results/phase05"
        and replace(config, output_dir=base.output_dir) == base
    )
    return (
        config,
        records,
        "Full baseline results"
        if baseline
        else "User-selected validated result directory",
    )


def simulate(base):
    preset = st.radio("Preset", ["Quick Demo", "Full Baseline"])
    quick = preset == "Quick Demo"
    n = st.number_input(
        "Repetitions per matchup",
        1,
        100,
        1 if quick else base.repetitions,
        key="n" + preset,
    )
    seed = st.number_input(
        "Master seed", 0, 2**32 - 1, base.master_seed, key="seed" + preset
    )
    requested = replace(base, repetitions=n, master_seed=seed)
    st.caption(f"{requested.session_count} expected sessions · In memory only")
    if st.button("Run Tournament", type="primary"):
        state.pop("run", None)
        with st.spinner("Running the complete schedule…"):
            state.run = data.live(requested)
    if "run" not in state:
        return None
    config, records = state.run
    if config != requested:
        st.warning("Showing the last completed run. Run again to apply changes.")
    else:
        st.success(f"Completed {len(records)} sessions")
    label = "Custom live tournament"
    if config == base:
        label = "Full baseline results · Live"
    elif config == replace(base, repetitions=1):
        label = "Quick live demonstration"
    return config, records, label


def reset():
    for key in ("buyer", "seller", "starter"):
        state[key] = "All"


def filters():
    st.divider()
    st.subheader("Session filters")
    options = ["All", *data.NAMES.values()]
    ids = {v: k for k, v in data.NAMES.items()}
    b = st.selectbox("Buyer strategy", options, key="buyer")
    s = st.selectbox("Seller strategy", options, key="seller")
    role = st.selectbox("Starting role", ["All", "Buyer", "Seller"], key="starter")
    st.button("Reset filters", on_click=reset)
    return ids.get(b), ids.get(s), None if role == "All" else role.lower()


def show(result):
    a = result.overall
    n, hits = a["sessions"], a["agreements"]
    cards = st.columns([1.2, 1.35, 1, 1])
    for col, title, value, note in zip(
        cards,
        [
            "Agreement Rate (%)",
            "Mean Rounds to Agreement",
            "Total Completed Sessions",
            "Disagreements",
        ],
        [number(a[RATE], "%"), number(a[ROUNDS], digits=6), n, a["disagreements"]],
        [
            f"{hits} agreements / {n} sessions",
            f"{hits} successful sessions",
            "Unique negotiations",
            "Deadline or rejection",
        ],
        strict=True,
    ):
        with col.container(border=True):
            st.metric(title, value)
            st.caption(note)
    if not n:
        st.info(
            "No sessions match these filters. Reset filters to restore the full sample."
        )
        return
    st.caption(
        "Median agreement rounds · "
        + number(a["rounds_to_agreement_median"])
        + "   |   Mean defined fairness · "
        + number(a["fairness_mean"], digits=6)
        + f" (n={a['fairness_n']})"
    )
    left, right = st.columns(2)
    for col, key, title, note in [
        (left, RATE, "Agreement Rate", "n counts completed sessions."),
        (
            right,
            ROUNDS,
            "Mean Rounds to Agreement",
            "n counts agreements. Fewer rounds mean faster agreement.",
        ),
    ]:
        with col:
            st.subheader(title + " by Strategy")
            st.caption(note)
            st.plotly_chart(comparison(result.strategies, key), theme=None)
    st.divider()
    st.subheader("Ordered buyer–seller matchups")
    st.caption(
        "Hover over a value for counts. Grey cells indicate missing or undefined values."
    )
    for col, key, title in zip(
        st.columns(2),
        (RATE, ROUNDS),
        ("Agreement Rate (%)", "Mean Rounds to Agreement"),
        strict=True,
    ):
        with col:
            st.markdown(f"**{title} by Buyer–Seller Matchup**")
            st.plotly_chart(matrix(result.matchups, key), theme=None)
    st.subheader("Strategy performance")
    st.caption(
        "Self-play counts once per session and twice for utility. Fairness includes only defined gain pairs. Strategy groups overlap."
    )
    st.dataframe(
        [
            {
                "Strategy": data.NAMES[r["strategy"]],
                "Sessions": r["sessions"],
                "Agreements": r["agreements"],
                "Agreement Rate (%)": number(r[RATE]),
                "Mean Rounds to Agreement": number(r[ROUNDS], digits=6),
                "Mean Unconditional Utility": number(
                    r["agent_utility_all_mean"], digits=6
                ),
                "Utility n": r["agent_utility_all_n"],
                "Mean Defined Fairness": number(r["fairness_mean"], digits=6),
                "Fairness n": r["fairness_n"],
            }
            for r in result.strategies
        ],
        hide_index=True,
    )
    with st.expander(f"Session explorer · {n} sessions"):
        rows = data.explorer(result.sessions)
        st.dataframe(rows, hide_index=True)
        st.download_button(
            "Download filtered CSV", data.csv_download(rows), "sessions.csv", "text/csv"
        )
    st.caption(
        "Synthetic, in-process simulation. Deterministic repetitions are not independent observations. Compare utility and fairness alongside speed and agreement probability."
    )


st.caption("Distributed Systems | University of Messina")
st.title("Automated Negotiation Tournament")
st.markdown("**Interactive Strategy Performance Dashboard**")
with st.sidebar:
    mode = st.radio("Data source", ["Existing Results", "Live Tournament"])
    try:
        base = load_config(ROOT / "configs/tournament.toml")
        source = existing(base) if mode == "Existing Results" else simulate(base)
    except (OSError, ValueError) as error:
        source = None
        st.error(f"Cannot use this source. {error}")
    selection = filters()
if source is None:
    if mode == "Existing Results":
        st.info(
            "Choose a complete tournament directory or select Live Tournament → Quick Demo → Run Tournament."
        )
        st.code(
            "negotiation-tournament tournament --config configs/tournament.toml --output results/phase05"
        )
    else:
        st.info(
            "Choose a preset and select Run Tournament. Quick Demo uses one repetition by default. Use Full Baseline for balanced comparisons."
        )
else:
    config, records, label = source
    st.caption(
        f"{label}  •  {config.scenario_id}  •  Seed {config.master_seed}  •  {config.repetitions} repetitions per matchup  •  Deadline {config.effective_deadline} rounds"
    )
    show(data.cohort(records, *selection))
