"""Tests for Phase 2 data cleaning invariants."""

import pandas as pd
from src.data_cleaning import standardize_city


def test_city_standardisation() -> None:
    s = pd.Series(["Bombay", "mumbai", "BLR", "Bangalore", "bengaluru ", "Gurgaon", "Hyd", "hyderabad "])
    out = standardize_city(s).tolist()
    assert out == ["Mumbai", "Mumbai", "Bengaluru", "Bengaluru", "Bengaluru", "Gurugram", "Hyderabad", "Hyderabad"]


def test_cleaned_orders_invariants() -> None:
    co = pd.read_csv("data/processed/cleaned_orders.csv", low_memory=False)
    cr = pd.read_csv("data/processed/clean_refunds.csv", low_memory=False)
    assert len(co) == 325642
    assert co["order_id"].is_unique
    assert (co["is_test"] == False).all()
    assert set(co["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert (co["status"] == "DELIVERED").sum() == 316981
    assert (co["status"] == "CANCELLED").sum() == 8661
    assert co.loc[co["status"] == "DELIVERED", "delivered_minutes"].isna().sum() == 0
    assert co.loc[co["status"] == "CANCELLED", "delivered_minutes"].notna().sum() == 0
    assert len(cr) == 10005
    assert abs(co["refund_amount"].sum() - cr["refund_amount"].sum()) < 1e-6
    assert abs(cr["refund_amount"].sum() - 3374553.45) < 0.01


def test_ist_night_classification() -> None:
    co = pd.read_csv("data/processed/cleaned_orders.csv", usecols=["order_hour_ist", "is_night_order", "day_part"])
    night_hours = set(co.loc[co["is_night_order"] == True, "order_hour_ist"].unique())
    assert night_hours == {0, 1, 2, 3}
    assert (co.loc[co["day_part"] == "Night", "order_hour_ist"].isin([0, 1, 2, 3])).all()
