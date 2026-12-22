"""Tests for Phase 6 A/B experiment analysis."""

import pandas as pd


def test_experiment_denominators_and_results() -> None:
    bal = pd.read_csv("reports/experiment_balance.csv")
    grp_totals = bal.groupby("experiment_group")["assigned_users"].sum().to_dict()
    assert grp_totals["free_delivery"] == 21098
    assert grp_totals["control"] == 20902

    summary = pd.read_csv("reports/experiment_summary.csv").set_index("metric")
    assert abs(summary.loc["Night Orders per Assigned User", "rel_lift_pct"] - 14.855) < 0.05
    assert summary.loc["Night Conversion Rate (%)", "significant_5pct"] == False
    assert summary.loc["Night Variable CM per Order (₹)", "rel_lift_pct"] < -35.0
