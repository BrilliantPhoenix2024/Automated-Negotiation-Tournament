import csv
from dataclasses import replace
from pathlib import Path

import pytest

from negotiation_tournament import dashboard_data as data
from negotiation_tournament.tournament import run_tournament
from negotiation_tournament.tournament_config import load_config
from negotiation_tournament.tournament_export import export_tournament


@pytest.fixture
def quick(tmp_path):
    return replace(
        load_config(Path("configs/tournament.toml")), repetitions=1, output_dir=tmp_path
    )


def test_validation_and_refresh(quick):
    folder = quick.output_dir
    with pytest.raises(FileNotFoundError):
        data.load_results(folder / "absent")
    run = run_tournament(quick)
    export_tournament(quick, run)
    assert data.load_results(folder)[1] == run.records
    before = data.fingerprint(folder)
    (folder / "tournament_sessions.csv").write_text("bad input")
    assert before != data.fingerprint(folder)
    with pytest.raises(ValueError):
        data.load_results(folder)
    (folder / "tournament_manifest.json").unlink()
    with pytest.raises(FileNotFoundError):
        data.load_results(folder)


def test_incomplete(quick, monkeypatch):
    run = replace(run_tournament(quick), records=())
    monkeypatch.setattr(data, "run_tournament", lambda config: run)
    with pytest.raises(ValueError, match="Incomplete"):
        data.live(quick)
    export_tournament(quick, run)
    with pytest.raises(ValueError):
        data.load_results(quick.output_dir)


def test_failure(quick, monkeypatch):
    def fail(*args):
        raise RuntimeError("session failed")

    monkeypatch.setattr("negotiation_tournament.tournament.execute_session", fail)
    with pytest.raises(ValueError, match="session failed"):
        data.live(quick)


def test_filters_and_csv(quick):
    _, records = data.live(quick)
    assert records == data.live(quick)[1]
    result = data.cohort(records)
    assert len(result.matchups) == 16
    assert all(r["sessions"] == 7 for r in result.strategies)
    assert result.overall["agreement_percent"] == 93.75
    assert result.overall["rounds_to_agreement_mean"] == pytest.approx(12.266667)
    assert data.cohort(records, buyer="random").overall["sessions"] == 4
    assert data.cohort(records, seller="random").overall["sessions"] == 4
    first = data.cohort(records, "random", "fast_conceder")
    assert first.matchups[12]["sessions"] == 1 and first.matchups[3]["sessions"] == 0
    row = first.sessions[0].record
    other = "buyer" if row.starting_role.value == "seller" else "seller"
    empty = data.cohort(records, "random", "fast_conceder", other)
    assert empty.overall["agreement_percent"] is None
    rows = list(
        csv.DictReader(
            data.csv_download(data.explorer(first.sessions)).decode().splitlines()
        )
    )
    assert len(rows) == 1 and rows[0]["Session ID"] == str(row.session_id)
    assert rows[0]["Buyer"] == "Random"


def test_full_reference(quick):
    _, records = data.live(replace(quick, repetitions=30))
    ev = data.cohort(records)
    assert [r["agreement_percent"] for r in ev.strategies] == pytest.approx(
        [100, 100, 85.714286, 100]
    )
    assert ev.strategies[-1]["rounds_to_agreement_mean"] == pytest.approx(9.580952)
    assert ev.overall["rounds_to_agreement_median"] == 14
    assert ev.overall["fairness_mean"] == pytest.approx(0.837251)
    assert ev.matchups[10]["termination_deadline_expired"] == 30
    assert ev.matchups[10]["rounds_to_agreement_mean"] is None
    assert ev.matchups[10]["fairness_mean"] is None
