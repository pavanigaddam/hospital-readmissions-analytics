"""Clean and type the raw CMS files.

Raw CMS files are text throughout: numbers arrive as strings, suppressed
values arrive as "N/A" or "Too Few to Report", and column names have spaces
and slashes. This module turns them into typed, consistently named tables and
keeps a flag for *why* a value is missing. A hospital with too few cases is not
the same as a hospital with no data.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from readmissions.config import CONDITIONS, SUPPRESSED_VALUES

_MEASURE = re.compile(r"^READM-30-(?P<code>[A-Z\-]+)-HRRP$")


def snake_case(name: str) -> str:
    """'City/Town' -> 'city_town', 'Hospital overall rating' -> 'hospital_overall_rating'."""
    return re.sub(r"[^0-9a-z]+", "_", name.strip().lower()).strip("_")


def read_raw(path: Path) -> pd.DataFrame:
    """Read every column as text so nothing is silently coerced on the way in."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.columns = [snake_case(c) for c in df.columns]
    return df


def to_number(values: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Parse a text column to floats.

    Returns (numbers, suppressed): `suppressed` is True where CMS reported a
    known placeholder such as "Too Few to Report". Any *other* non-numeric value
    is left as NaN with suppressed=False, and the quality checks catch it.
    """
    text = values.fillna("").astype(str).str.strip()
    suppressed = text.str.upper().isin(SUPPRESSED_VALUES)
    numbers = pd.to_numeric(text.where(~suppressed), errors="coerce")
    return numbers, suppressed


def normalize_facility_id(values: pd.Series) -> pd.Series:
    """CMS Certification Numbers have 6 characters; restore leading zeros lost in Excel."""
    return values.astype(str).str.strip().str.upper().str.zfill(6)


def transform_hrrp(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["facility_id"] = normalize_facility_id(df["facility_id"])
    df["state"] = df["state"].str.strip().str.upper()

    codes = df["measure_name"].str.strip().str.extract(_MEASURE)["code"]
    df["condition"] = codes
    df["condition_label"] = codes.map(CONDITIONS)

    for col in [
        "number_of_discharges",
        "excess_readmission_ratio",
        "predicted_readmission_rate",
        "expected_readmission_rate",
        "number_of_readmissions",
    ]:
        df[col], df[f"{col}_suppressed"] = to_number(df[col])

    for col in ["start_date", "end_date"]:
        df[col] = pd.to_datetime(df[col], format="%m/%d/%Y", errors="coerce")

    keep = [
        "facility_id",
        "facility_name",
        "state",
        "measure_name",
        "condition",
        "condition_label",
        "number_of_discharges",
        "number_of_readmissions",
        "number_of_readmissions_suppressed",
        "excess_readmission_ratio",
        "predicted_readmission_rate",
        "expected_readmission_rate",
        "start_date",
        "end_date",
    ]
    return df[keep]


def transform_hospitals(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(columns={"city_town": "city", "county_parish": "county"}).copy()
    df["facility_id"] = normalize_facility_id(df["facility_id"])
    df["state"] = df["state"].str.strip().str.upper()
    df["emergency_services"] = (
        df["emergency_services"].str.strip().str.lower().map({"yes": True, "no": False})
    )
    rating, _ = to_number(df["hospital_overall_rating"])
    df["overall_rating"] = rating.astype("Int64")

    keep = [
        "facility_id",
        "facility_name",
        "city",
        "state",
        "zip_code",
        "county",
        "hospital_type",
        "hospital_ownership",
        "emergency_services",
        "overall_rating",
    ]
    return df[[c for c in keep if c in df.columns]]
