"""Page 1: Executive Overview."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import (
    apply_filters,
    compute_night_store_cost,
    inject_css,
    load_core_data,
    render_sidebar_filters,
)
from app.components.ui import PALETTE, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Executive Overview | Zippto Night Owl", page_icon="📊", layout="wide")
inject_css()

data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

render_page_header(
    "📊 Executive Overview",
    "Core business KPIs, Night vs Day profitability, city rankings, and weekly demand trajectory.",
    badge="Executive Summary",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

store_nights, night_store_cost = compute_night_store_cost(df, data["stores"], data["cost_sheet"], flt)
total_orders = len(df)
net_gmv = float(df["gmv"].sum() - df["refund_amount"].sum())
night_df = df[df["is_night_order"]]
day_df = df[~df["is_night_order"]]
night_share = 100.0 * len(night_df) / total_orders
night_aov = float(night_df["gmv"].mean()) if not night_df.empty else 0.0
day_aov = float(day_df["gmv"].mean()) if not day_df.empty else 0.0
total_cm = float(df["variable_cm_inr"].sum() - night_store_cost)
cm_per_order = total_cm / total_orders
on_time_pct = float(pd.Series(df["is_on_time"]).astype(bool).mean() * 100.0)
repeat_rate = (
    100.0 * (night_df.groupby("customer_id")["order_id"].count() >= 2).sum() / night_df["customer_id"].nunique()
    if not night_df.empty else 0.0
)

r1 = st.columns(4)
with r1[0]:
    render_kpi_card("Total Delivered Orders", f"{total_orders:,}", f"Night Share: {night_share:.2f}%", icon="📦")
with r1[1]:
    render_kpi_card("Net GMV", f"₹{net_gmv:,.0f}", f"Refunds: ₹{df['refund_amount'].sum():,.0f}", icon="💰", tone="pos")
with r1[2]:
    render_kpi_card("Night / Day AOV", f"₹{night_aov:,.0f} / ₹{day_aov:,.0f}", "Gross GMV per delivered order", icon="🛒")
with r1[3]:
    render_kpi_card(
        "Contribution Margin",
        f"₹{total_cm:,.0f}",
        f"₹{cm_per_order:,.2f} / order",
        icon="📊",
        tone="pos" if cm_per_order >= 0 else "neg",
    )

st.write("")
r2 = st.columns(4)
with r2[0]:
    render_kpi_card("Night Repeat Rate", f"{repeat_rate:.2f}%", "≥2 night orders / ≥1 night order", icon="🔁", tone="pos")
with r2[1]:
    render_kpi_card("On-Time Delivery %", f"{on_time_pct:.2f}%", "Delivered ≤ promised minutes", icon="⏱️", tone="pos")
with r2[2]:
    render_kpi_card("Night Store-Nights", f"{store_nights:,}", f"Fixed store cost: ₹{night_store_cost:,.0f}", icon="🏪")
with r2[3]:
    refund_rate = 100.0 * df["refund_amount"].sum() / df["gmv"].sum()
    render_kpi_card("Refund Rate", f"{refund_rate:.2f}%", "Refunded GMV / Gross GMV", icon="↩️", tone="neg" if refund_rate > 2.5 else "neu")

st.write("")
c1, c2 = st.columns(2)
with c1:
    dp_summary = df.groupby("day_part", as_index=False).agg(orders=("order_id", "count"), var_cm=("variable_cm_inr", "sum"))
    dp_summary["store_cost"] = dp_summary["day_part"].map({"Night": night_store_cost, "Day": 0.0}).fillna(0.0)
    dp_summary["cm_per_order"] = (dp_summary["var_cm"] - dp_summary["store_cost"]) / dp_summary["orders"]
    fig = px.bar(
        dp_summary, x="day_part", y="cm_per_order", color="day_part", text_auto=".2f",
        color_discrete_map={"Night": PALETTE["danger"], "Day": PALETTE["primary"]},
        labels={"day_part": "", "cm_per_order": "CM / Order (₹)"},
    )
    style_plotly_fig(fig, "Contribution Margin per Order: Night vs Day (₹)")
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch")

with c2:
    city_perf = df.groupby("city", as_index=False).agg(gross_gmv=("gmv", "sum"), refunds=("refund_amount", "sum"))
    city_perf["net_gmv"] = city_perf["gross_gmv"] - city_perf["refunds"]
    city_perf = city_perf.sort_values("net_gmv", ascending=False)
    fig2 = px.bar(
        city_perf, x="city", y="net_gmv", text_auto=",.0f",
        color_discrete_sequence=[PALETTE["navy"]],
        labels={"city": "", "net_gmv": "Net GMV (₹)"},
    )
    style_plotly_fig(fig2, "Net GMV by City (₹)")
    st.plotly_chart(fig2, width="stretch")

wk_trend = df.groupby(["week_number", "day_part"], as_index=False).agg(orders=("order_id", "count"))
fig3 = px.line(
    wk_trend, x="week_number", y="orders", color="day_part", markers=True,
    color_discrete_map={"Night": PALETTE["danger"], "Day": PALETTE["primary"]},
    labels={"week_number": "Week Number", "orders": "Delivered Orders"},
)
style_plotly_fig(fig3, "Weekly Delivered Order Trend (Night vs Day)", height=340)
st.plotly_chart(fig3, width="stretch")

st.markdown(
    """
    <div class="callout-box">
        <strong>Executive Takeaway:</strong> Night delivery generates strong repeat engagement (85.72% repeat rate)
        and faster SLAs (80.31% on-time vs 66.58% day), but loses −₹21.52/order overall because Hyderabad (−₹52.14)
        and Gurugram (−₹50.65) operate at less than half the 47.22 orders/store-night break-even density.
    </div>
    """,
    unsafe_allow_html=True,
)
