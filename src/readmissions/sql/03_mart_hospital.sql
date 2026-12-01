-- One row per hospital: how many conditions it is measured on, how many are in excess,
-- and a discharge-weighted average ERR. Weighting by discharges stops a condition with
-- 30 patients from counting as much as one with 900.
CREATE OR REPLACE TABLE mart_hospital AS
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY facility_id ORDER BY err DESC) AS worst_rank
    FROM fct_readmissions
)
SELECT
    facility_id,
    ANY_VALUE(facility_name)                                   AS facility_name,
    ANY_VALUE(state)                                           AS state,
    ANY_VALUE(ownership_group)                                 AS ownership_group,
    ANY_VALUE(overall_rating)                                  AS overall_rating,
    COUNT(*)                                                   AS conditions_measured,
    COUNT(*) FILTER (WHERE is_excess)                          AS conditions_in_excess,
    SUM(discharges)                                            AS total_discharges,
    SUM(err * discharges) / NULLIF(SUM(discharges), 0)         AS weighted_err,
    MAX(CASE WHEN worst_rank = 1 THEN condition_label END)     AS worst_condition,
    MAX(err)                                                   AS worst_err
FROM ranked
GROUP BY facility_id;
