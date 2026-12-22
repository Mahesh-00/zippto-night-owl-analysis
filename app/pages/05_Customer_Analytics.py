"""Page 5: Customer Analytics."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import REPORTS_DIR, apply_filters, inject_css, load_core_data, render_sidebar_filters
from app.components.ui import PALETTE, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Customer Analytics | Zippto Night Owl", page_icon="👥", layout="wide")
inject_css()

data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

render_page_header(
    "👥 Customer Behaviour & Repeat Analytics",
    "Night repeat-order distribution and daytime ordering comparison between Night and Day-Only customers.",
    badge="Retention & Cohorts",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

night_df = df[df["is_night_order"]]
n_custs = night_df["customer_id"].nunique()
n_repeat = int((night_df.groupby("customer_id")["order_id"].count() >= 2).sum()) if n_custs > 0 else 0
repeat_rate = (100.0 * n_repeat / n_custs) if n_custs > 0 else 0.0

c1, c2, c3 = st.columns(3)
with c1:
    render_kpi_card("Active Customers (Filtered)", f"{df['customer_id'].nunique():,}", "Unique ordering users", icon="👤")
with c2:
    render_kpi_card("Night Customers (≥1 Order)", f"{n_custs:,}", "Placed at least 1 night order", icon="🌙")
with c3:
    render_kpi_card("Night Repeat Rate", f"{repeat_rate:.2f}%", f"{n_repeat:,} repeat night customers", icon="🔁", tone="pos")

st.write("")
col1, col2 = st.columns(2)
with col1:
    rdist = pd.read_csv(REPORTS_DIR / "customer_night_repeat_dist.csv")
    fig = px.bar(
        rdist, x="bucket", y="customers", text_auto=True,
        color_discrete_sequence=[PALETTE["primary"]],
        labels={"bucket": "Night Order Frequency", "customers": "Customers"},
    )
    style_plotly_fig(fig, "Night Order Frequency Distribution")
    st.plotly_chart(fig, width="stretch")

with col2:
    seg = pd.read_csv(REPORTS_DIR / "customer_daytime_comparison.csv")
    fig2 = px.bar(
        seg, x="segment", y="avg_day_orders_per_customer", color="segment", text_auto=".2f",
        color_discrete_sequence=[PALETTE["navy"], PALETTE["primary"]],
        labels={"segment": "", "avg_day_orders_per_customer": "Avg Day Orders / Customer"},
    )
    style_plotly_fig(fig2, "Daytime Orders per Customer: Night vs Day-Only")
    fig2.update_layout(showlegend=False)
    st.plotly_chart(fig2, width="stretch")

st.markdown(
    """
    <div class="callout-box">
        <strong>Association vs Causation Note:</strong> Observed differences in daytime ordering between Night Customers
        (3.44 day orders/customer) and Day-Only Customers (3.97 day orders/customer) reflect self-selected customer
        behaviour rather than proven causation.
    </div>
    """,
    unsafe_allow_html=True,
)
st.dataframe(seg, width="stretch", hide_index=True)
