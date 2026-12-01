"""Test fixtures: small CSVs in the exact raw CMS format, including CMS's quirks.

They use the real column headers and the real placeholder values ("Too Few to Report",
"N/A", "Not Available"), plus a facility ID whose leading zero was stripped (what
happens when someone opens the file in Excel). The numbers are randomly generated
but seeded; they are not real hospital data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

HRRP_COLUMNS = [
    "Facility Name",
    "Facility ID",
    "State",
    "Measure Name",
    "Number of Discharges",
    "Footnote",
    "Excess Readmission Ratio",
    "Predicted Readmission Rate",
    "Expected Readmission Rate",
    "Number of Readmissions",
    "Start Date",
    "End Date",
]
MEASURES = ["AMI", "CABG", "COPD", "HF", "HIP-KNEE", "PN"]
OWNERSHIP = [
    "Voluntary non-profit - Private",
    "Proprietary",
    "Government - Hospital District or Authority",
]


def make_raw(n_per_state: int = 30, states=("NY", "TX", "CA", "OH"), seed: int = 7):
    rng = np.random.default_rng(seed)
    hrrp_rows, hosp_rows = [], []
    fid = 10000
    for state in states:
        for _ in range(n_per_state):
            fid += 1
            ccn = f"{fid:06d}"
            name = f"Hospital {ccn}"
            owner = OWNERSHIP[fid % 3]
            rating = rng.integers(1, 6)
            # Give for-profit hospitals slightly higher ratios so the tests have a signal.
            shift = 0.03 if owner == "Proprietary" else 0.0
            hosp_rows.append(
                {
                    "Facility ID": ccn,
                    "Facility Name": name,
                    "Address": "1 Main St",
                    "City/Town": "Town",
                    "State": state,
                    "ZIP Code": "12345",
                    "County/Parish": "County",
                    "Telephone Number": "(555) 555-5555",
                    "Hospital Type": "Acute Care Hospitals",
                    "Hospital Ownership": owner,
                    "Emergency Services": "Yes",
                    "Hospital overall rating": str(rating) if fid % 11 else "Not Available",
                }
            )
            for m in MEASURES:
                discharges = int(rng.integers(40, 900))
                expected = rng.uniform(8, 20)
                err = float(np.clip(rng.normal(1.0 + shift - 0.01 * (rating - 3), 0.06), 0.6, 1.5))
                predicted = expected * err
                readm = int(discharges * predicted / 100)
                row = {
                    "Facility Name": name,
                    "Facility ID": ccn,
                    "State": state,
                    "Measure Name": f"READM-30-{m}-HRRP",
                    "Number of Discharges": str(discharges),
                    "Footnote": "",
                    "Excess Readmission Ratio": f"{err:.4f}",
                    "Predicted Readmission Rate": f"{predicted:.4f}",
                    "Expected Readmission Rate": f"{expected:.4f}",
                    "Number of Readmissions": str(readm) if readm >= 11 else "Too Few to Report",
                    "Start Date": "07/01/2021",
                    "End Date": "06/30/2024",
                }
                if fid % 13 == 0 and m == "CABG":  # hospitals that don't do bypass surgery
                    row.update(
                        {
                            "Number of Discharges": "N/A",
                            "Excess Readmission Ratio": "N/A",
                            "Predicted Readmission Rate": "N/A",
                            "Expected Readmission Rate": "N/A",
                            "Number of Readmissions": "N/A",
                            "Footnote": "5",
                        }
                    )
                hrrp_rows.append(row)

    hrrp = pd.DataFrame(hrrp_rows, columns=HRRP_COLUMNS)
    hospitals = pd.DataFrame(hosp_rows)
    # Simulate an Excel round-trip that dropped a leading zero in the HRRP file.
    hrrp.loc[hrrp["Facility ID"] == "010001", "Facility ID"] = "10001"
    return hrrp, hospitals


@pytest.fixture
def raw_dir(tmp_path):
    hrrp, hospitals = make_raw()
    d = tmp_path / "raw"
    d.mkdir()
    hrrp.to_csv(d / "hrrp.csv", index=False)
    hospitals.to_csv(d / "hospitals.csv", index=False)
    return d
