import pandas as pd
import pytest

from readmissions import quality, transform


@pytest.fixture
def clean(raw_dir):
    hrrp = transform.transform_hrrp(transform.read_raw(raw_dir / "hrrp.csv"))
    hospitals = transform.transform_hospitals(transform.read_raw(raw_dir / "hospitals.csv"))
    return hrrp, hospitals


def _by_name(results, fragment):
    return next(r for r in results if fragment in r.name)


def test_clean_fixture_passes_all_error_checks(clean):
    results = quality.run_checks(*clean)
    quality.enforce(results)  # must not raise
    assert not _by_name(results, "ratio reported").passed  # the N/A rows are flagged as a warning


def test_duplicate_rows_are_an_error(clean):
    hrrp, hospitals = clean
    results = quality.run_checks(pd.concat([hrrp, hrrp.iloc[[0]]]), hospitals)
    with pytest.raises(quality.DataQualityError, match="one row per hospital"):
        quality.enforce(results)


def test_readmissions_above_discharges_is_caught(clean):
    hrrp, hospitals = clean
    hrrp = hrrp.copy()
    i = hrrp["number_of_readmissions"].first_valid_index()
    hrrp.loc[i, "number_of_readmissions"] = hrrp.loc[i, "number_of_discharges"] + 1
    result = _by_name(quality.hrrp_checks(hrrp), "readmissions <= discharges")
    assert result.failed_rows == 1
    assert result.examples


def test_inconsistent_ratio_is_only_a_warning(clean):
    hrrp, hospitals = clean
    hrrp = hrrp.copy()
    i = hrrp["excess_readmission_ratio"].first_valid_index()
    hrrp.loc[i, "excess_readmission_ratio"] += 0.2
    results = quality.run_checks(hrrp, hospitals)
    assert not _by_name(results, "predicted / expected").passed
    quality.enforce(results)  # warnings don't stop the pipeline


def test_unknown_measure_is_an_error(clean):
    hrrp, hospitals = clean
    hrrp = hrrp.copy()
    hrrp.loc[hrrp.index[0], "condition"] = None
    with pytest.raises(quality.DataQualityError):
        quality.enforce(quality.run_checks(hrrp, hospitals))


def test_join_failure_escalates_to_error_above_5_percent(clean):
    hrrp, hospitals = clean
    hospitals = hospitals.iloc[: len(hospitals) // 2]
    result = quality.relationship_checks(hrrp, hospitals)[0]
    assert result.severity == "error"
