"""
Phase 5: Detailed Unit Economics Analysis for Zippto Night Owl.

Calculates complete Night vs Day, City, Hour, Week, Store, and Experiment-Group
unit economics from cleaned delivered orders, including all 896 night-enabled
store-nights (including zero-order nights), sensitivity/break-even scenarios,
charts, and reports/unit_economics_report.md.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"


def _load_inputs() -> dict[str, Any]:
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)
    orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
    orders["order_date_ist"] = pd.to_datetime(orders["order_date_ist"]).dt.date

    stores = pd.read_csv(PROCESSED_DIR / "clean_stores.csv")
    exp = pd.read_csv(PROCESSED_DIR / "clean_experiment_assignments.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").rename(
        columns={"hour": "order_hour_ist"}
    )
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cs = json.load(f)
    return {
        "orders": orders,
        "stores": stores,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cs,
    }


def _agg_economics(
    df: pd.DataFrame,
    group_cols: list[str],
    store_cost_map: dict[Any, float] | None = None,
    fixed_store_cost: float = 0.0,
) -> pd.DataFrame:
    """Aggregate standard unit economics metrics for any grouping."""
    agg = (
        df.groupby(group_cols, as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            gross_gmv_inr=("gmv", "sum"),
            discounts_inr=("discount", "sum"),
            refunds_inr=("refund_amount", "sum"),
            delivery_fee_inr=("delivery_fee", "sum"),
            net_revenue_inr=("net_revenue_inr", "sum"),
            rider_cost_inr=("rider_cost_per_order", "sum"),
            packaging_cost_inr=("packaging_cost_inr", "sum"),
        )
    )
    if store_cost_map is not None and len(group_cols) == 1:
        agg["night_store_cost_inr"] = agg[group_cols[0]].map(store_cost_map).fillna(0.0)
    else:
        agg["night_store_cost_inr"] = fixed_store_cost

    agg["variable_cm_inr"] = (
        agg["net_revenue_inr"] - agg["rider_cost_inr"] - agg["packaging_cost_inr"]
    )
    agg["variable_cm_per_order_inr"] = agg["variable_cm_inr"] / agg["delivered_orders"]
    agg["contribution_margin_inr"] = agg["variable_cm_inr"] - agg["night_store_cost_inr"]
    agg["cm_per_order_inr"] = agg["contribution_margin_inr"] / agg["delivered_orders"]
    agg["cm_after_refunds_inr"] = agg["contribution_margin_inr"] - agg["refunds_inr"]
    agg["cm_after_refunds_per_order_inr"] = (
        agg["cm_after_refunds_inr"] / agg["delivered_orders"]
    )
    return agg


def run_unit_economics() -> dict[str, Any]:
    """Run complete Phase 5 unit economics analysis and export tables/charts/report."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    data = _load_inputs()
    orders: pd.DataFrame = data["orders"]
    stores: pd.DataFrame = data["stores"]
    exp: pd.DataFrame = data["exp"]
    rider_cost: pd.DataFrame = data["rider_cost"]
    cs: dict[str, Any] = data["cost_sheet"]

    gm_rate = float(cs["gross_margin_on_goods"])
    pkg_cost = float(cs["packaging_cost_per_order"])
    night_store_rate = float(cs["night_store_cost_per_store_per_night_inr"])

    sl = orders[(orders["status"] == "DELIVERED") & (orders["is_since_launch"] == True)].copy()
    sl = sl.merge(rider_cost, on="order_hour_ist", how="left")
    sl = sl.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    sl["net_revenue_inr"] = gm_rate * (sl["gmv"] - sl["discount"]) + sl["delivery_fee"]
    sl["packaging_cost_inr"] = pkg_cost

    # Exact store-night calendar (16 night-enabled stores x 56 nights = 896 store-nights)
    launch_start = pd.Timestamp("2026-09-28").date()
    launch_end = sl["order_date_ist"].max()
    n_nights = len(pd.date_range(launch_start, launch_end, freq="D"))
    night_stores = stores[stores["night_enabled"] == True].copy()
    total_store_nights = len(night_stores) * n_nights
    total_night_store_cost = total_store_nights * night_store_rate

    # 1. Night vs Day Overall
    overall_df = _agg_economics(
        sl,
        ["day_part"],
        store_cost_map={"Night": total_night_store_cost, "Day": 0.0},
    ).sort_values("day_part", ascending=False)

    # 2. Night by City
    night_sl = sl[sl["day_part"] == "Night"].copy()
    city_sn = night_stores.groupby("city")["store_id"].count() * n_nights
    city_cost_map = (city_sn * night_store_rate).to_dict()
    city_df = _agg_economics(night_sl, ["city"], store_cost_map=city_cost_map)
    city_df["store_nights"] = city_df["city"].map(city_sn.to_dict())
    city_df["orders_per_store_night"] = city_df["delivered_orders"] / city_df["store_nights"]
    city_df = city_df.sort_values("cm_per_order_inr", ascending=True).reset_index(drop=True)

    # 3. Hourly (0-23 IST, plus dedicated 0-3 night allocation)
    hour_all_df = _agg_economics(sl, ["order_hour_ist"]).sort_values("order_hour_ist")
    night_hour_df = _agg_economics(night_sl, ["order_hour_ist"]).sort_values("order_hour_ist")
    total_night_orders = len(night_sl)
    night_hour_df["night_store_cost_inr"] = (
        total_night_store_cost * (night_hour_df["delivered_orders"] / total_night_orders)
    )
    night_hour_df["contribution_margin_inr"] = (
        night_hour_df["variable_cm_inr"] - night_hour_df["night_store_cost_inr"]
    )
    night_hour_df["cm_per_order_inr"] = (
        night_hour_df["contribution_margin_inr"] / night_hour_df["delivered_orders"]
    )

    # 4. Weekly (Weeks 9-16, Night vs Day)
    week_df = _agg_economics(sl, ["week_number", "day_part"])
    week_store_cost = len(night_stores) * 7 * night_store_rate
    week_df["night_store_cost_inr"] = np.where(week_df["day_part"] == "Night", week_store_cost, 0.0)
    week_df["contribution_margin_inr"] = (
        week_df["variable_cm_inr"] - week_df["night_store_cost_inr"]
    )
    week_df["cm_per_order_inr"] = week_df["contribution_margin_inr"] / week_df["delivered_orders"]
    week_df = week_df.sort_values(["week_number", "day_part"], ascending=[True, False])

    # 5. Store-Level Night Economics (all 16 night-enabled stores)
    store_cost_map = {sid: n_nights * night_store_rate for sid in night_stores["store_id"]}
    store_df = _agg_economics(night_sl, ["store_id"], store_cost_map=store_cost_map)
    store_df = night_stores[["store_id", "city"]].merge(store_df, on="store_id", how="left")
    store_df["store_nights"] = n_nights
    store_df["orders_per_night"] = store_df["delivered_orders"] / n_nights
    store_df = store_df.sort_values("cm_per_order_inr", ascending=True).reset_index(drop=True)

    # 6. Night Economics by Experiment Group (variable CM before fixed store cost)
    exp_df = _agg_economics(night_sl, ["experiment_group"])

    # 7. Sensitivity & Break-Even Analysis (Hypothetical Scenarios)
    n_row = overall_df[overall_df["day_part"] == "Night"].iloc[0]
    curr_orders = float(n_row["delivered_orders"])
    curr_var_cm_per_ord = float(n_row["variable_cm_per_order_inr"])
    curr_orders_per_sn = curr_orders / total_store_nights
    breakeven_orders_per_sn = night_store_rate / curr_var_cm_per_ord

    scenarios = []
    def _add_scenario(name: str, orders_mult: float, fee_add: float, disc_mult: float, store_cost_mult: float, cities: list[str] | None = None) -> None:
        sub = night_sl if cities is None else night_sl[night_sl["city"].isin(cities)]
        n_sn = total_store_nights if cities is None else int(city_sn.loc[cities].sum())
        n_ord = len(sub) * orders_mult
        rev = (
            gm_rate * (sub["gmv"].sum() - sub["discount"].sum() * disc_mult)
            + sub["delivery_fee"].sum()
            + len(sub) * fee_add
        ) * orders_mult
        var_cost = (sub["rider_cost_per_order"].sum() + pkg_cost * len(sub)) * orders_mult
        st_cost = n_sn * night_store_rate * store_cost_mult
        cm = rev - var_cost - st_cost
        scenarios.append({
            "scenario": name,
            "night_orders": round(n_ord, 0),
            "store_nights": n_sn,
            "orders_per_store_night": round(n_ord / n_sn, 2),
            "net_revenue_inr": round(rev, 2),
            "total_cost_inr": round(var_cost + st_cost, 2),
            "contribution_margin_inr": round(cm, 2),
            "cm_per_order_inr": round(cm / n_ord, 2),
        })

    _add_scenario("0. Actual Baseline (All 4 Cities)", 1.0, 0.0, 1.0, 1.0)
    _add_scenario("1. +₹15 Delivery Fee (Flat)", 1.0, 15.0, 1.0, 1.0)
    _add_scenario("2. Eliminate Night Discounts (-100%)", 1.0, 0.0, 0.0, 1.0)
    _add_scenario("3. +50% Night Order Volume", 1.5, 0.0, 1.0, 1.0)
    _add_scenario("4. Operate Bengaluru & Mumbai Only", 1.0, 0.0, 1.0, 1.0, ["Bengaluru", "Mumbai"])
    _add_scenario("5. Bengaluru & Mumbai + ₹15 Fee + 20% Volume Growth", 1.2, 15.0, 1.0, 1.0, ["Bengaluru", "Mumbai"])

    sens_df = pd.DataFrame(scenarios)

    # Save CSV outputs
    overall_df.to_csv(REPORTS_DIR / "unit_economics_overall.csv", index=False)
    city_df.to_csv(REPORTS_DIR / "unit_economics_city.csv", index=False)
    night_hour_df.to_csv(REPORTS_DIR / "unit_economics_hour.csv", index=False)
    week_df.to_csv(REPORTS_DIR / "unit_economics_week.csv", index=False)
    store_df.to_csv(REPORTS_DIR / "unit_economics_store.csv", index=False)
    sens_df.to_csv(REPORTS_DIR / "unit_economics_sensitivity.csv", index=False)

    # Generate Charts
    _generate_charts(overall_df, city_df, hour_all_df, week_df)

    # Write Report
    _write_report(
        overall_df, city_df, night_hour_df, week_df, store_df, exp_df, sens_df,
        total_store_nights, curr_orders_per_sn, breakeven_orders_per_sn,
    )

    logger.info("Phase 5 unit economics complete.")
    return {
        "overall": overall_df,
        "city": city_df,
        "night_hour": night_hour_df,
        "week": week_df,
        "store": store_df,
        "sensitivity": sens_df,
        "breakeven_orders_per_sn": breakeven_orders_per_sn,
        "current_orders_per_sn": curr_orders_per_sn,
    }


def _generate_charts(
    overall_df: pd.DataFrame,
    city_df: pd.DataFrame,
    hour_all_df: pd.DataFrame,
    week_df: pd.DataFrame,
) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    # 1. Night vs Day CM/Order
    fig, ax = plt.subplots(figsize=(7, 4.5))
    colors = ["#E63946" if v < 0 else "#2A9D8F" for v in overall_df["cm_per_order_inr"]]
    bars = ax.bar(overall_df["day_part"], overall_df["cm_per_order_inr"], color=colors, width=0.5)
    ax.axhline(0, color="#333333", linewidth=1)
    ax.set_title("Contribution Margin per Order: Night vs Day (Since Launch)", fontweight="bold")
    ax.set_ylabel("INR per Delivered Order")
    for b in bars:
        y = b.get_height()
        ax.text(b.get_x() + b.get_width() / 2, y + (3 if y >= 0 else -7), f"₹{y:,.2f}", ha="center", fontweight="bold")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "ue_night_vs_day.png", dpi=150)
    plt.close()

    # 2. City-wise Night CM/Order
    fig, ax = plt.subplots(figsize=(8, 4.5))
    c_sorted = city_df.sort_values("cm_per_order_inr")
    colors = ["#E63946" if v < 0 else "#2A9D8F" for v in c_sorted["cm_per_order_inr"]]
    bars = ax.barh(c_sorted["city"], c_sorted["cm_per_order_inr"], color=colors)
    ax.axvline(0, color="#333333", linewidth=1)
    ax.set_title("Night Contribution Margin per Order by City", fontweight="bold")
    ax.set_xlabel("INR per Night Delivered Order")
    for b in bars:
        x = b.get_width()
        ax.text(x - 1.5 if x < 0 else x + 1.5, b.get_y() + b.get_height() / 2, f"₹{x:,.2f}", va="center", ha="right" if x < 0 else "left", fontweight="bold")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "ue_city_night_cm.png", dpi=150)
    plt.close()

    # 3. Hourly Variable CM/Order (0-23 IST)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    bar_colors = ["#1D3557" if h in [0, 1, 2, 3] else "#457B9D" for h in hour_all_df["order_hour_ist"]]
    ax.bar(hour_all_df["order_hour_ist"], hour_all_df["variable_cm_per_order_inr"], color=bar_colors)
    ax.axhline(0, color="#333333", linewidth=1)
    ax.set_xticks(range(24))
    ax.set_title("Variable Contribution Margin per Order by Hour (IST) — Night Hours Highlighted", fontweight="bold")
    ax.set_xlabel("Hour of Day (IST)")
    ax.set_ylabel("Variable CM / Order (INR, pre-store cost)")
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "ue_hourly_cm.png", dpi=150)
    plt.close()

    # 4. Weekly Night vs Day CM
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for dp, col in [("Night", "#E63946"), ("Day", "#2A9D8F")]:
        sub = week_df[week_df["day_part"] == dp]
        ax.plot(sub["week_number"], sub["cm_per_order_inr"], marker="o", label=dp, color=col, linewidth=2)
    ax.axhline(0, color="#333333", linewidth=1, linestyle="--")
    ax.set_title("Weekly Contribution Margin per Order (Weeks 9–16)", fontweight="bold")
    ax.set_xlabel("Week Number")
    ax.set_ylabel("CM / Order (INR)")
    ax.legend()
    plt.tight_layout()
    plt.savefig(FIGURES_DIR / "ue_weekly_profitability.png", dpi=150)
    plt.close()


def _df_to_md(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = [
        "| " + " | ".join(f"{v:,.2f}" if isinstance(v, float) else str(v) for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def _write_report(
    overall_df: pd.DataFrame,
    city_df: pd.DataFrame,
    night_hour_df: pd.DataFrame,
    week_df: pd.DataFrame,
    store_df: pd.DataFrame,
    exp_df: pd.DataFrame,
    sens_df: pd.DataFrame,
    total_store_nights: int,
    curr_orders_per_sn: float,
    breakeven_orders_per_sn: float,
) -> None:
    lines = [
        "# Zippto Night Owl - Unit Economics Report (Phase 5)",
        "",
        "## 1. Methodology & Refund Treatment",
        "- **Official Net Revenue (`cost_sheet.json`)**: `0.22 * (GMV - Discount) + Delivery Fee`.",
        "- **Direct Variable Costs**: Hourly Rider Cost (`₹58` for 00–03 IST, `₹42` for 04–05 & 22–23 IST, `₹34` for 06–21 IST) + Packaging (`₹7/order`).",
        f"- **Night Store Operating Cost**: `₹2,300` per night-enabled store per night across all **{total_store_nights}** store-nights (`16 stores × 56 nights` since `2026-09-28`, including zero-order store-nights) = **₹2,060,800**.",
        "- **Refund Transparency**: Both official `cost_sheet.json` Contribution Margin (`cm_per_order_inr`) and Refund-Adjusted Contribution Margin (`cm_after_refunds_per_order_inr`, subtracting full refunded GMV) are shown. Contribution Margin is **not** Net Profit (excludes corporate overhead, tech, marketing).",
        "",
        "## 2. Night vs Day Unit Economics (Actual)",
        "",
        _df_to_md(overall_df),
        "",
        "## 3. Night Unit Economics by City (Actual)",
        "",
        _df_to_md(city_df),
        "",
        "## 4. Night Unit Economics by Hour 00:00–03:59 IST (Actual)",
        "",
        _df_to_md(night_hour_df),
        "",
        "## 5. Break-Even & Sensitivity Analysis (Hypothetical Scenarios)",
        "",
        f"- **Current Night Density**: **{curr_orders_per_sn:.2f}** orders per store-night (`29,343 / {total_store_nights}`).",
        f"- **Break-Even Density Required (at current variable CM/order)**: **{breakeven_orders_per_sn:.2f}** orders per store-night (`₹2,300 / variable CM per order`).",
        "",
        _df_to_md(sens_df),
        "",
    ]
    (REPORTS_DIR / "unit_economics_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    out = run_unit_economics()
    print("=== OVERALL NIGHT VS DAY ===")
    print(out["overall"][["day_part", "delivered_orders", "net_revenue_inr", "rider_cost_inr", "packaging_cost_inr", "night_store_cost_inr", "contribution_margin_inr", "cm_per_order_inr", "cm_after_refunds_per_order_inr"]].to_string(index=False))
    print("\n=== CITY NIGHT UNIT ECONOMICS ===")
    print(out["city"][["city", "night_orders" if "night_orders" in out["city"].columns else "delivered_orders", "orders_per_store_night", "variable_cm_per_order_inr", "cm_per_order_inr", "cm_after_refunds_per_order_inr"]].to_string(index=False))
    print("\n=== NIGHT HOUR (00-03 IST) ===")
    print(out["night_hour"][["order_hour_ist", "delivered_orders", "variable_cm_per_order_inr", "cm_per_order_inr"]].to_string(index=False))
    print(f"\nCurrent orders/store-night: {out['current_orders_per_sn']:.2f} | Break-even required: {out['breakeven_orders_per_sn']:.2f}")
    print("\n=== SENSITIVITY SCENARIOS (HYPOTHETICAL) ===")
    print(out["sensitivity"].to_string(index=False))
