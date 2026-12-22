"""Tunga Valley member value dashboard. Reads only clean tables, never raw files."""
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

CLEAN = Path(__file__).parents[1] / "data" / "clean"
GREEN, OCHRE = "#2F7D4F", "#C98A1B"

# Proposed tables and columns: agree these with the data owners
TABLES = {
    "member_vs_market": ["month", "areca_type", "is_member", "quantity_qtl", "gain_loss"],
    "tender_results": ["tender_week", "areca_type", "tender_rate", "market_rate"],
    "declining_members": ["member_code", "earlier_qtl", "recent_qtl", "last_supply_date"],
    "payment_delays": ["month", "member_code", "delay_days"],
    "data_quality": ["file_name", "status", "reason", "row_count"],
}

st.set_page_config(page_title="Tunga Valley Member Value", page_icon="🌴", layout="wide")
st.markdown(
    f"""<div style="background:{GREEN};border-bottom:6px solid {OCHRE};
    border-radius:8px;padding:1.4rem 1.6rem;margin-bottom:1rem;color:white">
    <div style="font-size:2rem;font-weight:700">🌴 Tunga Valley member value</div>
    <div>What members get from the cooperative, against the market</div></div>""",
    unsafe_allow_html=True,
)


def load(name):
    """Return the listed columns, or an empty table if the data is not ready."""
    empty = pd.DataFrame(columns=TABLES[name])
    path = CLEAN / f"{name}.parquet"
    if not path.exists():
        st.caption(f"Waiting for {name}.parquet")
        return empty
    df = duckdb.read_parquet(str(path)).df()
    missing = [c for c in TABLES[name] if c not in df.columns]
    if missing:
        st.error(f"{name}.parquet is missing: {', '.join(missing)}")
        return empty
    return df[TABLES[name]]


def figures(items):
    st.subheader("Figures")
    for column, (label, value) in zip(st.columns(len(items)), items):
        column.metric(label, value, border=True)


def chart(title, data, draw=st.bar_chart, color=GREEN):
    st.subheader(title)
    if data is None or data.empty:
        with st.container(border=True):
            st.write("📊 The chart will appear when data is available.")
    else:
        draw(data, color=color)


def table(df):
    st.subheader("Table")
    st.dataframe(df, hide_index=True)


def number(value, pattern="{:,.1f}"):
    return "No data" if pd.isna(value) else pattern.format(value)


def total(df, column):
    return df[column].sum(min_count=1)


def by(df, key, column):
    return None if df.empty else df.groupby(key)[column].sum(min_count=1)


def type_summary(df):
    if df.empty:
        return pd.DataFrame(columns=["areca_type", "quantity_qtl", "gain_loss"])
    cols = ["quantity_qtl", "gain_loss"]
    return df.groupby("areca_type", as_index=False)[cols].sum(min_count=1)


tabs = st.tabs(["Overview", "Member vs market", "Tender results", "Declining members",
                "Non-members", "Payment delays", "Data quality"])

with tabs[0]:
    sales = load("member_vs_market")
    members = sales[sales["is_member"] == True]
    figures([
        ("Member quantity (quintals)", number(total(members, "quantity_qtl"))),
        ("Gain or loss (₹)", number(total(members, "gain_loss"), "{:,.0f}")),
        ("Arecanut types", number(members["areca_type"].nunique() or None, "{:.0f}")),
    ])
    chart("Gain or loss by arecanut type (₹)", by(members, "areca_type", "gain_loss"))
    table(type_summary(members))

with tabs[1]:
    months = sorted(members["month"].unique())
    chosen = st.multiselect("Month", months, default=months)
    view = members[members["month"].isin(chosen)]
    figures([
        ("Quantity (quintals)", number(total(view, "quantity_qtl"))),
        ("Gain or loss (₹)", number(total(view, "gain_loss"), "{:,.0f}")),
    ])
    chart("Gain or loss by month (₹)", by(view, "month", "gain_loss"))
    table(type_summary(view))

with tabs[2]:
    df = load("tender_results")
    kind = st.selectbox("Arecanut type", sorted(df["areca_type"].unique()))
    view = df[df["areca_type"] == kind].sort_values("tender_week")
    figures([("Tender weeks", number(view["tender_week"].nunique() or None, "{:.0f}"))])
    rates = view.set_index("tender_week")[["tender_rate", "market_rate"]]
    chart("Tender and market rate (Thursday to Wednesday)", rates,
          st.line_chart, [GREEN, OCHRE])
    table(view)

with tabs[3]:
    df = load("declining_members")
    figures([("Members listed", number(df["member_code"].nunique() or None, "{:.0f}"))])
    supply = df.set_index("member_code")[["earlier_qtl", "recent_qtl"]]
    chart("Earlier and recent supply (quintals)", supply, color=[GREEN, OCHRE])
    table(df)

with tabs[4]:
    others = sales[sales["is_member"] == False]
    figures([("Non-member quantity (quintals)", number(total(others, "quantity_qtl")))])
    chart("Quantity by arecanut type", by(others, "areca_type", "quantity_qtl"),
          color=OCHRE)
    table(type_summary(others)[["areca_type", "quantity_qtl"]])

with tabs[5]:
    df = load("payment_delays")
    middle = None if df.empty else df["delay_days"].median()
    figures([("Median delay (days)", number(middle, "{:.0f}"))])
    monthly = None if df.empty else df.groupby("month")["delay_days"].median()
    chart("Median delay by month (days)", monthly, color=OCHRE)
    table(df)

with tabs[6]:
    df = load("data_quality")
    figures([("Rows accounted for", number(total(df, "row_count"), "{:,.0f}"))])
    chart("Rows by status", by(df, "status", "row_count"))
    table(df)