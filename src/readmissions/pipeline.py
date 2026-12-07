"""End-to-end pipeline: extract -> transform -> validate -> load -> model -> report."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from readmissions import analysis, extract, load, quality, transform
from readmissions.config import DB_PATH, RAW_DIR, REPORTS_DIR

log = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    checks: list[quality.CheckResult]
    tables: dict[str, int]
    findings_path: Path | None


def run(
    raw_dir: Path = RAW_DIR,
    db_path: Path = DB_PATH,
    reports_dir: Path = REPORTS_DIR,
    download: bool = True,
    refresh: bool = False,
    strict: bool = True,
) -> PipelineResult:
    if download:
        extract.extract_all(raw_dir, refresh=refresh)

    hrrp = transform.transform_hrrp(transform.read_raw(raw_dir / "hrrp.csv"))
    hospitals = transform.transform_hospitals(transform.read_raw(raw_dir / "hospitals.csv"))

    checks = quality.run_checks(hrrp, hospitals)
    for c in checks:
        log.info(c.line())
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "data_quality.md").write_text(
        "# Data-quality report\n\n```\n" + "\n".join(c.line() for c in checks) + "\n```\n"
    )
    if strict:
        quality.enforce(checks)  # stop before bad data reaches the warehouse

    con = load.connect(db_path)
    try:
        load.load_staging(con, hrrp, hospitals)
        load.build_models(con)
        tables = load.table_counts(con)
        findings = reports_dir / "findings.md"
        findings.write_text(analysis.findings_markdown(con))
    finally:
        con.close()
    return PipelineResult(checks, tables, findings)
