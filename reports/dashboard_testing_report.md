# Zippto Night Owl - Final Dashboard & Analytics Testing Report

**Execution Date**: 2026-12-22
**Test Suite**: `.venv\Scripts\python.exe -m pytest -v` (`9 passed in 17.58s`)

## Test Cases & Verification Results

| Test Case | Expected Result | Actual Result | Status | Corrections Made |
|---|---|---|---|---|
| **1. CFO Executive Memo PDF (`reports/cfo_memo.pdf`)** | 1-page PDF with 7 required sections, actual Phase 4–6 metrics, and selective-city recommendation | Generated cleanly via `src/report_generation.py`; downloadable on `11_Reports.py` | **PASS** | None |
| **2. Final Project Report PDF (`reports/final_report.pdf`)** | Multi-page PDF with cleaning audit, 12 Qs, unit economics, charts, forecast, and Phase 10 AI Judgment | Generated cleanly via `src/report_generation.py`; downloadable on `11_Reports.py` | **PASS** | None |
| **3. Strict MySQL Connection (No Silent SQLite Fallback)** | When `MYSQL_PASSWORD` is unset, app prompts securely in sidebar instead of silently switching to SQLite | Verified by `test_no_silent_sqlite_fallback`: sidebar displays MySQL password prompt, 0 exceptions | **PASS** | Added `URL.create()` escaping and sidebar password prompt in `app/components/data_loader.py` |
| **4. All 12 Streamlit Pages Render (`Home` + `01`–`11`)** | Zero runtime exceptions and non-empty rendered content across all 12 pages | Verified by `test_all_12_pages_render_and_pdfs_exist` via `AppTest` | **PASS** | Added explicit `Path(__file__).resolve()` in `tests/test_dashboard.py` |
| **5. Global Filters (City, Date Range, Week, Day/Night, Hour Band, Experiment Group)** | Filters update KPIs and charts while preserving zero-order store-night denominators | Verified by `test_global_filters_and_kpi_parity`: Hyderabad Night filter = `5,061` orders, `224` store-nights, CM/order = `−₹52.14` | **PASS** | Added explicit `st.sidebar.date_input` Date Range filter in `data_loader.py` |
| **6. Phase 4–6 Metric Parity** | All 12 answers, city CM, and experiment lift/denominators match validated outputs | Verified by `test_12_business_questions`, `test_unit_economics_outputs`, `test_experiment_denominators_and_results` | **PASS** | None |
| **7. 4-Week Demand Forecast Methodology** | Chronological split (Weeks 9–14 train, 15–16 test), no future leakage, MAE/RMSE/MAPE & 95% PI | Verified: 7-Day MA MAE `17.54`, Ridge MAE `22.59`, Weeks 17–20 forecast with 95% PI | **PASS** | Replaced sklearn Ridge with closed-form NumPy Ridge due to Windows DLL policy |
| **8. Ask the Data Verification** | Answers strictly from computed CSVs, no hallucinated metrics, handles unknown queries safely | Verified in `09_Ask_the_Data.py` against `business_questions_answer_table.csv` & `unit_economics_city.csv` | **PASS** | None |
| **9. Data Cleaning Invariants** | `325,642` unique orders (`316,981` delivered, `8,661` cancelled), `0` test orders, `₹3,374,553.45` refunds | Verified by `test_cleaned_orders_invariants`, `test_city_standardisation`, `test_ist_night_classification` | **PASS** | None |
