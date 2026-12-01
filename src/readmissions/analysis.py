"""Statistical questions answered from the warehouse.

1. Which conditions most often push hospitals into excess readmissions?
2. Does ownership type (non-profit, for-profit, government) relate to excess readmissions?
3. Do hospitals with higher CMS star ratings have fewer excess readmissions?
4. Which states stand out once sampling noise is taken into account?

Readmission ratios are skewed and have outliers, so these use rank-based tests
(Kruskal-Wallis, Spearman) instead of ANOVA and Pearson, and bootstrap confidence
intervals instead of assuming normality.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from readmissions.config import MIN_HOSPITALS_PER_STATE


def condition_summary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(
        "SELECT condition_label, hospitals, share_in_excess, median_err, p90_err "
        "FROM mart_condition ORDER BY share_in_excess DESC"
    ).df()


def _hospitals(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute(
        "SELECT facility_id, state, ownership_group, overall_rating, weighted_err, "
        "conditions_in_excess, conditions_measured FROM mart_hospital"
    ).df()


@dataclass
class OwnershipResult:
    medians: pd.DataFrame  # group, hospitals, median_err, share_any_excess
    h_statistic: float
    p_value: float
    epsilon_squared: float  # effect size: share of rank variance explained by group


def ownership_test(con: duckdb.DuckDBPyConnection, min_group: int = 30) -> OwnershipResult:
    df = _hospitals(con).dropna(subset=["ownership_group", "weighted_err"])
    sizes = df["ownership_group"].value_counts()
    df = df[df["ownership_group"].isin(sizes[sizes >= min_group].index)]
    groups = [g["weighted_err"].to_numpy() for _, g in df.groupby("ownership_group")]
    if len(groups) < 2:
        raise ValueError("Need at least two ownership groups with enough hospitals")

    h, p = stats.kruskal(*groups)
    n, k = len(df), len(groups)
    eps2 = max((h - k + 1) / (n - k), 0.0)

    medians = (
        df.assign(any_excess=df["conditions_in_excess"] > 0)
        .groupby("ownership_group")
        .agg(
            hospitals=("weighted_err", "size"),
            median_err=("weighted_err", "median"),
            share_any_excess=("any_excess", "mean"),
        )
        .sort_values("median_err", ascending=False)
        .reset_index()
    )
    return OwnershipResult(medians, float(h), float(p), float(eps2))


@dataclass
class CorrelationResult:
    rho: float
    p_value: float
    n: int
    by_rating: pd.DataFrame


def rating_correlation(con: duckdb.DuckDBPyConnection) -> CorrelationResult:
    df = _hospitals(con).dropna(subset=["overall_rating", "weighted_err"])
    rho, p = stats.spearmanr(df["overall_rating"], df["weighted_err"])
    by_rating = (
        df.groupby("overall_rating")["weighted_err"]
        .agg(hospitals="size", median_err="median")
        .reset_index()
    )
    return CorrelationResult(float(rho), float(p), len(df), by_rating)


def bootstrap_mean_ci(
    values: np.ndarray, n_boot: int = 2_000, level: float = 0.95, seed: int = 0
) -> tuple[float, float]:
    """Percentile bootstrap CI for the mean: resample hospitals with replacement."""
    rng = np.random.default_rng(seed)
    samples = rng.choice(values, size=(n_boot, len(values)), replace=True).mean(axis=1)
    tail = (1 - level) / 2
    low, high = np.quantile(samples, [tail, 1 - tail])
    return float(low), float(high)


def state_ranking(
    con: duckdb.DuckDBPyConnection, min_hospitals: int = MIN_HOSPITALS_PER_STATE
) -> pd.DataFrame:
    """Mean hospital ERR per state with a 95% bootstrap CI.

    `differs_from_1` is True only when the whole interval sits above or below 1.0,
    meaning the state's hospitals are, on average, reliably worse or better than expected.
    """
    df = _hospitals(con).dropna(subset=["weighted_err"])
    rows = []
    for state, g in df.groupby("state"):
        if len(g) < min_hospitals:
            continue
        values = g["weighted_err"].to_numpy()
        # crc32 gives each state a fixed seed, so results are identical on every run.
        low, high = bootstrap_mean_ci(values, seed=zlib.crc32(state.encode()))
        rows.append(
            {
                "state": state,
                "hospitals": len(g),
                "mean_err": values.mean(),
                "ci_low": low,
                "ci_high": high,
                "differs_from_1": low > 1 or high < 1,
            }
        )
    return pd.DataFrame(rows).sort_values("mean_err", ascending=False).reset_index(drop=True)


def _table(df: pd.DataFrame, pct: tuple[str, ...] = (), dec: int = 3) -> str:
    def fmt(col, v):
        if isinstance(v, (bool, np.bool_)):
            return "yes" if v else "no"
        if isinstance(v, (float, np.floating)):
            return f"{v:.1%}" if col in pct else f"{v:.{dec}f}"
        return str(v)

    header = "| " + " | ".join(df.columns) + " |"
    sep = "|" + "---|" * len(df.columns)
    body = ["| " + " | ".join(fmt(c, v) for c, v in row.items()) + " |" for _, row in df.iterrows()]
    return "\n".join([header, sep, *body])


def findings_markdown(con: duckdb.DuckDBPyConnection) -> str:
    """Build the findings report. Every number in it comes from the warehouse."""
    cond = condition_summary(con)
    own = ownership_test(con)
    corr = rating_correlation(con)
    states = state_ranking(con)
    period = con.execute("SELECT MIN(start_date), MAX(end_date) FROM fct_readmissions").fetchone()
    n_hosp = con.execute("SELECT COUNT(*) FROM mart_hospital").fetchone()[0]
    flagged = states[states["differs_from_1"]]

    sig = "statistically significant" if own.p_value < 0.05 else "not statistically significant"
    direction = "lower" if corr.rho < 0 else "higher"
    return f"""# Findings

Performance period {period[0]:%b %Y} to {period[1]:%b %Y}; {n_hosp:,} hospitals with at least
one reported excess readmission ratio (ERR). ERR > 1 means more readmissions than expected.

## 1. Conditions

{_table(cond, pct=("share_in_excess",))}

## 2. Ownership type

Kruskal-Wallis H = {own.h_statistic:.1f}, p = {own.p_value:.2g}, effect size ε² = \
{own.epsilon_squared:.3f}. The difference between groups is {sig}. ε² is the share of the
variation in hospital ERR that ownership type accounts for.

{_table(own.medians, pct=("share_any_excess",))}

## 3. Star rating

Spearman ρ = {corr.rho:.3f} (p = {corr.p_value:.2g}, n = {corr.n:,}): higher-rated hospitals
tend to have {direction} excess readmission ratios.

{_table(corr.by_rating)}

## 4. States

{len(states)} states have at least {MIN_HOSPITALS_PER_STATE} hospitals. {len(flagged)} have a
95% bootstrap interval that excludes 1.0.

{_table(flagged) if len(flagged) else "_No state's interval excludes 1.0._"}

_Source: CMS Provider Data Catalog (Hospital Readmissions Reduction Program; Hospital General
Information). Associations only; these results do not establish causes._
"""
