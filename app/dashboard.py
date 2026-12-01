"""Streamlit dashboard over the DuckDB warehouse.

Run `readmit run` first, then:  streamlit run app/dashboard.py
"""

from __future__ import annotations

import os
from pathlib import Path

import duckdb
import plotly.express as px
import streamlit as st

DB_PATH = Path(os.environ.get("READMIT_DB", Path.cwd() / "data" / "readmissions.duckdb"))

st.set_page_config(page_title="Hospital Readmissions", layout="wide")


@st.cache_resource
def connection():
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data
def query(sql: str, params: tuple = ()):
    return connection().execute(sql, list(params)).df()


if not DB_PATH.exists():
    st.error(f"No warehouse at {DB_PATH}. Run `readmit run` first.")
    st.stop()

st.title("Medicare Hospital Readmissions")
st.caption(
    "CMS Hospital Readmissions Reduction Program. An excess readmission ratio (ERR) above 1.0 "
    "means more 30-day readmissions than expected for the hospital's patients, which "
    "triggers a Medicare payment reduction."
)

conditions = query("SELECT condition, condition_label FROM mart_condition ORDER BY condition_label")
labels = dict(zip(conditions["condition_label"], conditions["condition"], strict=True))
choice = st.sidebar.selectbox("Condition", ["All conditions", *labels])
code = labels.get(choice)

where, params = ("WHERE condition = ?", (code,)) if code else ("", ())
kpi = query(
    f"""SELECT COUNT(DISTINCT facility_id) AS hospitals, AVG(is_excess::INT) AS share_excess,
               MEDIAN(err) AS median_err, SUM(discharges) AS discharges
        FROM fct_readmissions {where}""",
    params,
).iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Hospitals", f"{int(kpi.hospitals):,}")
c2.metric("Hospital-conditions in excess", f"{kpi.share_excess:.1%}")
c3.metric("Median ERR", f"{kpi.median_err:.3f}")
c4.metric("Discharges covered", f"{int(kpi.discharges):,}")

left, right = st.columns([3, 2])

with left:
    st.subheader("Share of hospitals in excess, by state")
    state_sql = (
        "SELECT state, hospitals, share_in_excess, weighted_err FROM mart_state_condition "
        "WHERE condition = ?"
        if code
        else """SELECT state, COUNT(*) AS hospitals, AVG(is_excess::INT) AS share_in_excess,
                       SUM(err * discharges) / SUM(discharges) AS weighted_err
                FROM fct_readmissions GROUP BY state"""
    )
    states = query(state_sql, params)
    fig = px.choropleth(
        states,
        locations="state",
        locationmode="USA-states",
        scope="usa",
        color="share_in_excess",
        color_continuous_scale="RdBu_r",
        range_color=(0.2, 0.8),
        hover_data={"hospitals": True, "weighted_err": ":.3f", "share_in_excess": ":.1%"},
        labels={"share_in_excess": "In excess"},
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), coloraxis_colorbar_tickformat=".0%")
    st.plotly_chart(fig, width="stretch")

with right:
    st.subheader("By condition")
    cond = query("SELECT condition_label, share_in_excess FROM mart_condition")
    fig = px.bar(
        cond.sort_values("share_in_excess"),
        x="share_in_excess",
        y="condition_label",
        orientation="h",
        labels={"share_in_excess": "Hospitals in excess", "condition_label": ""},
    )
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), xaxis_tickformat=".0%")
    st.plotly_chart(fig, width="stretch")

st.subheader("ERR by CMS star rating")
by_rating = query(
    "SELECT overall_rating, weighted_err FROM mart_hospital WHERE overall_rating IS NOT NULL"
)
fig = px.box(
    by_rating,
    x="overall_rating",
    y="weighted_err",
    points=False,
    labels={"overall_rating": "Overall star rating", "weighted_err": "Discharge-weighted ERR"},
)
fig.add_hline(y=1.0, line_dash="dot")
st.plotly_chart(fig, width="stretch")

st.subheader("Hospital lookup")
search = st.text_input("Search by hospital name or state", "")
hospitals = query(
    """SELECT facility_name, state, ownership_group, overall_rating, conditions_measured,
              conditions_in_excess, ROUND(weighted_err, 3) AS weighted_err, worst_condition
       FROM mart_hospital
       WHERE ? = '' OR facility_name ILIKE '%' || ? || '%' OR state = UPPER(?)
       ORDER BY weighted_err DESC""",
    (search, search, search),
)
st.dataframe(hospitals, width="stretch", hide_index=True)
