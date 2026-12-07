# Findings

Performance period Jul 2021 to Jun 2024; 2,833 hospitals with at least
one reported excess readmission ratio (ERR). ERR > 1 means more readmissions than expected.

## 1. Conditions

| condition_label | hospitals | share_in_excess | median_err | p90_err |
|---|---|---|---|---|
| Coronary artery bypass graft | 878 | 49.9% | 1.000 | 1.117 |
| Heart attack | 1736 | 49.7% | 0.999 | 1.084 |
| Heart failure | 2621 | 48.9% | 0.998 | 1.085 |
| Hip/knee replacement | 1447 | 47.9% | 0.992 | 1.205 |
| Chronic obstructive pulmonary disease | 2323 | 47.2% | 0.997 | 1.060 |
| Pneumonia | 2715 | 46.8% | 0.996 | 1.088 |

## 2. Ownership type

Kruskal-Wallis H = 56.9, p = 4.4e-13, effect size ε² = 0.023. The difference between groups is statistically significant. ε² is the share of the
variation in hospital ERR that ownership type accounts for.

| ownership_group | hospitals | median_err | share_any_excess |
|---|---|---|---|
| For-profit | 458 | 1.022 | 90.8% |
| Government | 307 | 1.011 | 92.2% |
| Non-profit | 1669 | 1.002 | 87.9% |

## 3. Star rating

Spearman ρ = -0.425 (p = 1.7e-106, n = 2,416): higher-rated hospitals
tend to have lower excess readmission ratios.

| overall_rating | hospitals | median_err |
|---|---|---|
| 1 | 158 | 1.051 |
| 2 | 538 | 1.029 |
| 3 | 781 | 1.008 |
| 4 | 678 | 0.990 |
| 5 | 261 | 0.968 |

## 4. States

43 states have at least 10 hospitals. 23 have a
95% bootstrap interval that excludes 1.0.

| state | hospitals | mean_err | ci_low | ci_high | differs_from_1 |
|---|---|---|---|---|---|
| NJ | 61 | 1.036 | 1.020 | 1.051 | yes |
| MA | 52 | 1.036 | 1.011 | 1.058 | yes |
| WV | 21 | 1.027 | 1.012 | 1.040 | yes |
| MS | 43 | 1.025 | 1.013 | 1.036 | yes |
| FL | 159 | 1.024 | 1.016 | 1.032 | yes |
| LA | 48 | 1.023 | 1.009 | 1.041 | yes |
| NV | 18 | 1.023 | 1.002 | 1.042 | yes |
| IL | 103 | 1.021 | 1.012 | 1.030 | yes |
| CA | 224 | 1.020 | 1.011 | 1.028 | yes |
| AL | 48 | 1.019 | 1.007 | 1.032 | yes |
| KY | 51 | 1.019 | 1.006 | 1.033 | yes |
| GA | 76 | 1.017 | 1.009 | 1.026 | yes |
| NY | 119 | 1.014 | 1.001 | 1.027 | yes |
| MD | 40 | 0.983 | 0.970 | 0.998 | yes |
| NH | 13 | 0.983 | 0.964 | 1.000 | yes |
| IA | 26 | 0.979 | 0.965 | 0.994 | yes |
| MN | 36 | 0.977 | 0.960 | 0.993 | yes |
| CO | 32 | 0.968 | 0.951 | 0.987 | yes |
| WA | 42 | 0.965 | 0.953 | 0.978 | yes |
| KS | 33 | 0.954 | 0.910 | 0.990 | yes |
| OR | 26 | 0.950 | 0.933 | 0.967 | yes |
| MT | 10 | 0.947 | 0.925 | 0.969 | yes |
| ID | 11 | 0.919 | 0.893 | 0.944 | yes |

_Source: CMS Provider Data Catalog (Hospital Readmissions Reduction Program; Hospital General
Information). Associations only; these results do not establish causes._
