"""Tests for Phase 7 & 8 Dashboard, Filters, Forecast, Reports, and Ask the Data."""

import glob
import os
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from app.components.data_loader import _load_from_cloud_csv, apply_filters, compute_night_store_cost


ROOT = Path(__file__).resolve().parent.parent


def test_no_silent_sqlite_fallback() -> None:
    os.environ.pop("MYSQL_PASSWORD", None)
    os.environ.pop("ZIPPTO_CLOUD_DEMO", None)
    at = AppTest.from_file(str(ROOT / "app" / "Home.py"), default_timeout=20).run()
    assert len(at.exception) == 0
    assert any("MySQL" in w.value for w in at.sidebar.warning)


def test_all_12_pages_render_and_pdfs_exist() -> None:
    assert (ROOT / "reports" / "cfo_memo.pdf").exists()
    assert (ROOT / "reports" / "final_report.pdf").exists()
    os.environ["ZIPPTO_CLOUD_DEMO"] = "1"
    pages = [ROOT / "app" / "Home.py"] + sorted((ROOT / "app" / "pages").glob("*.py"))
    for p in pages:
        at = AppTest.from_file(str(p), default_timeout=30).run()
        assert len(at.exception) == 0, f"{p.name} raised exception: {at.exception[0].message}"
        assert len(at.markdown) > 0, f"{p.name} rendered empty"


def test_global_filters_and_kpi_parity() -> None:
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

    # Filter: Hyderabad, Night only, Since Launch
    flt = {
        "since_launch_only": True,
        "cities": ["Hyderabad"],
        "day_parts": ["Night"],
        "hour_band": "Night (00–03)",
        "exp_groups": ["free_delivery", "control"],
        "week_range": (9, 16),
        "date_range": (pd.Timestamp("2026-09-28").date(), pd.Timestamp("2026-11-22").date()),
        "stores": [],
    }
    sub = apply_filters(orders, flt, delivered_only=True)
    sn, sc = compute_night_store_cost(sub, raw["stores"], raw["cost_sheet"], flt)
    assert len(sub) == 5061
    assert sn == 224
    cm_per_ord = (sub["variable_cm_inr"].sum() - sc) / len(sub)
    assert abs(cm_per_ord - (-52.14)) < 0.02
