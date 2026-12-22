"""Page 9: Ask the Data — Natural Language Analytics Assistant."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.components.data_loader import inject_css, load_core_data
from app.components.ui import (
    render_brand_sidebar,
    render_insight_card,
    render_kpi_card,
    render_page_header,
    style_plotly_fig,
)
from src.ask_data_engine import answer_question

st.set_page_config(page_title="Ask the Data | Zippto Night Owl", page_icon="💬", layout="wide")
inject_css()

data = load_core_data()
render_brand_sidebar(data["active_source"])

render_page_header(
    "💬 Ask the Data — Natural Language Analytics Assistant",
    "Ask business questions in plain English. Powered by intent detection, follow-up context, and validated metrics.",
    badge="NL Analytics Assistant",
)

SUGGESTIONS = {
    "Sales": [
        "Which city generated the highest net revenue?",
        "Compare night and day sales.",
        "What is the average order value in Bengaluru?",
    ],
    "Unit Economics": [
        "Are night operations profitable?",
        "Which city has the worst night profitability?",
        "Compare Hyderabad and Bengaluru night profitability.",
    ],
    "Customers": [
        "How many customers ordered at night?",
        "What is our customer repeat rate?",
    ],
    "Delivery": [
        "How many orders were delivered late?",
        "Which hour has the highest order volume?",
        "What is the refund percentage?",
    ],
    "Experiment Analysis": [
        "Does free delivery improve order frequency?",
        "Is free delivery profitable?",
    ],
    "City Performance": [
        "Which city has the highest net GMV?",
        "What about Bengaluru?",
    ],
}

# Initialize session state cleanly
if "ask_context" not in st.session_state:
    st.session_state["ask_context"] = None
if "nl_query_input" not in st.session_state:
    st.session_state["nl_query_input"] = "Are night operations profitable?"
if "ask_pending_query" not in st.session_state:
    st.session_state["ask_pending_query"] = "Are night operations profitable?"
if "ask_last_result" not in st.session_state:
    st.session_state["ask_last_result"] = None


def _select_suggestion(q_text: str) -> None:
    """Populate the input widget and trigger immediate submission."""
    st.session_state["nl_query_input"] = q_text
    st.session_state["ask_pending_query"] = q_text


def _submit_from_input() -> None:
    """Queue the current text_input value for execution."""
    q_val = st.session_state.get("nl_query_input", "").strip()
    if q_val:
        st.session_state["ask_pending_query"] = q_val


def _reset_context() -> None:
    """Clear follow-up context, input, and displayed answer."""
    st.session_state["ask_context"] = None
    st.session_state["nl_query_input"] = ""
    st.session_state["ask_pending_query"] = None
    st.session_state["ask_last_result"] = None


st.markdown("#### 💡 Suggested Questions by Topic")
tabs = st.tabs(list(SUGGESTIONS.keys()))
for tab, (cat, qs) in zip(tabs, SUGGESTIONS.items()):
    with tab:
        cols = st.columns(len(qs))
        for idx, q_text in enumerate(qs):
            with cols[idx]:
                st.button(
                    q_text,
                    key=f"sug_{cat}_{idx}",
                    width="stretch",
                    on_click=_select_suggestion,
                    args=(q_text,),
                )

st.write("")
with st.form("ask_question_form", clear_on_submit=False):
    q_col, ask_col, clr_col = st.columns([5, 1, 1.2])
    with q_col:
        st.text_input(
            "Ask a question in plain English (supports follow-ups like 'What about Bengaluru?'):",
            key="nl_query_input",
            placeholder="e.g., Which city generated the highest night revenue?",
        )
    with ask_col:
        st.write("")
        st.write("")
        submitted = st.form_submit_button("Ask", type="primary", width="stretch")
    with clr_col:
        st.write("")
        st.write("")
        st.form_submit_button("Reset Context", width="stretch", on_click=_reset_context)

if submitted:
    _submit_from_input()

# Central question-processing execution (runs only when a query is pending)
pending = st.session_state.get("ask_pending_query")
if pending:
    st.session_state["ask_pending_query"] = None
    try:
        with st.spinner(f"Analyzing: '{pending}'..."):
            result = answer_question(pending, data, context=st.session_state["ask_context"])
        st.session_state["ask_last_result"] = result
        if result["supported"]:
            st.session_state["ask_context"] = result["parsed"]
    except Exception as exc:
        st.session_state["ask_last_result"] = None
        st.error(f"Query execution failed: {exc}")

# Render latest answer only (never stale previous answer)
res = st.session_state.get("ask_last_result")
if res is not None:
    p = res["parsed"]
    ctx_tag = " (Follow-up Context Applied)" if p.is_followup else ""
    st.caption(f"**Answered Question:** *{p.raw_query}*")
    render_insight_card(f"{res['title']}{ctx_tag}", res["direct_answer"])

    if res.get("metadata"):
        m = res["metadata"]
        st.caption(
            f"**Metric:** `{m['metric_name']}` | **Date Range:** `{m['date_range']}` | "
            f"**Status:** `{m['order_status']}` | **Time Period:** `{m['time_period']}` | "
            f"**Cities:** `{m['city_filter']}`"
        )

    if res["kpis"]:
        st.write("")
        kcols = st.columns(len(res["kpis"]))
        for col, (lbl, val, dlt) in zip(kcols, res["kpis"]):
            with col:
                render_kpi_card(lbl, val, dlt, icon="📊")

    st.write("")
    if res["fig"] is not None and res["table"] is not None:
        c1, c2 = st.columns([1.15, 1])
        with c1:
            style_plotly_fig(res["fig"], res["title"], height=360)
            st.plotly_chart(res["fig"], width="stretch")
        with c2:
            st.dataframe(res["table"], width="stretch", hide_index=True)
    elif res["table"] is not None:
        st.dataframe(res["table"], width="stretch", hide_index=True)

    st.markdown(
        f"""
        <div class="callout-box">
            <strong>Business Interpretation:</strong> {res['interpretation']}<br/>
            <strong>Metric Definition:</strong> {res['definition']}
        </div>
        """,
        unsafe_allow_html=True,
    )

    if res["sql_used"]:
        with st.expander("🔍 SQL Methodology & Detected Intent"):
            st.json({
                "detected_intents": p.intents,
                "cities": p.cities,
                "day_part": p.day_part,
                "period": p.period,
                "is_comparison": p.is_comparison,
                "is_followup": p.is_followup,
            })
            st.code(res["sql_used"], language="sql")

    if not res["supported"]:
        st.info("Try clicking one of the suggested questions above (Sales, Unit Economics, Customers, Delivery, Experiment Analysis, or City Performance).")
