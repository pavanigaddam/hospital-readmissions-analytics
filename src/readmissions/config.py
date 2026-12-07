"""Paths, dataset identifiers and domain constants in one place."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Data and reports live under the directory you run from (override with READMIT_HOME).
PROJECT_ROOT = Path(os.environ.get("READMIT_HOME", Path.cwd()))
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "readmissions.duckdb"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = Path(__file__).resolve().parent / "sql"

# CMS Provider Data Catalog. Download URLs change with every release, so we ask the
# catalog's metastore API for the current URL instead of hard-coding a file link.
METASTORE_URL = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/{id}"


@dataclass(frozen=True)
class Dataset:
    key: str
    cms_id: str
    title: str


DATASETS = {
    "hrrp": Dataset("hrrp", "9n3s-kdb3", "Hospital Readmissions Reduction Program"),
    "hospitals": Dataset("hospitals", "xubh-q36u", "Hospital General Information"),
}

# HRRP measure name -> short condition code and readable label.
CONDITIONS = {
    "AMI": "Heart attack",
    "CABG": "Coronary artery bypass graft",
    "COPD": "Chronic obstructive pulmonary disease",
    "HF": "Heart failure",
    "HIP-KNEE": "Hip/knee replacement",
    "PN": "Pneumonia",
}

# Values CMS uses instead of a number when a result is suppressed or unavailable.
SUPPRESSED_VALUES = {"N/A", "NOT AVAILABLE", "TOO FEW TO REPORT", ""}

# Minimum hospitals for a state to be ranked; smaller groups give unstable averages.
MIN_HOSPITALS_PER_STATE = 10
