"""Interactive dashboard. Run from the project folder: streamlit run dashboard.py"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from src.create_db import validate_employees_df

ROOT = Path(__file__).parent


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data" / "employees.csv")
    validate_employees_df(df)
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    return df


def query_views(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the project's SQL views on the filtered rows."""
    con = sqlite3.connect(":memory:")
    try:
        df.to_sql("employees", con, index=False)
        con.executescript((ROOT / "src" / "queries.sql").read_text(encoding="utf-8"))
        departments = pd.read_sql_query("SELECT * FROM department_kpis", con)
        people = pd.read_sql_query("SELECT * FROM employee_summary", con)
    finally:
        con.close()
    return departments, people


st.set_page_config(page_title="Employee performance", layout="wide")
st.title("Employee performance")
st.caption("Synthetic HR data, for demonstration only.")

data = load_data()
dates = pd.to_datetime(data["date"])
first, last = dates.min().date(), dates.max().date()

all_departments = sorted(data["department"].unique())
chosen = st.sidebar.multiselect("Departments", all_departments, default=all_departments)
start = st.sidebar.date_input("From", first, min_value=first, max_value=last)
end = st.sidebar.date_input("To", last, min_value=first, max_value=last)

rows = data[data["department"].isin(chosen) & data["date"].between(str(start), str(end))]
if rows.empty:
    st.info("No records match. Choose at least one department and a valid date range.")
    st.stop()

departments, people = query_views(rows)

cols = st.columns(4)
cols[0].metric("Employees", rows["employee_id"].nunique())
cols[1].metric("Average rating", f"{rows['rating'].mean():.2f}")
hours = rows["hours_worked"].sum()
cols[2].metric("Tasks per hour", f"{rows['tasks_completed'].sum() / hours:.2f}" if hours else "n/a")
cols[3].metric("Absence rate", f"{rows['absences'].mean():.1%}")

left, right = st.columns(2)
left.subheader("Average rating by department")
left.bar_chart(departments, x="department", y="avg_rating")
right.subheader("Total tasks by department")
right.bar_chart(departments, x="department", y="total_tasks")

st.subheader("Daily average rating")
st.line_chart(rows.groupby("date", as_index=False)["rating"].mean(), x="date", y="rating")

st.subheader("Hours worked and tasks completed")
st.scatter_chart(rows, x="hours_worked", y="tasks_completed", color="department")

st.subheader("Employees")
people = people.sort_values("tasks_per_hour", ascending=False)
st.dataframe(people, hide_index=True)
st.download_button("Download CSV", people.to_csv(index=False), "employees_filtered.csv")
