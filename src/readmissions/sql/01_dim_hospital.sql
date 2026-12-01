-- One row per hospital. Ownership is grouped into a few readable buckets, because CMS
-- uses about a dozen detailed categories and several have too few hospitals to compare.
CREATE OR REPLACE TABLE dim_hospital AS
SELECT
    facility_id,
    facility_name,
    city,
    state,
    hospital_type,
    hospital_ownership,
    CASE
        WHEN hospital_ownership ILIKE 'Voluntary non-profit%' THEN 'Non-profit'
        WHEN hospital_ownership ILIKE 'Proprietary%'          THEN 'For-profit'
        WHEN hospital_ownership ILIKE 'Government%'
          OR hospital_ownership ILIKE 'Veterans%'
          OR hospital_ownership ILIKE 'Department of Defense%' THEN 'Government'
        WHEN hospital_ownership ILIKE 'Physician%'            THEN 'Physician-owned'
        WHEN hospital_ownership ILIKE 'Tribal%'               THEN 'Tribal'
        ELSE 'Other'
    END AS ownership_group,
    emergency_services,
    overall_rating
FROM stg_hospitals;
