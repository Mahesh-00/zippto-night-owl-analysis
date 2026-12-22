"""Page 3: Sales Analytics."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import apply_filters, inject_css, load_core_data, render_sidebar_filters
from app.components.ui import PALETTE, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Sales Analytics | Zippto Night Owl", page_icon="💰", layout="wide")
inject_css()

data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

render_page_header(
    "💰 Sales & Demand Analytics",
    "Gross GMV, Net GMV, Average Order Value, Refund Rate, and hourly/daily demand patterns.",
    badge="Revenue Analytics",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

gross_gmv = float(df["gmv"].sum())
refunds = float(df["refund_amount"].sum())
net_gmv = gross_gmv - refunds
aov = float(df["gmv"].mean())
refund_rate = 100.0 * refunds / gross_gmv

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Gross GMV", f"₹{gross_gmv:,.0f}", f"{len(df):,} delivered orders", icon="💵")
with c2:
    render_kpi_card("Net GMV", f"₹{net_gmv:,.0f}", f"Refunds: ₹{refunds:,.0f}", icon="💰", tone="pos")
with c3:
    render_kpi_card("Average Order Value", f"₹{aov:,.2f}", "Mean Gross GMV / order", icon="🛒")
with c4:
    render_kpi_card("Refund Rate", f"{refund_rate:.2f}%", "Refunded GMV / Gross GMV", icon="↩️", tone="neg" if refund_rate > 2.5 else "neu")

st.write("")
col1, col2 = st.columns(2)
with col1:
    daily = df.groupby(["order_date_ist", "day_part"], as_index=False).agg(gmv=("gmv", "sum"))
    fig = px.line(
        daily, x="order_date_ist", y="gmv", color="day_part",
        color_discrete_map={"Night": PALETTE["danger"], "Day": PALETTE["primary"]},
        labels={"order_date_ist": "Date (IST)", "gmv": "Gross GMV (₹)"},
    )
    style_plotly_fig(fig, "Daily Gross GMV Trend (Night vs Day)")
    st.plotly_chart(fig, width="stretch")

with col2:
    hourly = df.groupby("order_hour_ist", as_index=False).agg(orders=("order_id", "count"))
    hourly["band"] = hourly["order_hour_ist"].apply(lambda h: "Night (00–03)" if h in [0, 1, 2, 3] else "Day (04–23)")
    fig2 = px.bar(
        hourly, x="order_hour_ist", y="orders", color="band",
        color_discrete_map={"Night (00–03)": PALETTE["danger"], "Day (04–23)": PALETTE["navy"]},
        labels={"order_hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders"},
    )
    style_plotly_fig(fig2, "Hourly Order Volume Distribution (IST)")
    st.plotly_chart(fig2, width="stretch")

city_tbl = df.groupby(["city", "day_part"], as_index=False).agg(
    orders=("order_id", "count"),
    gross_gmv=("gmv", "sum"),
    refunds=("refund_amount", "sum"),
    aov=("gmv", "mean"),
)
city_tbl["net_gmv"] = city_tbl["gross_gmv"] - city_tbl["refunds"]
city_tbl["refund_rate_pct"] = 100.0 * city_tbl["refunds"] / city_tbl["gross_gmv"]
st.subheader("City & Day-Part Sales Drill-Down")
st.dataframe(city_tbl, width="stretch", hide_index=True)
