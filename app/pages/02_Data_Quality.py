"""Page 2: Data Quality & Cleaning Audit."""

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

st.set_page_config(page_title="Data Quality | Zippto Night Owl", page_icon="🧹", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "🧹 Data Quality & Cleaning Audit",
    "Full reconciliation from 340,249 raw order rows to 325,642 unique cleaned orders (316,981 delivered).",
    badge="Data Governance",
)

csum = pd.read_csv(REPORTS_DIR / "cleaning_summary.csv")
inv = pd.read_csv(REPORTS_DIR / "dataset_inventory.csv")

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Raw Order Rows", "340,249", "orders.csv", icon="📥")
with c2:
    render_kpi_card("Duplicates Removed", "3,702", "1,133 exact + 2,569 non-exact", icon="🧹", tone="pos")
with c3:
    render_kpi_card("UTC Rows Converted", "102,224", "legacy_pos ('Z') → IST", icon="🕒")
with c4:
    render_kpi_card("Cleaned Delivered", "316,981", "8,661 cancelled; 10,005 refunds linked", icon="✅", tone="pos")

st.write("")
fig = px.funnel(
    x=[340249, 339116, 336547, 335647, 325642, 316981],
    y=[
        "Raw orders.csv",
        "After Exact Deduplication",
        "After Non-Exact Deduplication",
        "After Test Order Exclusion",
        "After Refund Separation (Base Orders)",
        "Delivered Orders",
    ],
    color_discrete_sequence=[PALETTE["primary"]],
)
style_plotly_fig(fig, "Data Cleaning Record Funnel", height=360)
st.plotly_chart(fig, width="stretch")

st.subheader("Step-by-Step Cleaning Log")
st.dataframe(csum, width="stretch", hide_index=True)

st.subheader("Raw Dataset Inventory")
st.dataframe(inv, width="stretch", hide_index=True)
