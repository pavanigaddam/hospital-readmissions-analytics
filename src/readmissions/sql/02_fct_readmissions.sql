-- One row per hospital x condition with a usable excess readmission ratio (ERR).
-- ERR > 1 means more readmissions than CMS expected for that hospital's patient mix;
-- that is what triggers the HRRP payment reduction.
CREATE OR REPLACE TABLE fct_readmissions AS
SELECT
    r.facility_id,
    COALESCE(h.facility_name, r.facility_name) AS facility_name,
    r.state,
    r.condition,
    r.condition_label,
    r.number_of_discharges                      AS discharges,
    r.number_of_readmissions                    AS readmissions,
    r.number_of_readmissions_suppressed         AS readmissions_suppressed,
    r.excess_readmission_ratio                  AS err,
    r.predicted_readmission_rate / 100.0        AS predicted_rate,
    r.expected_readmission_rate / 100.0         AS expected_rate,
    r.excess_readmission_ratio > 1              AS is_excess,
    r.start_date,
    r.end_date,
    h.ownership_group,
    h.hospital_type,
    h.overall_rating
FROM stg_hrrp AS r
LEFT JOIN dim_hospital AS h USING (facility_id)
WHERE r.excess_readmission_ratio IS NOT NULL;
