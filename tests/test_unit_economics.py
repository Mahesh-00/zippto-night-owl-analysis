"""Tests for Phase 5 unit economics and zero-order store-night inclusion."""

import pandas as pd


def test_unit_economics_outputs() -> None:
    overall = pd.read_csv("reports/unit_economics_overall.csv").set_index("day_part")
    assert int(overall.loc["Night", "delivered_orders"]) == 29343
    assert abs(overall.loc["Night", "night_store_cost_inr"] - 2060800.0) < 1e-6
    assert abs(overall.loc["Night", "cm_per_order_inr"] - (-21.52)) < 0.02
    assert abs(overall.loc["Day", "cm_per_order_inr"] - 97.17) < 0.02

    city = pd.read_csv("reports/unit_economics_city.csv")
    assert int(city["store_nights"].sum()) == 896
    assert (city["variable_cm_per_order_inr"] > 0).all()
