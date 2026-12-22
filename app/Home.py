"""
Zippto Night Owl — Main Landing Page & Interactive BI Portal.
Tagline: "Decoding Midnight Demand. Measuring Business Impact."
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import (
    apply_filters,
    compute_night_store_cost,
    inject_css,
    load_core_data,
    render_sidebar_filters,
)
from app.components.ui import render_insight_card, render_kpi_card

st.set_page_config(
    page_title="Zippto Night Owl | Enterprise BI",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()
data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

st.markdown(
    """
    <div class="hero-saas">
        <div class="saas-header-badge">India AI Open • Enterprise BI Platform</div>
        <div class="hero-saas-title">🦉 ZIPTTO NIGHT OWL</div>
        <div class="hero-saas-sub">Decoding Midnight Demand. Measuring Business Impact.</div>
        <p class="hero-saas-desc">
            Decision-grade analytics across <strong>16 weeks</strong> of 10-minute grocery delivery in
            <strong>Bengaluru, Mumbai, Gurugram, and Hyderabad</strong> — evaluating 00:00–04:00 IST operations,
            store-night unit economics, and the 42,000-user Free-Delivery A/B experiment.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

if df.empty:
    st.warning("No delivered orders match the selected filters. Adjust your sidebar filters.")
    st.stop()

store_nights, night_store_cost = compute_night_store_cost(df, data["stores"], data["cost_sheet"], flt)
total_orders = len(df)
net_gmv = float(df["gmv"].sum() - df["refund_amount"].sum())
aov = float(df["gmv"].mean())
on_time_pct = float(pd.Series(df["is_on_time"]).astype(bool).mean() * 100.0)
total_cm = float(df["variable_cm_inr"].sum() - night_store_cost)
cm_per_order = total_cm / total_orders

night_df = df[df["is_night_order"]]
night_share = 100.0 * len(night_df) / total_orders
repeat_rate = (
    100.0 * (night_df.groupby("customer_id")["order_id"].count() >= 2).sum() / night_df["customer_id"].nunique()
    if not night_df.empty else 0.0
)

c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    render_kpi_card("Delivered Orders", f"{total_orders:,}", f"Night share: {night_share:.2f}%", icon="📦", tone="neu")
with c2:
    render_kpi_card("Net GMV", f"₹{net_gmv/1e6:,.2f}M", f"Gross: ₹{df['gmv'].sum()/1e6:,.2f}M", icon="💰", tone="pos")
with c3:
    render_kpi_card("Average Order Value", f"₹{aov:,.2f}", "Mean Gross GMV / order", icon="🛒", tone="neu")
with c4:
    render_kpi_card(
        "CM / Order",
        f"₹{cm_per_order:,.2f}",
        f"{store_nights:,} store-nights",
        icon="📊",
        tone="pos" if cm_per_order >= 0 else "neg",
    )
with c5:
    render_kpi_card("Night Repeat Rate", f"{repeat_rate:.2f}%", "≥2 night orders", icon="🔁", tone="pos")
with c6:
    render_kpi_card("On-Time Delivery", f"{on_time_pct:.2f}%", "Delivered ≤ promised", icon="⏱️", tone="pos")

st.write("")
st.subheader("Executive Business Insights")
i1, i2, i3 = st.columns(3)
with i1:
    render_insight_card(
        "1. Store Density Drives Night Losses",
        "Variable margin is positive (+₹48.71/order) in every city, but fixed night store costs (₹2,300/night) "
        "require 47.22 orders/store-night to break even. Hyderabad (22.59) and Gurugram (23.39) drive 83.8% of losses.",
    )
with i2:
    render_insight_card(
        "2. Free Delivery Fades to Zero by Week 16",
        "Free delivery lifted night orders/user by +14.86% (p=1.66e-10), but cut variable CM/order by −39.89% "
        "(₹61.99 → ₹37.26), while weekly lift decayed from +36.57% in Week 9 to −0.03% in Week 16.",
    )
with i3:
    render_insight_card(
        "3. Strategic Recommendation",
        "Continue night delivery selectively in Bengaluru & Mumbai, pause or consolidate Hyderabad & Gurugram, "
        "and replace blanket free delivery with targeted minimum-order thresholds.",
    )

st.write("")
st.subheader("Platform Navigation")
col_a, col_b = st.columns(2)
with col_a:
    render_insight_card(
        "Core Analytics & Operations",
        "• <b>01 Executive Overview</b> — Night vs Day KPIs & city rankings<br/>"
        "• <b>02 Data Quality</b> — 340,249 → 325,642 cleaning audit<br/>"
        "• <b>03 Sales Analytics</b> — GMV, Net GMV, AOV & hourly demand<br/>"
        "• <b>04 Unit Economics</b> — P&L waterfall, store-nights & sensitivity<br/>"
        "• <b>05 Customer Analytics</b> — Repeat rate & daytime comparison<br/>"
        "• <b>06 Delivery Performance</b> — On-time SLA by city & hour",
    )
with col_b:
    render_insight_card(
        "Experimentation, Forecasting & Deliverables",
        "• <b>07 A/B Testing</b> — 42,000-user experiment, 95% CIs & novelty<br/>"
        "• <b>08 Demand Forecast</b> — Chronological validation & 4-week outlook<br/>"
        "• <b>09 Ask the Data</b> — Deterministic, verified Q&A assistant<br/>"
        "• <b>10 SQL & Methodology</b> — Official IST definitions & MySQL 8 SQL<br/>"
        "• <b>11 Reports</b> — CFO Executive Memo PDF & Final Report PDF",
    )
