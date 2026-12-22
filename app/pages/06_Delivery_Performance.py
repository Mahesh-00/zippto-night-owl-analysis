"""Page 6: Delivery Performance."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import apply_filters, inject_css, load_core_data, render_sidebar_filters
from app.components.ui import PALETTE, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Delivery Performance | Zippto Night Owl", page_icon="🛵", layout="wide")
inject_css()

data = load_core_data()
flt = render_sidebar_filters(data, default_since_launch=True)
df = apply_filters(data["orders"], flt, delivered_only=True)

render_page_header(
    "🛵 Delivery Performance & SLA Analysis",
    "On-time delivery percentage, actual vs promised minutes, and hourly SLA stability.",
    badge="Operations & SLA",
)

if df.empty:
    st.warning("No orders match the current filter selection.")
    st.stop()

df["on_time_flag"] = pd.Series(df["is_on_time"]).astype(bool)
on_time_pct = float(df["on_time_flag"].mean() * 100.0)
avg_deliv = float(df["delivered_minutes"].mean())
avg_prom = float(df["promised_minutes"].mean())
sla_buf = avg_prom - avg_deliv

c1, c2, c3 = st.columns(3)
with c1:
    render_kpi_card("On-Time Delivery %", f"{on_time_pct:.2f}%", "Delivered ≤ promised mins", icon="⏱️", tone="pos")
with c2:
    render_kpi_card("Avg Delivered Time", f"{avg_deliv:.2f} min", f"Avg Promised: {avg_prom:.2f} min", icon="🛵")
with c3:
    render_kpi_card("SLA Buffer", f"{sla_buf:+.2f} min", "Promised minus actual", icon="⚡", tone="pos" if sla_buf >= 0 else "neg")

st.write("")
col1, col2 = st.columns(2)
with col1:
    city_sla = df.groupby(["city", "day_part"], as_index=False).agg(
        on_time_pct=("on_time_flag", lambda s: float(s.mean() * 100.0)),
        avg_delivered_min=("delivered_minutes", "mean"),
    )
    fig = px.bar(
        city_sla, x="city", y="on_time_pct", color="day_part", barmode="group", text_auto=".1f",
        color_discrete_map={"Night": PALETTE["primary"], "Day": PALETTE["amber"]},
        labels={"city": "", "on_time_pct": "On-Time %"},
    )
    style_plotly_fig(fig, "On-Time Delivery % by City (Night vs Day)")
    st.plotly_chart(fig, width="stretch")

with col2:
    hr_sla = df.groupby("order_hour_ist", as_index=False).agg(
        on_time_pct=("on_time_flag", lambda s: float(s.mean() * 100.0)),
    )
    fig2 = px.line(
        hr_sla, x="order_hour_ist", y="on_time_pct", markers=True,
        color_discrete_sequence=[PALETTE["primary"]],
        labels={"order_hour_ist": "Hour of Day (IST)", "on_time_pct": "On-Time %"},
    )
    style_plotly_fig(fig2, "On-Time Delivery % by Hour (IST)")
    st.plotly_chart(fig2, width="stretch")

st.dataframe(city_sla, width="stretch", hide_index=True)
