"""Tunga Valley member value dashboard. Reads only clean tables, never raw files."""
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

CLEAN = Path(__file__).parents[1] / "data" / "clean"
GREEN, OCHRE, MUTED = "#2F7D4F", "#C98A1B", "#6B7280"

# Proposed data contract: confirm these table names and columns with Sayali & Patro
TABLES = {
    "member_vs_market": ["month", "areca_type", "is_member", "quantity_qtl", "gain_loss"],
    "tender_results": ["tender_week", "areca_type", "tender_rate", "market_rate"],
    "declining_members": ["member_code", "earlier_qtl", "recent_qtl", "last_supply_date"],
    "payment_delays": ["month", "member_code", "delay_days"],
    "data_quality": ["file_name", "status", "reason", "row_count"],
}

st.set_page_config(
    page_title="Tunga Valley Member Value",
    page_icon="🌴",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    f"""
    <div style="background:{GREEN};border-bottom:6px solid {OCHRE};
    border-radius:10px;padding:1.4rem 1.8rem;margin-bottom:1.2rem;color:white">
        <div style="font-size:2rem;font-weight:700;line-height:1.2">
            🌴 Tunga Valley Member Value
        </div>
        <div style="font-size:1rem;opacity:0.92;margin-top:0.25rem">
            Member Value & Market Intelligence Dashboard · Dec 2025 – Nov 2026
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def load(name: str) -> pd.DataFrame:
    """Return the listed columns from a clean Parquet table, or an empty DataFrame."""
    empty = pd.DataFrame(columns=TABLES[name])
    path = CLEAN / f"{name}.parquet"
    if not path.exists():
        return empty
    try:
        df = duckdb.read_parquet(str(path)).df()
    except Exception as exc:
        st.error(f"Could not read `{name}.parquet`: {exc}")
        return empty

    missing = [c for c in TABLES[name] if c not in df.columns]
    if missing:
        st.error(f"`{name}.parquet` is missing expected columns: {', '.join(missing)}")
        return empty
    return df[TABLES[name]].copy()


def fmt_number(value, pattern="{:,.1f}") -> str:
    return "No data" if value is None or pd.isna(value) else pattern.format(value)


def safe_sum(df: pd.DataFrame, column: str):
    if df.empty or column not in df.columns:
        return None
    series = pd.to_numeric(df[column], errors="coerce")
    return series.sum(min_count=1)


def safe_groupby_sum(df: pd.DataFrame, key: str, column: str):
    if df.empty or key not in df.columns or column not in df.columns:
        return None
    temp = df[[key, column]].copy()
    temp[column] = pd.to_numeric(temp[column], errors="coerce")
    grouped = temp.dropna(subset=[key]).groupby(key)[column].sum(min_count=1)
    return None if grouped.empty else grouped


def type_summary(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["areca_type", "quantity_qtl", "gain_loss"])
    temp = df.copy()
    for col in ("quantity_qtl", "gain_loss"):
        temp[col] = pd.to_numeric(temp[col], errors="coerce")
    return temp.groupby("areca_type", as_index=False)[["quantity_qtl", "gain_loss"]].sum(
        min_count=1
    )


def render_kpis(items):
    cols = st.columns(len(items))
    for col, (label, value, help_text) in zip(cols, items):
        col.metric(label, value, help=help_text, border=True)


def render_chart(title: str, data, draw=st.bar_chart, color=GREEN, empty_msg=None):
    st.subheader(title)
    if data is None or (hasattr(data, "empty") and data.empty):
        with st.container(border=True):
            st.info(empty_msg or "Waiting for validated clean data in `data/clean/`.")
    else:
        draw(data, color=color)


def render_table(df: pd.DataFrame, title: str = "Details"):
    st.subheader(title)
    if df.empty:
        st.caption("No rows available yet.")
    else:
        st.dataframe(df, hide_index=True, use_container_width=True)


# --- Load clean tables ---
sales_raw = load("member_vs_market")
tender_raw = load("tender_results")
declining_raw = load("declining_members")
delays_raw = load("payment_delays")
quality_raw = load("data_quality")

# --- Sidebar: Global filters & data readiness ---
with st.sidebar:
    st.header("Filters")
    available_months = sorted(sales_raw["month"].dropna().astype(str).unique())
    available_types = sorted(sales_raw["areca_type"].dropna().astype(str).unique())

    if available_months:
        selected_months = st.multiselect("Month", available_months, default=available_months)
    else:
        selected_months = []
        st.caption("Month filter activates once `member_vs_market.parquet` is loaded.")

    if available_types:
        selected_types = st.multiselect("Arecanut type", available_types, default=available_types)
    else:
        selected_types = []
        st.caption("Variety filter activates once `member_vs_market.parquet` is loaded.")

    st.divider()
    st.subheader("Data readiness")
    for table_name in TABLES:
        exists = (CLEAN / f"{table_name}.parquet").exists()
        badge = "🟢 Ready" if exists else "🟡 Pending"
        st.write(f"{badge} · `{table_name}`")

# Apply global filters safely to sales
sales = sales_raw.copy()
if selected_months and not sales.empty:
    sales = sales[sales["month"].astype(str).isin(selected_months)]
if selected_types and not sales.empty:
    sales = sales[sales["areca_type"].astype(str).isin(selected_types)]

members = sales[sales["is_member"] == True] if not sales.empty else sales
non_members = sales[sales["is_member"] == False] if not sales.empty else sales

# --- Main Tabs ---
tabs = st.tabs([
    "Overview",
    "Member vs market",
    "Tender results",
    "Declining members",
    "Non-members",
    "Payment delays",
    "Data quality",
])

with tabs[0]:
    st.caption("High-level summary of cooperative performance against market benchmarks.")
    render_kpis([
        (
            "Member quantity (qtl)",
            fmt_number(safe_sum(members, "quantity_qtl")),
            "Total quantity supplied by members in selected period.",
        ),
        (
            "Member gain / loss (₹)",
            fmt_number(safe_sum(members, "gain_loss"), "{:,.0f}"),
            "Net cooperative gain or loss vs. APMC market rate (formula pending confirmation).",
        ),
        (
            "Arecanut varieties",
            fmt_number(members["areca_type"].dropna().nunique() or None, "{:.0f}"),
            "Distinct arecanut types traded by members.",
        ),
        (
            "Declining members",
            fmt_number(declining_raw["member_code"].dropna().nunique() or None, "{:.0f}"),
            "Members flagged for supply decline (period threshold pending confirmation).",
        ),
    ])

    col_left, col_right = st.columns(2)
    with col_left:
        render_chart(
            "Gain or loss by arecanut type (₹)",
            safe_groupby_sum(members, "areca_type", "gain_loss"),
            color=GREEN,
        )
    with col_right:
        if sales.empty:
            render_chart("Member vs non-member quantity (qtl)", None, color=OCHRE)
        else:
            split = (
                sales.assign(group=sales["is_member"].map({True: "Member", False: "Non-member"}))
                .groupby("group")["quantity_qtl"]
                .sum(min_count=1)
            )
            render_chart("Member vs non-member quantity (qtl)", split, color=OCHRE)

    render_table(type_summary(members), "Member summary by variety")

with tabs[1]:
    st.caption("Monthly member quantities and cooperative gain/loss compared with market rates.")
    render_kpis([
        ("Member quantity (qtl)", fmt_number(safe_sum(members, "quantity_qtl")), None),
        ("Gain / loss (₹)", fmt_number(safe_sum(members, "gain_loss"), "{:,.0f}"), None),
    ])
    render_chart(
        "Gain or loss by month (₹)",
        safe_groupby_sum(members, "month", "gain_loss"),
        color=GREEN,
    )
    render_table(type_summary(members), "Variety breakdown")

with tabs[2]:
    st.caption(
        "Structured around the Weekly Tender Result sheet (Thursday to Wednesday). "
        "Field mappings pending inspection of the actual workbook."
    )
    if tender_raw.empty:
        render_kpis([("Tender weeks", "No data", None)])
        render_chart(
            "Tender rate vs market rate",
            None,
            draw=st.line_chart,
            color=[GREEN, OCHRE],
            empty_msg="Waiting for `tender_results.parquet`.",
        )
        render_table(tender_raw, "Weekly tender table")
    else:
        kinds = sorted(tender_raw["areca_type"].dropna().astype(str).unique())
        if not kinds:
            st.warning("No valid arecanut types found in `tender_results.parquet`.")
        else:
            kind = st.selectbox("Arecanut type", kinds)
            view = tender_raw[tender_raw["areca_type"].astype(str) == kind].sort_values(
                "tender_week"
            )
            render_kpis([
                ("Tender weeks", fmt_number(view["tender_week"].dropna().nunique() or None, "{:.0f}"), None),
            ])
            rates = view.set_index("tender_week")[["tender_rate", "market_rate"]]
            render_chart(
                f"Tender vs market rate — {kind}",
                rates,
                draw=st.line_chart,
                color=[GREEN, OCHRE],
            )
            render_table(view, "Weekly tender table")

with tabs[3]:
    st.caption("Members with lower recent supply compared to an earlier baseline period.")
    render_kpis([
        ("Members listed", fmt_number(declining_raw["member_code"].dropna().nunique() or None, "{:.0f}"), None),
        ("Earlier supply (qtl)", fmt_number(safe_sum(declining_raw, "earlier_qtl")), None),
        ("Recent supply (qtl)", fmt_number(safe_sum(declining_raw, "recent_qtl")), None),
    ])
    if declining_raw.empty:
        render_chart(
            "Earlier vs recent supply (qtl)",
            None,
            color=[GREEN, OCHRE],
            empty_msg="Waiting for `declining_members.parquet`.",
        )
    else:
        supply = declining_raw.set_index("member_code")[["earlier_qtl", "recent_qtl"]]
        render_chart("Earlier vs recent supply (qtl)", supply, color=[GREEN, OCHRE])
    render_table(declining_raw, "Declining member details")

with tabs[4]:
    st.caption("Summary of non-member arecanut supply handled by the cooperative.")
    render_kpis([
        ("Non-member quantity (qtl)", fmt_number(safe_sum(non_members, "quantity_qtl")), None),
        ("Arecanut varieties", fmt_number(non_members["areca_type"].dropna().nunique() or None, "{:.0f}"), None),
    ])
    render_chart(
        "Non-member quantity by arecanut type (qtl)",
        safe_groupby_sum(non_members, "areca_type", "quantity_qtl"),
        color=OCHRE,
    )
    render_table(type_summary(non_members)[["areca_type", "quantity_qtl"]], "Non-member breakdown")

with tabs[5]:
    st.caption("Monthly payment delay trends (delay threshold pending team decision).")
    middle = None
    if not delays_raw.empty:
        middle = pd.to_numeric(delays_raw["delay_days"], errors="coerce").median()
    render_kpis([
        ("Median delay (days)", fmt_number(middle, "{:.0f}"), None),
        ("Records tracked", fmt_number(len(delays_raw) or None, "{:,.0f}"), None),
    ])
    if delays_raw.empty:
        render_chart(
            "Median delay by month (days)",
            None,
            color=OCHRE,
            empty_msg="Waiting for `payment_delays.parquet`.",
        )
    else:
        monthly_delays = (
            delays_raw.assign(delay_days=pd.to_numeric(delays_raw["delay_days"], errors="coerce"))
            .groupby("month")["delay_days"]
            .median()
        )
        render_chart("Median delay by month (days)", monthly_delays, color=OCHRE)
    render_table(delays_raw, "Payment delay records")

with tabs[6]:
    st.caption("Validation results and ledger anomalies reported during file inspection.")
    render_kpis([
        ("Rows accounted for", fmt_number(safe_sum(quality_raw, "row_count"), "{:,.0f}"), None),
        ("Files checked", fmt_number(quality_raw["file_name"].dropna().nunique() or None, "{:.0f}"), None),
    ])
    render_chart(
        "Rows by validation status",
        safe_groupby_sum(quality_raw, "status", "row_count"),
        color=GREEN,
        empty_msg="Waiting for `data_quality.parquet` from Patro's validation.",
    )
    render_table(quality_raw, "File validation log")