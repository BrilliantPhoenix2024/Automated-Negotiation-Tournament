from pathlib import Path

import pytest

from negotiation_tournament import dashboard_data as data

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


def test_app(tmp_path, monkeypatch):
    calls = []
    original = data.live

    def track(config):
        calls.append(config.session_count)
        return original(config)

    monkeypatch.setattr(data, "live", track)
    app = AppTest.from_file(
        str(Path("dashboard/app.py").resolve()), default_timeout=45
    ).run()
    assert not app.exception
    app.text_input[0].set_value(str(tmp_path / "missing")).run()
    assert app.error and not app.metric
    app.radio[0].set_value("Live Tournament").run()
    assert not calls
    app.button[0].click().run()
    assert not app.exception
    assert [m.value for m in app.metric] == ["93.75%", "12.266667", "16", "1"]
    app.selectbox[0].select("Tit-for-Tat").run()
    app.selectbox[1].select("Tit-for-Tat").run()
    assert [m.value for m in app.metric] == ["0.00%", "N/A", "1", "1"]
    role = app.dataframe[1].value.iloc[0]["Starting role"]
    app.selectbox[2].select("Seller" if role == "buyer" else "Buyer").run()
    assert app.info and app.metric[0].value == "N/A"
    app.button[1].click().run()
    app.radio[1].set_value("Full Baseline").run()
    assert calls == [16]
    app.button[0].click().run()
    assert not app.exception
    assert [m.value for m in app.metric] == ["93.75%", "12.071111", "480", "30"]
    assert calls == [16, 480]
    assert len(app.get("plotly_chart")) == 4
    assert len(app.get("download_button")) == 1
