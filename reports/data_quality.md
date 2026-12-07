# Data-quality report

```
[PASS ] hrrp: one row per hospital and condition
[PASS ] hrrp: facility_id is a 6-character CCN
[PASS ] hrrp: measure is a known HRRP condition
[PASS ] hrrp: excess ratio = predicted / expected
[PASS ] hrrp: excess ratio in a plausible range (0, 3)
[PASS ] hrrp: readmissions <= discharges
[PASS ] hrrp: performance period start < end
[WARN ] hrrp: excess ratio reported: 6,610 rows (36.1%) no ratio (usually too few cases)
[PASS ] hospitals: facility_id is unique
[PASS ] hospitals: star rating is 1-5 when present
[WARN ] join: every HRRP hospital exists in General Information: 222 rows (1.2%) facility_id not found
```
