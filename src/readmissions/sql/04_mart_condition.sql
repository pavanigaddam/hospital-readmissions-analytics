-- National picture per condition.
CREATE OR REPLACE TABLE mart_condition AS
SELECT
    condition,
    condition_label,
    COUNT(*)                                            AS hospitals,
    AVG(is_excess::INT)                                 AS share_in_excess,
    MEDIAN(err)                                         AS median_err,
    QUANTILE_CONT(err, 0.9)                             AS p90_err,
    SUM(discharges)                                     AS discharges,
    AVG(predicted_rate)                                 AS avg_predicted_rate
FROM fct_readmissions
GROUP BY condition, condition_label
ORDER BY share_in_excess DESC;

-- State x condition, for the dashboard map.
CREATE OR REPLACE TABLE mart_state_condition AS
SELECT
    state,
    condition,
    COUNT(*)                                            AS hospitals,
    AVG(is_excess::INT)                                 AS share_in_excess,
    SUM(err * discharges) / NULLIF(SUM(discharges), 0)  AS weighted_err
FROM fct_readmissions
GROUP BY state, condition;
