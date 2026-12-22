# Ask the Data — Functionality & State Bug Fix Report

## 1. Root Cause Identified
In `app/pages/09_Ask_the_Data.py`, `st.text_input(..., value=st.session_state["ask_query"], key="nl_query_input")` used a separate session-state key (`ask_query`) from the widget key (`nl_query_input`). Once Streamlit renders a widget with `key="nl_query_input"`, it ignores `value=...` on subsequent reruns and reads only `st.session_state["nl_query_input"]`. As a result, clicking any suggested question button updated `ask_query` but left `nl_query_input` stuck on the initial default (`"Are night operations profitable?"`), causing every click to re-run Night Contribution Margin Analysis.

## 2. Fixes Implemented
1. **Unified Widget State & Callbacks (`app/pages/09_Ask_the_Data.py`)**:
   - Used `on_click=_select_suggestion` callbacks on all 14 suggested question buttons across all 6 topic tabs (`Sales`, `Unit Economics`, `Customers`, `Delivery`, `Experiment Analysis`, `City Performance`) to update `nl_query_input` and `ask_pending_query` immediately.
   - Added a `st.form("ask_question_form")` with an explicit primary **`Ask`** button (plus Enter-key submission) and **`Reset Context`** button.
   - Centralised execution into `ask_pending_query` → `answer_question(...)` with `st.spinner(...)`, error handling (`try/except` + `st.error`), and replacement of `ask_last_result` so stale answers are never shown.
2. **Enhanced Follow-Up Context (`src/ask_data_engine.py`)**:
   - Added support for `"Compare it with <city>"`, `"What about <city/daytime>?"`, `"How about <city>?"`, and `"And <city>?"` while carrying over prior intents and clearing cleanly on `Reset Context`.

## 3. Verified Test Coverage (`tests/test_ask_data.py`)
- **32 Natural Language & Accuracy Test Cases**: Passed (`100%`) covering all 6 topic categories, Net Revenue vs Net GMV separation, follow-up context, and out-of-scope handling.
- **End-to-End Streamlit UI Test (`test_ask_data_ui_clicks_form_and_followups`)**: Verified suggested button clicks update `nl_query_input` and replace the displayed answer, `Ask` form submission works, follow-up context (`What about Bengaluru?`, `Compare it with Mumbai.`) applies, and `Reset Context` clears state.
- **Full Project Suite (`pytest -v`)**: **11/11** test functions passed with **0** unresolved issues.
