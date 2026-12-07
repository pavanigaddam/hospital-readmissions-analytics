"""Data-quality checks that run before anything is loaded into the warehouse.

Each check returns a `CheckResult`. `error` checks stop the pipeline (the data
would give wrong answers); `warn` checks are reported but don't block (the data
is usable but worth knowing about). Every result records how many rows failed
and shows a few examples, so a failure can be investigated rather than guessed at.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pandas as pd

from readmissions.config import CONDITIONS


@dataclass
class CheckResult:
    name: str
    severity: str  # "error" | "warn"
    failed_rows: int
    total_rows: int
    detail: str = ""
    examples: list[dict] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.failed_rows == 0

    def line(self) -> str:
        status = "PASS" if self.passed else self.severity.upper()
        pct = self.failed_rows / self.total_rows if self.total_rows else 0.0
        suffix = f": {self.failed_rows:,} rows ({pct:.1%}) {self.detail}" if not self.passed else ""
        return f"[{status:5}] {self.name}{suffix}"


class DataQualityError(RuntimeError):
    def __init__(self, failures: list[CheckResult]):
        self.failures = failures
        super().__init__("Data-quality checks failed:\n" + "\n".join(f.line() for f in failures))


def _check(name, severity, df, mask, detail="", cols=None) -> CheckResult:
    bad = df[mask.fillna(False).astype(bool)]
    sample = bad[cols] if cols else bad
    return CheckResult(
        name,
        severity,
        len(bad),
        len(df),
        detail,
        sample.head(3).astype(str).to_dict("records"),
    )


def hrrp_checks(hrrp: pd.DataFrame) -> list[CheckResult]:
    ids = ["facility_id", "measure_name"]
    has_all = (
        hrrp[
            ["excess_readmission_ratio", "predicted_readmission_rate", "expected_readmission_rate"]
        ]
        .notna()
        .all(axis=1)
    )
    implied = hrrp["predicted_readmission_rate"] / hrrp["expected_readmission_rate"]
    both = hrrp["number_of_readmissions"].notna() & hrrp["number_of_discharges"].notna()

    return [
        _check(
            "hrrp: one row per hospital and condition",
            "error",
            hrrp,
            hrrp.duplicated(["facility_id", "condition"], keep=False),
            "duplicate (facility_id, condition) pairs",
            ids,
        ),
        _check(
            "hrrp: facility_id is a 6-character CCN",
            "error",
            hrrp,
            ~hrrp["facility_id"].str.fullmatch(r"[0-9A-Z]{6}"),
            cols=ids,
        ),
        _check(
            "hrrp: measure is a known HRRP condition",
            "error",
            hrrp,
            ~hrrp["condition"].isin(list(CONDITIONS)),
            "unrecognized measure_name",
            ["measure_name"],
        ),
        _check(
            "hrrp: excess ratio = predicted / expected",
            "warn",
            hrrp,
            has_all & ((hrrp["excess_readmission_ratio"] - implied).abs() > 0.01),
            "ratio differs from predicted/expected by > 0.01",
            ids + ["excess_readmission_ratio"],
        ),
        _check(
            "hrrp: excess ratio in a plausible range (0, 3)",
            "error",
            hrrp,
            hrrp["excess_readmission_ratio"].notna()
            & ~hrrp["excess_readmission_ratio"].between(0, 3, inclusive="neither"),
            cols=ids + ["excess_readmission_ratio"],
        ),
        _check(
            "hrrp: readmissions <= discharges",
            "error",
            hrrp,
            both & (hrrp["number_of_readmissions"] > hrrp["number_of_discharges"]),
            cols=ids + ["number_of_readmissions", "number_of_discharges"],
        ),
        _check(
            "hrrp: performance period start < end",
            "error",
            hrrp,
            hrrp["start_date"] >= hrrp["end_date"],
            cols=ids + ["start_date", "end_date"],
        ),
        _check(
            "hrrp: excess ratio reported",
            "warn",
            hrrp,
            hrrp["excess_readmission_ratio"].isna(),
            "no ratio (usually too few cases)",
        ),
    ]


def hospital_checks(hospitals: pd.DataFrame) -> list[CheckResult]:
    return [
        _check(
            "hospitals: facility_id is unique",
            "error",
            hospitals,
            hospitals.duplicated("facility_id", keep=False),
            cols=["facility_id", "facility_name"],
        ),
        _check(
            "hospitals: star rating is 1-5 when present",
            "error",
            hospitals,
            hospitals["overall_rating"].notna() & ~hospitals["overall_rating"].between(1, 5),
            cols=["facility_id", "overall_rating"],
        ),
    ]


def relationship_checks(hrrp: pd.DataFrame, hospitals: pd.DataFrame) -> list[CheckResult]:
    unmatched = ~hrrp["facility_id"].isin(set(hospitals["facility_id"]))
    result = _check(
        "join: every HRRP hospital exists in General Information",
        "warn",
        hrrp,
        unmatched,
        "facility_id not found",
        ["facility_id", "facility_name"],
    )
    # If more than 5% fail to join, something is structurally wrong (e.g. ID formats differ).
    if result.total_rows and result.failed_rows / result.total_rows > 0.05:
        result.severity = "error"
    return [result]


def run_checks(hrrp: pd.DataFrame, hospitals: pd.DataFrame) -> list[CheckResult]:
    suites: list[Callable[[], list[CheckResult]]] = [
        lambda: hrrp_checks(hrrp),
        lambda: hospital_checks(hospitals),
        lambda: relationship_checks(hrrp, hospitals),
    ]
    return [result for suite in suites for result in suite()]


def enforce(results: list[CheckResult]) -> None:
    failures = [r for r in results if r.severity == "error" and not r.passed]
    if failures:
        raise DataQualityError(failures)
