"""Page 11: Downloadable Reports & Deliverables."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import REPORTS_DIR, inject_css, load_core_data
from app.components.ui import render_brand_sidebar, render_insight_card, render_page_header

st.set_page_config(page_title="Reports | Zippto Night Owl", page_icon="📄", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "📄 Reports & Deliverables",
    "Download executive PDFs, analytical CSVs, and audit documentation.",
    badge="Export Center",
)

report_files = [
    ("CFO Executive Memo (PDF)", "One-page strategic recommendation for the CFO.", REPORTS_DIR / "cfo_memo.pdf", "application/pdf"),
    ("Final Project Report (PDF)", "Complete multi-page analytics report & AI judgment.", REPORTS_DIR / "final_report.pdf", "application/pdf"),
    ("Business Questions Answer Table (CSV)", "All 12 official business question results.", REPORTS_DIR / "business_questions_answer_table.csv", "text/csv"),
    ("Unit Economics by City (CSV)", "City-level night revenue, cost & contribution margin.", REPORTS_DIR / "unit_economics_city.csv", "text/csv"),
    ("A/B Experiment Summary (CSV)", "Treatment vs control lift, 95% CIs & p-values.", REPORTS_DIR / "experiment_summary.csv", "text/csv"),
    ("Data Cleaning Summary (CSV)", "Step-by-step row reconciliation log.", REPORTS_DIR / "cleaning_summary.csv", "text/csv"),
    ("Data Cleaning Report (Markdown)", "Detailed Phase 2 data quality audit.", REPORTS_DIR / "data_cleaning_report.md", "text/markdown"),
]

for label, desc, path, mime in report_files:
    col1, col2 = st.columns([4, 1])
    with col1:
        render_insight_card(label, f"{desc} (<code>{path.name}</code>)")
    with col2:
        st.write("")
        if path.exists():
            st.download_button(
                label="⬇ Download",
                data=path.read_bytes(),
                file_name=path.name,
                mime=mime,
                key=f"dl_{path.name}",
                width="stretch",
            )
        else:
            st.caption("Pending generation")
    st.write("")
