"""Tests for Phase 4 business metrics and 12 business questions."""

import pandas as pd
from src.business_metrics import compute_all_12_questions


def test_12_business_questions() -> None:
    res = compute_all_12_questions()
    assert res["q1_delivered_orders"] == 316981
    assert abs(res["q3_night_share_pct"] - 16.8904) < 0.01
    assert abs(res["q8_repeat_rate_pct"] - 85.7159) < 0.01
    assert res["q10_dups_removed"] == 3702
    assert res["q11_utc_rows"] == 102224
    assert abs(res["q12_lift_pct"] - 14.855) < 0.05
    q7 = res["q7_city_night_cm"]
    assert q7.iloc[0]["city"] == "Hyderabad"
    assert abs(q7.iloc[0]["night_cm_per_order_inr"] - (-52.143)) < 0.05
