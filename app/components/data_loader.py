"""
Shared data loader, MySQL/SQLite/CSV connector, global sidebar filters,
and KPI computation helpers for the Zippto Night Owl Streamlit app.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from app.components.ui import render_brand_sidebar, render_kpi_card  # noqa: F401

BASE_DIR = Path(__file__).resolve().parent.parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
CSS_PATH = BASE_DIR / "app" / "styles" / "theme.css"


def inject_css() -> None:
    """Inject custom enterprise CSS into the active Streamlit page."""
    if CSS_PATH.exists():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _get_mysql_creds() -> dict[str, str] | None:
    """Read MySQL credentials from environment variables, st.secrets, or session_state."""
    host = os.getenv("MYSQL_HOST", "localhost")
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD")
    port = os.getenv("MYSQL_PORT", "3307")
    db = os.getenv("MYSQL_DB", "zippto_night_owl")

    if password is None:
        try:
            if "mysql" in st.secrets:
                sec = st.secrets["mysql"]
                host = sec.get("host", host)
                user = sec.get("user", user)
                password = sec.get("password")
                port = str(sec.get("port", port))
                db = sec.get("database", db)
        except Exception:
            pass

    if password is None:
        password = st.session_state.get("mysql_password_input")

    if host and user and password is not None:
        return {"host": host, "user": user, "password": password, "port": port, "db": db}
    return None


@st.cache_data(ttl=3600, show_spinner="Loading Zippto Night Owl data from MySQL...")
def _load_from_mysql(host: str, port: str, user: str, db: str, _password: str) -> dict[str, Any]:
    """Load all analytical tables directly from MySQL Server."""
    url = URL.create(
        drivername="mysql+mysqlconnector",
        username=user,
        password=_password,
        host=host,
        port=int(port),
        database=db,
    )
    eng = create_engine(url, pool_pre_ping=True)
    orders = pd.read_sql("SELECT * FROM orders", eng)
    stores = pd.read_sql("SELECT * FROM stores", eng)
    exp = pd.read_sql("SELECT * FROM experiment_assignments", eng)
    rider_cost = pd.read_sql("SELECT * FROM cost_rider_by_hour", eng).rename(
        columns={"hour_ist": "order_hour_ist"}
    )
    cost_sheet = pd.read_sql("SELECT * FROM cost_sheet LIMIT 1", eng).iloc[0].to_dict()
    eng.dispose()
    return {
        "orders": orders,
        "stores": stores,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "active_source": f"MySQL ({host}:{port}/{db})",
    }


@st.cache_data(ttl=3600, show_spinner="Loading cloud deployment dataset...")
def _load_from_cloud_csv() -> dict[str, Any]:
    """Load processed CSVs ONLY when explicitly configured for cloud deployment."""
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)
    stores = pd.read_csv(PROCESSED_DIR / "clean_stores.csv")
    exp = pd.read_csv(PROCESSED_DIR / "clean_experiment_assignments.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").rename(
        columns={"hour": "order_hour_ist"}
    )
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    return {
        "orders": orders,
        "stores": stores,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "active_source": "Processed CSVs (Explicit Cloud Demo Mode)",
    }


def load_core_data() -> dict[str, Any]:
    """
    Connect directly to MySQL (localhost:3307/zippto_night_owl).
    Never silently falls back to SQLite. If MYSQL_PASSWORD is not set in env/secrets,
    prompts securely in the sidebar (unless explicit cloud demo mode is enabled).
    """
    cloud_demo = False
    try:
        cloud_demo = bool(st.secrets.get("cloud_demo", {}).get("use_csv_demo", False))
    except Exception:
        cloud_demo = os.getenv("ZIPPTO_CLOUD_DEMO", "0") == "1"

    creds = _get_mysql_creds()
    if creds is not None:
        try:
            raw = _load_from_mysql(
                creds["host"], creds["port"], creds["user"], creds["db"], creds["password"]
            )
        except Exception as exc:
            st.error(
                f"Failed to connect to MySQL (`{creds['host']}:{creds['port']}/{creds['db']}`): {exc}\n\n"
                "Silent SQLite fallback is disabled. Verify MySQL is running and credentials are correct."
            )
            st.stop()
    elif cloud_demo:
        raw = _load_from_cloud_csv()
    else:
        st.sidebar.markdown("### 🔐 MySQL Connection Required")
        st.sidebar.warning(
            "MySQL password not found in `MYSQL_PASSWORD` or `st.secrets`. "
            "Silent SQLite fallback is disabled."
        )
        pwd = st.sidebar.text_input(
            "MySQL Password (`root@localhost:3307`)",
            type="password",
            key="mysql_pwd_widget",
        )
        if pwd:
            st.session_state["mysql_password_input"] = pwd
            st.rerun()
        st.info(
            "Enter your MySQL password in the left sidebar (or set `$env:MYSQL_PASSWORD` before launching Streamlit) "
            "to connect directly to **MySQL (`localhost:3307/zippto_night_owl`)**."
        )
        st.stop()

    orders = raw["orders"].copy()
    stores = raw["stores"].copy()
    exp = raw["exp"].copy()
    rider_cost = raw["rider_cost"].copy()
    cost_sheet = raw["cost_sheet"]
    active_source = raw["active_source"]

    # Normalise types consistently regardless of backend
    orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
    orders["order_date_ist"] = pd.to_datetime(orders["order_date_ist"]).dt.date
    for bcol in ["is_refunded", "is_night_order", "is_since_launch"]:
        orders[bcol] = orders[bcol].astype(bool)
    stores["night_enabled"] = stores["night_enabled"].astype(bool)

    orders = orders.merge(rider_cost, on="order_hour_ist", how="left")
    orders = orders.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    orders["net_revenue_inr"] = gm_rate * (orders["gmv"] - orders["discount"]) + orders["delivery_fee"]
    orders["packaging_cost_inr"] = pkg_cost
    orders["variable_cm_inr"] = (
        orders["net_revenue_inr"] - orders["rider_cost_per_order"] - orders["packaging_cost_inr"]
    )

    return {
        "orders": orders,
        "stores": stores,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "active_source": active_source,
    }


def render_sidebar_filters(data: dict[str, Any], default_since_launch: bool = True) -> dict[str, Any]:
    """Render organised global dashboard filters in the dark navy sidebar."""
    orders: pd.DataFrame = data["orders"]
    stores: pd.DataFrame = data["stores"]

    render_brand_sidebar(data["active_source"])
    st.sidebar.markdown("---")
    st.sidebar.markdown("### 🎛️ Global Filters")

    period_choice = st.sidebar.radio(
        "Time Window",
        ["Since Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)"],
        index=0 if default_since_launch else 1,
    )
    cities = sorted(orders["city"].unique().tolist())
    sel_cities = st.sidebar.multiselect("City", cities, default=cities)

    day_parts = st.sidebar.multiselect("Day / Night", ["Night", "Day"], default=["Night", "Day"])

    hour_band = st.sidebar.selectbox(
        "Hour Band (IST)",
        ["All Hours (00–23)", "Night (00–03)", "Morning (04–11)", "Afternoon (12–17)", "Evening (18–23)"],
    )

    exp_groups = sorted(orders["experiment_group"].dropna().unique().tolist())
    sel_exp = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)

    with st.sidebar.expander("📅 Week, Date & Store Filters", expanded=False):
        min_wk, max_wk = int(orders["week_number"].min()), int(orders["week_number"].max())
        default_wk_range = (9, max_wk) if period_choice.startswith("Since Launch") else (min_wk, max_wk)
        wk_range = st.slider("Week Range", min_wk, max_wk, default_wk_range)

        min_dt = pd.Timestamp("2026-09-28").date() if period_choice.startswith("Since Launch") else orders["order_date_ist"].min()
        max_dt = orders["order_date_ist"].max()
        date_range = st.date_input("Date Range (IST)", value=(min_dt, max_dt), min_value=orders["order_date_ist"].min(), max_value=max_dt)

        avail_stores = sorted(stores.loc[stores["city"].isin(sel_cities), "store_id"].unique().tolist())
        sel_stores = st.multiselect("Store (optional)", avail_stores, default=[])

    return {
        "since_launch_only": period_choice.startswith("Since Launch"),
        "cities": sel_cities,
        "day_parts": day_parts,
        "hour_band": hour_band,
        "exp_groups": sel_exp,
        "week_range": wk_range,
        "date_range": date_range,
        "stores": sel_stores,
    }


def apply_filters(orders: pd.DataFrame, flt: dict[str, Any], delivered_only: bool = True) -> pd.DataFrame:
    """Apply global sidebar filters to orders DataFrame."""
    df = orders
    if delivered_only:
        df = df[df["status"] == "DELIVERED"]
    if flt["since_launch_only"]:
        df = df[df["is_since_launch"]]
    if flt["cities"]:
        df = df[df["city"].isin(flt["cities"])]
    if flt["day_parts"]:
        df = df[df["day_part"].isin(flt["day_parts"])]
    if flt["exp_groups"]:
        df = df[df["experiment_group"].isin(flt["exp_groups"])]
    df = df[(df["week_number"] >= flt["week_range"][0]) & (df["week_number"] <= flt["week_range"][1])]
    dr = flt.get("date_range")
    if isinstance(dr, (tuple, list)) and len(dr) == 2:
        df = df[(df["order_date_ist"] >= dr[0]) & (df["order_date_ist"] <= dr[1])]
    if flt["stores"]:
        df = df[df["store_id"].isin(flt["stores"])]

    hb = flt["hour_band"]
    if hb == "Night (00–03)":
        df = df[df["order_hour_ist"].isin([0, 1, 2, 3])]
    elif hb == "Morning (04–11)":
        df = df[df["order_hour_ist"].between(4, 11)]
    elif hb == "Afternoon (12–17)":
        df = df[df["order_hour_ist"].between(12, 17)]
    elif hb == "Evening (18–23)":
        df = df[df["order_hour_ist"].between(18, 23)]
    return df.copy()


def compute_night_store_cost(
    filtered_df: pd.DataFrame,
    stores: pd.DataFrame,
    cost_sheet: dict[str, Any],
    flt: dict[str, Any],
) -> tuple[int, float]:
    """
    Compute night store operating cost for the active filter slice,
    always including zero-order store-nights for night-enabled stores.
    """
    if "Night" not in flt["day_parts"] or flt["hour_band"] in ["Morning (04–11)", "Afternoon (12–17)", "Evening (18–23)"]:
        return 0, 0.0
    launch_df = filtered_df[filtered_df["is_since_launch"] & filtered_df["is_night_order"]]
    if launch_df.empty:
        return 0, 0.0

    # Determine nights in the selected since-launch window
    min_dt = max(pd.Timestamp("2026-09-28").date(), launch_df["order_date_ist"].min())
    max_dt = launch_df["order_date_ist"].max()
    n_nights = (max_dt - min_dt).days + 1

    ns = stores[stores["night_enabled"] & stores["city"].isin(flt["cities"])]
    if flt["stores"]:
        ns = ns[ns["store_id"].isin(flt["stores"])]
    store_nights = len(ns) * n_nights
    rate = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    return store_nights, store_nights * rate
