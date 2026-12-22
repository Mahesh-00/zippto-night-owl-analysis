"""Page 4: Unit Economics."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import (
    REPORTS_DIR,
    apply_filters,
    compute_night_store_cost,
    inject_css,
    load_core_data,
    render_sidebar_filters,
)
from app.components.ui import PALETTE, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Unit Economics | Zippto Night Owl", page_icon="💸", layout="wide")
inject_css()

data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

render_page_header(
    "💸 Unit Economics & Profitability",
    "Complete revenue-to-contribution-margin waterfall, 896 night store-nights, and break-even sensitivity.",
    badge="Financial Model",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

store_nights, night_store_cost = compute_night_store_cost(df, data["stores"], data["cost_sheet"], flt)
net_rev = float(df["net_revenue_inr"].sum())
rider_c = float(df["rider_cost_per_order"].sum())
pkg_c = float(df["packaging_cost_inr"].sum())
cm_total = net_rev - rider_c - pkg_c - night_store_cost
cm_per_ord = cm_total / len(df)

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Net Revenue", f"₹{net_rev:,.0f}", "22%*(GMV-Disc) + Delivery Fee", icon="📈", tone="pos")
with c2:
    render_kpi_card("Direct Variable Costs", f"₹{rider_c + pkg_c:,.0f}", f"Rider ₹{rider_c:,.0f} + Pkg ₹{pkg_c:,.0f}", icon="🛵")
with c3:
    render_kpi_card("Night Store Cost", f"₹{night_store_cost:,.0f}", f"{store_nights:,} store-nights × ₹2,300", icon="🏪")
with c4:
    render_kpi_card(
        "Contribution Margin",
        f"₹{cm_total:,.0f}",
        f"₹{cm_per_ord:,.2f} / order",
        icon="💸",
        tone="pos" if cm_per_ord >= 0 else "neg",
    )

st.write("")
col1, col2 = st.columns(2)
with col1:
    fig_wf = go.Figure(go.Waterfall(
        orientation="v",
        measure=["absolute", "relative", "relative", "relative", "total"],
        x=["Net Revenue", "Rider Cost", "Packaging Cost", "Night Store Cost", "Contribution Margin"],
        y=[net_rev, -rider_c, -pkg_c, -night_store_cost, cm_total],
        text=[f"₹{v:,.0f}" for v in [net_rev, -rider_c, -pkg_c, -night_store_cost, cm_total]],
        textposition="outside",
        increasing=dict(marker=dict(color=PALETTE["primary"])),
        decreasing=dict(marker=dict(color=PALETTE["danger"])),
        totals=dict(marker=dict(color=PALETTE["navy"])),
    ))
    style_plotly_fig(fig_wf, "Filtered Unit Economics Waterfall (₹)")
    st.plotly_chart(fig_wf, width="stretch")

with col2:
    city_ue = pd.read_csv(REPORTS_DIR / "unit_economics_city.csv").sort_values("cm_per_order_inr")
    city_ue["status_color"] = city_ue["cm_per_order_inr"].apply(lambda v: "Negative" if v < 0 else "Positive")
    fig_city = px.bar(
        city_ue, x="cm_per_order_inr", y="city", orientation="h", text_auto=".2f",
        color="status_color",
        color_discrete_map={"Negative": PALETTE["danger"], "Positive": PALETTE["primary"]},
        labels={"cm_per_order_inr": "CM / Night Order (₹)", "city": ""},
    )
    style_plotly_fig(fig_city, "Night CM per Order by City (Validated All-Launch)")
    fig_city.update_layout(showlegend=False)
    st.plotly_chart(fig_city, width="stretch")

st.subheader("Validated Drill-Down Tables (Since Launch)")
t1, t2, t3, t4 = st.tabs(["By City (Night)", "By Hour (00–03 IST)", "By Week", "Sensitivity Scenarios"])
with t1:
    st.dataframe(pd.read_csv(REPORTS_DIR / "unit_economics_city.csv"), width="stretch", hide_index=True)
with t2:
    st.dataframe(pd.read_csv(REPORTS_DIR / "unit_economics_hour.csv"), width="stretch", hide_index=True)
with t3:
    st.dataframe(pd.read_csv(REPORTS_DIR / "unit_economics_week.csv"), width="stretch", hide_index=True)
with t4:
    st.dataframe(pd.read_csv(REPORTS_DIR / "unit_economics_sensitivity.csv"), width="stretch", hide_index=True)
