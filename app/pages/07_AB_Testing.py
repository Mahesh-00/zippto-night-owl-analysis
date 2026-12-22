"""Page 7: A/B Testing & Experimentation."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import REPORTS_DIR, inject_css, load_core_data
from app.components.ui import PALETTE, render_brand_sidebar, render_kpi_card, render_page_header, style_plotly_fig

st.set_page_config(page_title="A/B Testing | Zippto Night Owl", page_icon="🧪", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "🧪 Free-Delivery A/B Experiment Analysis",
    "Customer-level randomisation (21,098 free_delivery vs 20,902 control = 42,000 assigned users).",
    badge="Causal Experimentation",
)

summary = pd.read_csv(REPORTS_DIR / "experiment_summary.csv")
wk = pd.read_csv(REPORTS_DIR / "experiment_weekly_trends.csv")
bal = pd.read_csv(REPORTS_DIR / "experiment_balance.csv")

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Night Orders / User Lift", "+14.86%", "0.7467 vs 0.6501 (p=1.66e-10)", icon="🚀", tone="pos")
with c2:
    render_kpi_card("Night Conversion Lift", "+1.67% (NS)", "21.53% vs 21.18% (p=0.377)", icon="🎯", tone="neu")
with c3:
    render_kpi_card("Night Var CM / Order", "−39.89%", "₹37.26 vs ₹61.99 (p<1e-16)", icon="📉", tone="neg")
with c4:
    render_kpi_card("Week 16 Novelty Lift", "−0.03%", "Decayed from +36.57% in Wk 9", icon="⏳", tone="neg")

st.write("")
col1, col2 = st.columns(2)
with col1:
    fig_wk = px.line(
        wk, x="week_number", y="night_orders_per_user", color="experiment_group", markers=True,
        color_discrete_map={"free_delivery": PALETTE["primary"], "control": PALETTE["navy"]},
        labels={"week_number": "Week Number", "night_orders_per_user": "Night Orders / Assigned User"},
    )
    style_plotly_fig(fig_wk, "Weekly Night Orders per Assigned User (Weeks 9–16)")
    st.plotly_chart(fig_wk, width="stretch")

with col2:
    wk_piv = wk.pivot(index="week_number", columns="experiment_group", values="night_orders_per_user").reset_index()
    wk_piv["lift_pct"] = 100.0 * (wk_piv["free_delivery"] - wk_piv["control"]) / wk_piv["control"]
    wk_piv["tone"] = wk_piv["lift_pct"].apply(lambda v: "Positive" if v >= 0 else "Negative")
    fig_lift = px.bar(
        wk_piv, x="week_number", y="lift_pct", text_auto=".1f", color="tone",
        color_discrete_map={"Positive": PALETTE["primary"], "Negative": PALETTE["danger"]},
        labels={"week_number": "Week Number", "lift_pct": "Relative Lift (%)"},
    )
    style_plotly_fig(fig_lift, "Weekly Relative Lift (%) — Novelty Decay to Zero by Week 16")
    fig_lift.update_layout(showlegend=False)
    st.plotly_chart(fig_lift, width="stretch")

st.markdown(
    """
    <div class="callout-box">
        <strong>Statistical vs Business Significance:</strong> Free delivery lifted night order frequency by +14.86%
        (p = 1.66e-10) without cannibalising daytime orders (+3.17% total orders/user). However, waiving the ₹25 delivery fee
        cut variable margin per night order by −39.89%, and the volume lift decayed completely to −0.03% by Week 16.
    </div>
    """,
    unsafe_allow_html=True,
)

st.subheader("Full Statistical Summary (95% CIs & p-values)")
st.dataframe(summary, width="stretch", hide_index=True)

st.subheader("Baseline Randomisation Balance (Pre-Launch Weeks 1–8)")
st.dataframe(bal, width="stretch", hide_index=True)
