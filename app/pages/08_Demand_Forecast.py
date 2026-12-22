"""Page 8: 4-Week Night Demand Forecast."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import REPORTS_DIR, inject_css, load_core_data
from app.components.ui import PALETTE, render_brand_sidebar, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="Demand Forecast | Zippto Night Owl", page_icon="📈", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "📈 4-Week Night Demand Forecast (Weeks 17–20)",
    "Chronological train/test validation (Weeks 9–14 train, Weeks 15–16 test) with 95% prediction intervals.",
    badge="Predictive Forecasting",
)

metrics = pd.read_csv(REPORTS_DIR / "forecast_metrics.csv")
wk_sum = pd.read_csv(REPORTS_DIR / "forecast_weekly_summary.csv")

ridge_m = metrics[metrics["model"].str.contains("Ridge")].iloc[0]
base_m = metrics[metrics["model"].str.contains("Baseline")].iloc[0]
c1, c2, c3 = st.columns(3)
with c1:
    render_kpi_card("Validation MAE (Weeks 15–16)", f"{ridge_m['mae']:.2f} orders/day", f"7-Day MA Baseline: {base_m['mae']:.2f}", icon="📏")
with c2:
    render_kpi_card("Validation RMSE", f"{ridge_m['rmse']:.2f} orders/day", f"7-Day MA Baseline: {base_m['rmse']:.2f}", icon="📐")
with c3:
    render_kpi_card("Validation MAPE", f"{ridge_m['mape_pct']:.2f}%", "Ridge (Trend + Day-of-Week)", icon="🎯", tone="pos")

st.write("")
act = wk_sum[wk_sum["type"] == "Actual"]
fcst = wk_sum[wk_sum["type"] == "Forecast"]

fig = go.Figure()
fig.add_trace(go.Scatter(x=act["week_number"], y=act["night_orders"], mode="lines+markers", name="Actual (Weeks 9–16)", line=dict(color=PALETTE["primary"], width=3)))
fig.add_trace(go.Scatter(x=fcst["week_number"], y=fcst["night_orders"], mode="lines+markers", name="Forecast (Weeks 17–20)", line=dict(color=PALETTE["danger"], width=3, dash="dash")))
fig.add_trace(go.Scatter(
    x=pd.concat([fcst["week_number"], fcst["week_number"][::-1]]),
    y=pd.concat([fcst["ci_high"], fcst["ci_low"][::-1]]),
    fill="toself", fillcolor="rgba(225, 29, 72, 0.12)", line=dict(color="rgba(255,255,255,0)"),
    name="95% Prediction Interval",
))
style_plotly_fig(fig, "Weekly Night Orders: Actual vs 4-Week Forecast", height=400)
fig.update_xaxes(title_text="Week Number")
fig.update_yaxes(title_text="Night Delivered Orders")
st.plotly_chart(fig, width="stretch")

st.subheader("Chronological Model Comparison (Train: Weeks 9–14 | Test: Weeks 15–16)")
st.dataframe(metrics, width="stretch", hide_index=True)

st.subheader("Weekly Forecast Table (Weeks 17–20)")
st.dataframe(fcst, width="stretch", hide_index=True)
