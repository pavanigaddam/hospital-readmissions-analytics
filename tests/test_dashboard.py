from pathlib import Path

import pytest

from readmissions import pipeline

APP = Path(__file__).resolve().parents[1] / "app" / "dashboard.py"


def test_dashboard_renders_and_filters(raw_dir, tmp_path, monkeypatch):
    testing = pytest.importorskip("streamlit.testing.v1")
    db = tmp_path / "dash.duckdb"
    pipeline.run(raw_dir=raw_dir, db_path=db, reports_dir=tmp_path / "r", download=False)
    monkeypatch.setenv("READMIT_DB", str(db))

    at = testing.AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert at.metric[0].value == "120"

    at.sidebar.selectbox[0].select("Heart failure").run()
    assert not at.exception

    at.text_input[0].input("NY").run()
    assert len(at.dataframe[0].value) == 30
