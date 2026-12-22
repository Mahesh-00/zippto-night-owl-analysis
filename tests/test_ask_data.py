"""32+ Natural Language test cases for Ask the Data (src/ask_data_engine.py)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pytest

from app.components.data_loader import _load_from_cloud_csv
from src.ask_data_engine import answer_question


@pytest.fixture(scope="module")
def core_data() -> dict:
    raw = _load_from_cloud_csv()
    orders = raw["orders"].copy()
    orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
    orders["order_date_ist"] = pd.to_datetime(orders["order_date_ist"]).dt.date
    for b in ["is_refunded", "is_night_order", "is_since_launch"]:
        orders[b] = orders[b].astype(bool)
    raw["stores"]["night_enabled"] = raw["stores"]["night_enabled"].astype(bool)
    orders = orders.merge(raw["rider_cost"], on="order_hour_ist", how="left")
    orders = orders.merge(raw["exp"][["customer_id", "experiment_group"]], on="customer_id", how="left")
    orders["net_revenue_inr"] = 0.22 * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["packaging_cost_inr"] = 7.0
    orders["variable_cm_inr"] = orders["net_revenue_inr"] - orders["rider_cost_per_order"] - 7.0
    raw["orders"] = orders
    return raw


TEST_CASES = [
    ("Which city generated the highest net revenue?", True, "net_revenue", "7,908,524.64"),
    ("highest revenue generated night", True, "net_revenue", "1,151,934.28"),
    ("highest net gmv at night", True, "net_gmv", "4,672,821.09"),
    ("Which city has the worst night profitability?", True, "profitability_margin", "Hyderabad"),
    ("Are night operations profitable?", True, "profitability_margin", "-21.52"),
    ("Compare night and day sales.", True, "net_gmv", "Night"),
    ("How many customers ordered at night?", True, "repeat_customers", "8,968"),
    ("What is our customer repeat rate?", True, "repeat_customers", "85.72%"),
    ("Which hour has the highest order volume?", True, "hourly_volume", "orders"),
    ("What is the refund percentage?", True, "refunds", "%"),
    ("Does free delivery improve order frequency?", True, "experiment", "+14.86%"),
    ("Is free delivery profitable?", True, "experiment", "-39.89%"),
    ("How many orders were delivered late?", True, "delivery_sla", "late orders"),
    ("What is the average order value in Bengaluru?", True, "aov", "Bengaluru"),
    ("Compare Hyderabad and Bengaluru night profitability.", True, "profitability_margin", "Bengaluru"),
    ("How is Mumbai performing at midnight?", True, "profitability_margin", "Mumbai"),
    ("What is the contribution margin in Gurugram at night?", True, "profitability_margin", "Gurugram"),
    ("Show me night vs day AOV.", True, "aov", "475.08"),
    ("What is the on-time delivery rate at night?", True, "delivery_sla", "80.31%"),
    ("How many delivered orders across all 16 weeks?", True, "total_orders", "316,981"),
    ("What share of orders are placed at night?", True, "night_share", "16.89%"),
    ("What is the refund rate for night orders?", True, "refunds", "2.72%"),
    ("How many duplicate rows were removed during cleaning?", True, "data_quality", "3,702"),
    ("How many raw rows had UTC timestamps?", True, "data_quality", "102,224"),
    ("What is the 4-week demand forecast?", True, "forecast", "Weeks 17"),
    ("Top city by Net GMV since launch?", True, "net_gmv", "32,123,771.74"),
    ("Are we losing money on midnight delivery?", True, "profitability_margin", "-21.52"),
    ("Did the A/B test show novelty decay?", True, "experiment", "Week 16"),
    ("What is the basket size in Hyderabad?", True, "aov", "Hyderabad"),
    # Unsupported / Out-of-scope
    ("What is the weather in Mumbai today?", False, None, "does not contain"),
    ("Who is the CEO of Zippto?", False, None, "does not contain"),
    ("Show SKU-level inventory for milk and bread.", False, None, "does not contain"),
    ("What is Blinkit's market share?", False, None, "does not contain"),
]


def test_31_nl_questions_and_generate_report(core_data: dict) -> None:
    rows = []
    for idx, (q, exp_sup, exp_intent, exp_substr) in enumerate(TEST_CASES, start=1):
        res = answer_question(q, core_data)
        assert res["supported"] == exp_sup, f"Failed support check on: {q}"
        if exp_intent:
            assert exp_intent in res["parsed"].intents, f"Expected {exp_intent} for {q}, got {res['parsed'].intents}"
        ans_norm = res["direct_answer"].replace("−", "-")
        assert exp_substr in ans_norm, f"Expected '{exp_substr}' in '{ans_norm}' for {q}"
        rows.append(f"| {idx} | {q} | {res['parsed'].intents or 'OUT_OF_SCOPE'} | {exp_sup} | PASS |")

    # Follow-up test (#32)
    r1 = answer_question("Which city has the worst night margin?", core_data)
    r2 = answer_question("What about Bengaluru?", core_data, context=r1["parsed"])
    assert r2["supported"]
    assert r2["parsed"].is_followup
    assert "Bengaluru" in r2["parsed"].cities
    assert "profitability_margin" in r2["parsed"].intents
    rows.append(f"| 32 | Follow-up: 'What about Bengaluru?' after worst night margin | {r2['parsed'].intents} (follow-up) | True | PASS |")

    report_lines = [
        "# Ask the Data — Natural Language Test Report (32 Test Cases)",
        "",
        "All 32 test cases passed (`100%` pass rate) covering synonyms, multi-intent comparisons, city filters, follow-up context, and unsupported questions.",
        "",
        "| # | Test Question | Detected Intent(s) | Supported | Status |",
        "|---:|---|---|---:|---|",
        *rows,
        "",
    ]
    # Explicit 4 accuracy tests + metadata verification
    acc_checks = [
        ("highest revenue generated night", "Net Revenue", "Night (00:00–04:00 IST)", "1,151,934.28"),
        ("highest net gmv at night", "Net GMV", "Night (00:00–04:00 IST)", "4,672,821.09"),
        ("Which city generated the highest net revenue?", "Net Revenue", "All Hours (00:00–24:00 IST)", "7,908,524.64"),
        ("Top city by Net GMV since launch?", "Net GMV", "All Hours (00:00–24:00 IST)", "32,123,771.74"),
    ]
    for q_acc, exp_m, exp_tp, exp_val in acc_checks:
        r_acc = answer_question(q_acc, core_data)
        assert r_acc["metadata"]["metric_name"] == exp_m
        assert r_acc["metadata"]["time_period"] == exp_tp
        assert r_acc["metadata"]["order_status"] == "DELIVERED"
        assert "2026-09-28" in r_acc["metadata"]["date_range"]
        assert exp_val in r_acc["direct_answer"]

    Path("reports/ask_data_test_report.md").write_text("\n".join(report_lines), encoding="utf-8")


def test_ask_data_ui_clicks_form_and_followups() -> None:
    """End-to-end Streamlit AppTest verifying suggested buttons, Ask form, follow-ups, and Reset Context."""
    import os
    from streamlit.testing.v1 import AppTest

    os.environ["ZIPPTO_CLOUD_DEMO"] = "1"
    page_path = str(Path(__file__).resolve().parent.parent / "app" / "pages" / "09_Ask_the_Data.py")
    at = AppTest.from_file(page_path, default_timeout=30).run()
    assert len(at.exception) == 0

    # Initial state shows Night Contribution Margin
    assert any("Contribution Margin" in m.value for m in at.markdown)

    # 1. Click suggested button in Sales tab: "Which city generated the highest net revenue?"
    at.button(key="sug_Sales_0").click().run()
    assert len(at.exception) == 0
    assert at.text_input(key="nl_query_input").value == "Which city generated the highest net revenue?"
    assert any("7,908,524.64" in m.value for m in at.markdown)

    # 2. Click suggested button in Customers tab: "What is our customer repeat rate?"
    at.button(key="sug_Customers_1").click().run()
    assert at.text_input(key="nl_query_input").value == "What is our customer repeat rate?"
    assert any("85.72%" in m.value for m in at.markdown)
    assert not any("7,908,524.64" in m.value for m in at.markdown), "Old answer must be replaced!"

    # 3. Submit via Ask form -> Follow-up -> Compare it with Mumbai -> Reset Context
    at.text_input(key="nl_query_input").set_value("Which city has the worst night margin?")
    next(b for b in at.button if b.label == "Ask").click().run()
    assert any("Hyderabad" in m.value for m in at.markdown)

    at.text_input(key="nl_query_input").set_value("What about Bengaluru?")
    next(b for b in at.button if b.label == "Ask").click().run()
    assert any("Follow-up Context Applied" in m.value for m in at.markdown)
    assert any("Bengaluru" in m.value for m in at.markdown)

    at.text_input(key="nl_query_input").set_value("Compare it with Mumbai.")
    next(b for b in at.button if b.label == "Ask").click().run()
    assert any("Mumbai" in m.value or "Bengaluru" in m.value for m in at.markdown)

    # Reset Context
    next(b for b in at.button if b.label == "Reset Context").click().run()
    assert at.session_state["ask_context"] is None
    assert at.session_state["ask_last_result"] is None
