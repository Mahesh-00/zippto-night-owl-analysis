"""Page 10: SQL & Methodology."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import BASE_DIR, inject_css, load_core_data
from app.components.ui import render_brand_sidebar, render_insight_card, render_page_header

st.set_page_config(page_title="SQL & Methodology | Zippto Night Owl", page_icon="📐", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "📐 SQL Queries & Analytical Methodology",
    "Official IST definitions, cost_sheet.json formulas, and reproducible MySQL 8 SQL scripts.",
    badge="Technical Documentation",
)

c1, c2 = st.columns(2)
with c1:
    render_insight_card(
        "Official Business Definitions",
        "• <b>Night Orders</b>: 00:00 to 03:59:59 IST (<code>order_hour_ist IN (0,1,2,3)</code>)<br/>"
        "• <b>Day Orders</b>: 04:00 to 23:59:59 IST<br/>"
        "• <b>Since Launch</b>: Placed on or after <code>2026-09-28 00:00:00 IST</code> (Weeks 9–16)<br/>"
        "• <b>Experiment Unit</b>: Customer (<code>customer_id</code>), never individual orders",
    )
with c2:
    render_insight_card(
        "Financial & Cost Formulas",
        "• <b>Net GMV</b>: <code>GMV - Refunded GMV</code> (no negative refund row double-counting)<br/>"
        "• <b>Net Revenue</b>: <code>0.22 * (GMV - Discount) + Delivery Fee</code><br/>"
        "• <b>Night Store Cost</b>: <code>₹2,300</code> × <code>896</code> store-nights (<code>₹2,060,800</code>)<br/>"
        "• <b>Hourly Rider Cost</b>: ₹58 (00–03), ₹42 (04–05, 22–23), ₹34 (06–21)",
    )

st.write("")
sql_files = [
    ("Business Questions (1–12)", BASE_DIR / "sql" / "05_business_questions.sql"),
    ("Unit Economics", BASE_DIR / "sql" / "06_unit_economics.sql"),
    ("A/B Experiment", BASE_DIR / "sql" / "07_experiment_analysis.sql"),
]
tabs = st.tabs([t[0] for t in sql_files])
for tab, (_, path) in zip(tabs, sql_files):
    with tab:
        if path.exists():
            st.code(path.read_text(encoding="utf-8"), language="sql")
