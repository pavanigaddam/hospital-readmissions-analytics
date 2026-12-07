import duckdb
import numpy as np
import pytest

from readmissions import analysis, extract, pipeline
from readmissions.config import DATASETS


@pytest.fixture
def warehouse(raw_dir, tmp_path):
    db = tmp_path / "test.duckdb"
    result = pipeline.run(
        raw_dir=raw_dir, db_path=db, reports_dir=tmp_path / "reports", download=False
    )
    con = duckdb.connect(str(db))
    yield con, result, tmp_path / "reports"
    con.close()


def test_pipeline_builds_every_layer(warehouse):
    _, result, _ = warehouse
    for table in [
        "stg_hrrp",
        "stg_hospitals",
        "dim_hospital",
        "fct_readmissions",
        "mart_hospital",
        "mart_condition",
        "mart_state_condition",
    ]:
        assert result.tables[table] > 0


def test_fact_excludes_rows_without_a_ratio(warehouse):
    con, result, _ = warehouse
    assert result.tables["fct_readmissions"] < result.tables["stg_hrrp"]
    assert con.execute("SELECT COUNT(*) FROM fct_readmissions WHERE err IS NULL").fetchone()[0] == 0


def test_padded_ids_join_to_the_hospital_dimension(warehouse):
    con, _, _ = warehouse
    unmatched = con.execute(
        "SELECT COUNT(*) FROM fct_readmissions WHERE ownership_group IS NULL"
    ).fetchone()[0]
    assert unmatched == 0


def test_weighted_err_matches_a_manual_calculation(warehouse):
    con, _, _ = warehouse
    fid = con.execute("SELECT facility_id FROM mart_hospital LIMIT 1").fetchone()[0]
    rows = con.execute(
        "SELECT err, discharges FROM fct_readmissions WHERE facility_id = ?", [fid]
    ).fetchall()
    manual = sum(e * d for e, d in rows) / sum(d for _, d in rows)
    got = con.execute(
        "SELECT weighted_err FROM mart_hospital WHERE facility_id = ?", [fid]
    ).fetchone()[0]
    assert got == pytest.approx(manual)


def test_ownership_groups_are_mapped(warehouse):
    con, _, _ = warehouse
    groups = {
        r[0] for r in con.execute("SELECT DISTINCT ownership_group FROM dim_hospital").fetchall()
    }
    assert groups == {"Non-profit", "For-profit", "Government"}


def test_analysis_detects_the_planted_ownership_effect(warehouse):
    con, _, _ = warehouse
    res = analysis.ownership_test(con)
    assert res.p_value < 0.05
    assert res.medians.iloc[0]["ownership_group"] == "For-profit"


def test_rating_correlation_is_negative(warehouse):
    con, _, _ = warehouse
    assert analysis.rating_correlation(con).rho < 0


def test_state_ranking_is_reproducible(warehouse):
    con, _, _ = warehouse
    first, second = analysis.state_ranking(con), analysis.state_ranking(con)
    assert first.equals(second)
    assert (first["ci_low"] <= first["mean_err"]).all()
    assert (first["mean_err"] <= first["ci_high"]).all()


def test_bootstrap_ci_covers_the_true_mean():
    values = np.random.default_rng(1).normal(1.0, 0.1, 400)
    low, high = analysis.bootstrap_mean_ci(values)
    assert low < 1.0 < high


def test_reports_are_written(warehouse):
    _, _, reports = warehouse
    findings = (reports / "findings.md").read_text()
    assert "Kruskal-Wallis" in findings and "Spearman" in findings
    assert "PASS" in (reports / "data_quality.md").read_text()


class FakeResponse:
    def __init__(self, payload=None, body=b""):
        self.payload, self.body = payload, body

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload

    def iter_content(self, chunk_size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, modified="2026-01-01"):
        self.modified = modified
        self.downloads = 0

    def get(self, url, **kwargs):
        if "metastore" in url:
            return FakeResponse(
                {"modified": self.modified, "distribution": [{"downloadURL": "https://x/file.csv"}]}
            )
        self.downloads += 1
        return FakeResponse(body=b"a,b\n1,2\n3,4\n")


def test_download_is_skipped_when_release_is_unchanged(tmp_path):
    session = FakeSession()
    ds = DATASETS["hrrp"]
    extract.download_dataset(session, ds, tmp_path)
    extract.download_dataset(session, ds, tmp_path)
    assert session.downloads == 1

    session.modified = "2026-06-01"  # new CMS release
    extract.download_dataset(session, ds, tmp_path)
    assert session.downloads == 2

    manifest = (tmp_path / "manifest.json").read_text()
    assert '"rows": 2' in manifest and "sha256" in manifest
