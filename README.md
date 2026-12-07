# Hospital Readmissions Analytics

An end-to-end data pipeline over public Medicare data. It downloads CMS's Hospital
Readmissions Reduction Program (HRRP) results, validates them with explicit data-quality
checks, models them into a DuckDB warehouse with layered SQL, answers four questions with
statistics, and serves an interactive Streamlit dashboard.

**The question:** Medicare cuts payments to hospitals whose 30-day readmissions exceed what
their patient mix predicts. Which conditions drive that? Does it vary by ownership type,
CMS star rating or state, beyond what random noise would explain?

<!-- After running the dashboard, save a screenshot as docs/dashboard.png and it will show here. -->

![Dashboard](docs/dashboard.png)

## Pipeline

```
CMS Provider Data Catalog API
        │  extract.py      resolve current release, download, checksum, manifest
        ▼
   data/raw/*.csv
        │  transform.py    snake_case, typed parsing, suppression flags, ID repair
        ▼
  quality.py  ──►  reports/data_quality.md      (error checks stop the pipeline)
        │  load.py
        ▼
  DuckDB:  stg_*  ──►  dim_hospital, fct_readmissions  ──►  mart_*      (sql/*.sql)
        │
        ├──►  analysis.py   ──►  reports/findings.md
        └──►  app/dashboard.py   (Streamlit)
```

## Quick start

```bash
git clone https://github.com/<your-username>/hospital-readmissions-analytics.git
cd hospital-readmissions-analytics
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -e ".[dashboard,dev]"

readmit run                      # download -> validate -> load -> model -> report
streamlit run app/dashboard.py   # open http://localhost:8501
make test                        # 25 tests, no network needed
```

## Findings

CMS FY 2026 HRRP release; performance period July 2021 to June 2024; 2,833 hospitals.
Full output: [reports/findings.md](reports/findings.md).

**Star rating is the strongest signal.** Spearman ρ = −0.43 (n = 2,416). The median excess
readmission ratio falls steadily from 1.051 at 1-star hospitals to 0.968 at 5-star
hospitals. The overall star rating includes readmission measures, so part of this
relationship is built in.

**Ownership is statistically significant but small.** For-profit hospitals have a higher
median ratio than non-profits (1.022 vs 1.002; Kruskal-Wallis p < 0.001), but ownership
explains only about 2% of the variation (ε² = 0.023). With about 2,400 hospitals, even small
differences are significant, so effect size matters more than the p-value here.

**Conditions look alike on average and differ in spread.** Every condition sits near a
median of 1.0, with 47–50% of hospitals in excess. That centering comes from how CMS
sets the expected rate. Hip/knee replacement has the widest top end (90th percentile
ratio 1.205), so hospitals differ most there.

**23 of 43 states are reliably above or below expected.** New Jersey, Massachusetts and
Florida run high; Idaho, Oregon and Washington run low (95% bootstrap intervals that
exclude 1.0).

## Engineering decisions

**Releases are resolved at run time, not hard-coded.** CMS publishes each release under a
new file URL. The extractor asks the catalog's metastore API for the current CSV, and
downloads only when the catalog's `modified` date changes. Every file is logged in
`data/raw/manifest.json` with its URL, release date, SHA-256 and row count, so any result
can be traced back to the exact file it came from.

**Everything is read as text first.** CMS mixes numbers with placeholders such as
`"Too Few to Report"` and `"N/A"`. Letting pandas guess types would silently turn those
into NaN and lose the reason. `transform.to_number` keeps a `*_suppressed` flag: a
suppressed value (too few patients) is a different thing from a value that is just bad,
and the quality checks catch the second kind.

**Facility IDs are repaired.** CMS Certification Numbers are 6 characters, and a round
trip through Excel strips leading zeros (`010001` → `10001`), which silently breaks
joins. IDs are zero-padded, and a join-coverage check fails the run if more than 5% of
HRRP hospitals can't be matched.

**Data-quality checks with severity.** `error` checks (duplicate keys, unknown measures,
readmissions > discharges, impossible ratios, bad dates) stop the pipeline before
anything reaches the warehouse. `warn` checks (ratio ≠ predicted ÷ expected, missing
ratios) are reported and the run continues. Every failure records a count and example rows.

**Layered SQL models.** Staging tables mirror the cleaned sources. `dim_hospital` and
`fct_readmissions` are the conformed layer. `mart_*` tables are what the analysis and
dashboard read. Files in `sql/` run in filename order, so dependencies are explicit.

**Discharge-weighted averages.** A hospital's overall ERR weights each condition by its
discharges, so a 30-patient condition doesn't count as much as a 900-patient one.

**Statistics that fit the data.** ERRs are skewed with outliers, so the analysis uses
rank-based tests (Kruskal-Wallis with ε² effect size, Spearman correlation) rather than
ANOVA and Pearson. State comparisons use bootstrap confidence intervals and leave out
states with fewer than 10 hospitals. A state is flagged only when its whole interval sits
above or below 1.0.

**Testable without the internet.** The test fixtures reproduce the raw CMS format, quirks
included (real headers, placeholder strings, a stripped leading zero), so CI never hits
the network. The downloader is tested against a fake HTTP session.

## Data

| Dataset                                                                                         | CMS ID      | Grain                |
| ----------------------------------------------------------------------------------------------- | ----------- | -------------------- |
| [Hospital Readmissions Reduction Program](https://data.cms.gov/provider-data/dataset/9n3s-kdb3) | `9n3s-kdb3` | hospital × condition |
| [Hospital General Information](https://data.cms.gov/provider-data/dataset/xubh-q36u)            | `xubh-q36u` | hospital             |

Conditions: heart attack (AMI), heart failure (HF), pneumonia (PN), COPD, coronary artery
bypass graft (CABG) and hip/knee replacement. Data dictionary:
[CMS Hospital Data Dictionary](https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf).

## Project layout

```
src/readmissions/
  config.py      dataset IDs, paths, domain constants
  extract.py     catalog API, cached downloads, manifest
  transform.py   typing and cleaning
  quality.py     data-quality checks
  load.py        DuckDB loading and model runner
  sql/           dimension, fact and mart models
  analysis.py    statistical tests and findings report
  pipeline.py    orchestration
  cli.py         `readmit` command
app/dashboard.py Streamlit dashboard
tests/           pytest suite with CMS-format fixtures
```

## Limitations

- Results describe associations, not causes. For-profit status or a low star rating
  doesn't _cause_ readmissions; both may reflect patient populations and resources.
- ERR is already risk-adjusted by CMS. This project does not re-estimate it.
- Maryland hospitals appear in the data but are exempt from HRRP payment reductions under the state's own payment model, so their ratios carry no penalty.

## License

MIT. Data is public domain, from the Centers for Medicare & Medicaid Services.
