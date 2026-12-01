import pandas as pd
import pytest

from readmissions import transform


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Facility ID", "facility_id"),
        ("City/Town", "city_town"),
        ("  Hospital overall rating ", "hospital_overall_rating"),
    ],
)
def test_snake_case(raw, expected):
    assert transform.snake_case(raw) == expected


def test_to_number_separates_suppressed_from_garbage():
    nums, suppressed = transform.to_number(
        pd.Series(["12.5", "Too Few to Report", "N/A", "oops", ""])
    )
    assert nums.iloc[0] == 12.5
    assert nums.iloc[1:].isna().all()
    assert suppressed.tolist() == [False, True, True, False, True]


def test_facility_ids_are_padded():
    out = transform.normalize_facility_id(pd.Series(["10001", "330101", "05003f"]))
    assert out.tolist() == ["010001", "330101", "05003F"]


def test_transform_hrrp_types_and_codes(raw_dir):
    df = transform.transform_hrrp(transform.read_raw(raw_dir / "hrrp.csv"))
    assert set(df["condition"]) == {"AMI", "CABG", "COPD", "HF", "HIP-KNEE", "PN"}
    assert df["condition_label"].notna().all()
    assert df["excess_readmission_ratio"].dtype == "float64"
    assert pd.api.types.is_datetime64_any_dtype(df["start_date"])
    assert df["number_of_readmissions_suppressed"].any()
    assert (df["facility_id"].str.len() == 6).all()


def test_transform_hospitals(raw_dir):
    df = transform.transform_hospitals(transform.read_raw(raw_dir / "hospitals.csv"))
    assert {"city", "county", "overall_rating"} <= set(df.columns)
    assert df["overall_rating"].isna().any()  # "Not Available" becomes null, not 0
    assert df["overall_rating"].dropna().between(1, 5).all()
    assert df["emergency_services"].dtype == bool
