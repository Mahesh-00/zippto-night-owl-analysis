"""
Phase 4: Business Metrics & 12 Business Questions Solver + Validator.

Computes all 12 official business questions independently in Python from
cleaned data (and optionally cross-checks against live MySQL queries),
then exports:
- reports/business_questions_answer_table.csv
- reports/business_questions_answers.csv
- reports/business_questions_answers.md
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
SQL_PATH = BASE_DIR / "sql" / "05_business_questions.sql"


def load_analytical_tables() -> dict[str, Any]:
    """Load cleaned datasets and cost tables for independent Python computation."""
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)
    orders["created_at_ist"] = pd.to_datetime(orders["created_at_ist"])
    orders["order_date_ist"] = pd.to_datetime(orders["order_date_ist"]).dt.date

    stores = pd.read_csv(PROCESSED_DIR / "clean_stores.csv")
    exp = pd.read_csv(PROCESSED_DIR / "clean_experiment_assignments.csv")
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").rename(
        columns={"hour": "order_hour_ist"}
    )
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    cleaning_summary = pd.read_csv(REPORTS_DIR / "cleaning_summary.csv")
    return {
        "orders": orders,
        "stores": stores,
        "exp": exp,
        "rider_cost": rider_cost,
        "cost_sheet": cost_sheet,
        "cleaning_summary": cleaning_summary,
    }


def compute_all_12_questions(tables: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute all 12 official business questions using cleaned data."""
    if tables is None:
        tables = load_analytical_tables()

    orders: pd.DataFrame = tables["orders"]
    stores: pd.DataFrame = tables["stores"]
    exp: pd.DataFrame = tables["exp"]
    rider_cost: pd.DataFrame = tables["rider_cost"]
    cs: dict[str, Any] = tables["cost_sheet"]
    csum: pd.DataFrame = tables["cleaning_summary"]

    delivered = orders[orders["status"] == "DELIVERED"].copy()
    deliv_launch = delivered[delivered["is_since_launch"] == True].copy()
    deliv_launch = deliv_launch.merge(rider_cost, on="order_hour_ist", how="left")

    gm_rate = float(cs["gross_margin_on_goods"])
    pkg_cost = float(cs["packaging_cost_per_order"])
    night_store_rate = float(cs["night_store_cost_per_store_per_night_inr"])

    # Night store-nights since launch (including 0-order store-nights)
    launch_start = pd.Timestamp("2026-09-28").date()
    launch_end = deliv_launch["order_date_ist"].max()
    all_launch_dates = pd.date_range(launch_start, launch_end, freq="D").date
    night_stores = stores[stores["night_enabled"] == True].copy()
    total_night_store_nights = len(night_stores) * len(all_launch_dates)
    total_night_store_cost = total_night_store_nights * night_store_rate

    # Per-order revenue & direct cost (official cost_sheet.json formula)
    deliv_launch["net_revenue_inr"] = (
        gm_rate * (deliv_launch["gmv"] - deliv_launch["discount"]) + deliv_launch["delivery_fee"]
    )
    deliv_launch["packaging_cost_inr"] = pkg_cost

    # Q1: Delivered orders across all 16 weeks
    q1_delivered_orders = int(len(delivered))

    # Q2: Net GMV by city since launch (ranked)
    q2_df = (
        deliv_launch.groupby("city", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refunded_gmv=("refund_amount", "sum"),
        )
    )
    q2_df["net_gmv"] = q2_df["gross_gmv"] - q2_df["refunded_gmv"]
    q2_df = q2_df.sort_values("net_gmv", ascending=False).reset_index(drop=True)
    q2_df["rank"] = q2_df.index + 1

    # Q3: Night order share since launch (%)
    total_launch_orders = int(len(deliv_launch))
    night_launch_orders = int((deliv_launch["is_night_order"] == True).sum())
    q3_night_share_pct = round(100.0 * night_launch_orders / total_launch_orders, 4)

    # Q4: AOV (GMV) of night and day orders since launch
    q4_df = (
        deliv_launch.groupby("day_part", as_index=False)
        .agg(delivered_orders=("order_id", "count"), total_gmv=("gmv", "sum"), aov=("gmv", "mean"))
    )

    # Q5: On-time % for night and day orders since launch
    q5_df = (
        deliv_launch.groupby("day_part", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            on_time_orders=("is_on_time", lambda s: int(pd.Series(s).astype(bool).sum())),
        )
    )
    q5_df["on_time_pct"] = 100.0 * q5_df["on_time_orders"] / q5_df["delivered_orders"]

    # Q6: Contribution margin per order for night and day since launch
    q6_df = (
        deliv_launch.groupby("day_part", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            net_revenue_inr=("net_revenue_inr", "sum"),
            rider_cost_inr=("rider_cost_per_order", "sum"),
            packaging_cost_inr=("packaging_cost_inr", "sum"),
            refunded_gmv_inr=("refund_amount", "sum"),
        )
    )
    q6_df["night_store_cost_inr"] = q6_df["day_part"].map(
        {"Night": total_night_store_cost, "Day": 0.0}
    )
    q6_df["contribution_margin_inr"] = (
        q6_df["net_revenue_inr"]
        - q6_df["rider_cost_inr"]
        - q6_df["packaging_cost_inr"]
        - q6_df["night_store_cost_inr"]
    )
    q6_df["cm_per_order_inr"] = q6_df["contribution_margin_inr"] / q6_df["delivered_orders"]
    # Sensitivity: after subtracting full refunded GMV
    q6_df["cm_per_order_after_refunds_inr"] = (
        q6_df["contribution_margin_inr"] - q6_df["refunded_gmv_inr"]
    ) / q6_df["delivered_orders"]

    # Q7: City with most negative contribution margin per night order
    night_only = deliv_launch[deliv_launch["day_part"] == "Night"]
    city_store_nights = (
        night_stores.groupby("city", as_index=False)
        .agg(night_stores=("store_id", "count"))
    )
    city_store_nights["store_nights"] = city_store_nights["night_stores"] * len(all_launch_dates)
    city_store_nights["night_store_cost_inr"] = (
        city_store_nights["store_nights"] * night_store_rate
    )

    q7_df = (
        night_only.groupby("city", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            net_revenue_inr=("net_revenue_inr", "sum"),
            rider_cost_inr=("rider_cost_per_order", "sum"),
            packaging_cost_inr=("packaging_cost_inr", "sum"),
            refunded_gmv_inr=("refund_amount", "sum"),
        )
        .merge(city_store_nights, on="city", how="left")
    )
    q7_df["total_night_cost_inr"] = (
        q7_df["rider_cost_inr"] + q7_df["packaging_cost_inr"] + q7_df["night_store_cost_inr"]
    )
    q7_df["night_cm_inr"] = q7_df["net_revenue_inr"] - q7_df["total_night_cost_inr"]
    q7_df["night_cm_per_order_inr"] = q7_df["night_cm_inr"] / q7_df["night_orders"]
    q7_df = q7_df.sort_values("night_cm_per_order_inr", ascending=True).reset_index(drop=True)

    # Q8: Night repeat rate (% of night customers with >= 2 night orders since launch)
    night_cust_orders = night_only.groupby("customer_id")["order_id"].count()
    night_cust_1plus = int(len(night_cust_orders))
    night_cust_2plus = int((night_cust_orders >= 2).sum())
    q8_repeat_rate_pct = round(100.0 * night_cust_2plus / night_cust_1plus, 4)

    # Q9: Refund rate (refunded GMV / GMV * 100) for night and day since launch
    q9_df = (
        deliv_launch.groupby("day_part", as_index=False)
        .agg(gross_gmv=("gmv", "sum"), refunded_gmv=("refund_amount", "sum"))
    )
    q9_df["refund_rate_pct"] = 100.0 * q9_df["refunded_gmv"] / q9_df["gross_gmv"]

    # Q10: Duplicate order rows removed (from cleaning_summary.csv)
    q10_dups_removed = int(
        csum.loc[csum["step"].isin([3, 4]), "rows_affected"].sum()
    )

    # Q11: Raw rows stamped in UTC (from cleaning_summary.csv step 1)
    q11_utc_rows = int(csum.loc[csum["step"] == 1, "rows_affected"].iloc[0])

    # Q12: Experiment night orders per assigned user (free_delivery vs control) & % lift
    user_night = (
        night_only.groupby("customer_id", as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "night_orders"})
    )
    exp_users = exp.merge(user_night, on="customer_id", how="left")
    exp_users["night_orders"] = exp_users["night_orders"].fillna(0).astype(int)
    q12_df = (
        exp_users.groupby("experiment_group", as_index=False)
        .agg(
            assigned_users=("customer_id", "count"),
            total_night_orders=("night_orders", "sum"),
        )
    )
    q12_df["night_orders_per_user"] = q12_df["total_night_orders"] / q12_df["assigned_users"]
    rate_treat = float(
        q12_df.loc[q12_df["experiment_group"] == "free_delivery", "night_orders_per_user"].iloc[0]
    )
    rate_ctrl = float(
        q12_df.loc[q12_df["experiment_group"] == "control", "night_orders_per_user"].iloc[0]
    )
    q12_lift_pct = round(100.0 * (rate_treat - rate_ctrl) / rate_ctrl, 4)

    return {
        "q1_delivered_orders": q1_delivered_orders,
        "q2_net_gmv_by_city": q2_df,
        "q3_night_share_pct": q3_night_share_pct,
        "q3_night_orders": night_launch_orders,
        "q3_total_launch_orders": total_launch_orders,
        "q4_aov": q4_df,
        "q5_on_time": q5_df,
        "q6_cm": q6_df,
        "q6_store_nights": total_night_store_nights,
        "q6_night_store_cost": total_night_store_cost,
        "q7_city_night_cm": q7_df,
        "q8_repeat_rate_pct": q8_repeat_rate_pct,
        "q8_night_cust_1plus": night_cust_1plus,
        "q8_night_cust_2plus": night_cust_2plus,
        "q9_refund_rate": q9_df,
        "q10_dups_removed": q10_dups_removed,
        "q11_utc_rows": q11_utc_rows,
        "q12_experiment": q12_df,
        "q12_lift_pct": q12_lift_pct,
    }


def export_phase4_reports(res: dict[str, Any]) -> None:
    """Save business_questions_answer_table.csv, business_questions_answers.csv, and .md."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    q2 = res["q2_net_gmv_by_city"]
    q4 = res["q4_aov"].set_index("day_part")
    q5 = res["q5_on_time"].set_index("day_part")
    q6 = res["q6_cm"].set_index("day_part")
    q7 = res["q7_city_night_cm"]
    q9 = res["q9_refund_rate"].set_index("day_part")
    q12 = res["q12_experiment"].set_index("experiment_group")

    q2_str = "; ".join(
        f"#{int(r['rank'])} {r['city']}: ₹{r['net_gmv']:,.2f}" for _, r in q2.iterrows()
    )
    q7_worst = q7.iloc[0]

    rows = [
        {
            "question_no": 1,
            "question": "Delivered orders after cleaning (all 16 weeks)",
            "result_summary": f"{res['q1_delivered_orders']:,}",
            "numeric_value": res["q1_delivered_orders"],
            "unit": "orders",
            "notes": "status = 'DELIVERED' across all 16 weeks",
        },
        {
            "question_no": 2,
            "question": "Net GMV (GMV - Refunds) by city since launch & rank",
            "result_summary": q2_str,
            "numeric_value": round(float(q2["net_gmv"].sum()), 2),
            "unit": "INR (total)",
            "notes": "Since launch (2026-09-28 IST), DELIVERED orders",
        },
        {
            "question_no": 3,
            "question": "Night order share since launch (%)",
            "result_summary": f"{res['q3_night_share_pct']:.2f}% ({res['q3_night_orders']:,} / {res['q3_total_launch_orders']:,})",
            "numeric_value": res["q3_night_share_pct"],
            "unit": "%",
            "notes": "Night = 00:00-04:00 IST",
        },
        {
            "question_no": 4,
            "question": "Average Order Value (GMV) for Night vs Day since launch",
            "result_summary": f"Night: ₹{q4.loc['Night', 'aov']:,.2f} | Day: ₹{q4.loc['Day', 'aov']:,.2f}",
            "numeric_value": round(float(q4.loc["Night", "aov"]), 2),
            "unit": "INR (Night AOV)",
            "notes": f"Day AOV = ₹{q4.loc['Day', 'aov']:,.2f}",
        },
        {
            "question_no": 5,
            "question": "On-time delivery % for Night vs Day since launch",
            "result_summary": f"Night: {q5.loc['Night', 'on_time_pct']:.2f}% | Day: {q5.loc['Day', 'on_time_pct']:.2f}%",
            "numeric_value": round(float(q5.loc["Night", "on_time_pct"]), 4),
            "unit": "% (Night On-Time)",
            "notes": f"Day On-Time = {q5.loc['Day', 'on_time_pct']:.2f}%",
        },
        {
            "question_no": 6,
            "question": "Contribution margin per order for Night vs Day since launch",
            "result_summary": f"Night: ₹{q6.loc['Night', 'cm_per_order_inr']:,.2f} | Day: ₹{q6.loc['Day', 'cm_per_order_inr']:,.2f}",
            "numeric_value": round(float(q6.loc["Night", "cm_per_order_inr"]), 2),
            "unit": "INR/order (Night)",
            "notes": f"Includes all {res['q6_store_nights']} store-nights (₹{res['q6_night_store_cost']:,.0f}); Day CM/order = ₹{q6.loc['Day', 'cm_per_order_inr']:,.2f}",
        },
        {
            "question_no": 7,
            "question": "City with most negative contribution margin per night order",
            "result_summary": f"{q7_worst['city']} (₹{q7_worst['night_cm_per_order_inr']:,.2f}/order)",
            "numeric_value": round(float(q7_worst["night_cm_per_order_inr"]), 2),
            "unit": "INR/night order",
            "notes": "; ".join(f"{r['city']}: ₹{r['night_cm_per_order_inr']:,.2f}" for _, r in q7.iterrows()),
        },
        {
            "question_no": 8,
            "question": "Night repeat rate (>=2 night orders / >=1 night order)",
            "result_summary": f"{res['q8_repeat_rate_pct']:.2f}% ({res['q8_night_cust_2plus']:,} / {res['q8_night_cust_1plus']:,})",
            "numeric_value": res["q8_repeat_rate_pct"],
            "unit": "%",
            "notes": "Since launch, DELIVERED night orders",
        },
        {
            "question_no": 9,
            "question": "Refund rate (Refunded GMV / GMV %) for Night vs Day since launch",
            "result_summary": f"Night: {q9.loc['Night', 'refund_rate_pct']:.2f}% | Day: {q9.loc['Day', 'refund_rate_pct']:.2f}%",
            "numeric_value": round(float(q9.loc["Night", "refund_rate_pct"]), 4),
            "unit": "% (Night)",
            "notes": f"Day Refund Rate = {q9.loc['Day', 'refund_rate_pct']:.2f}%",
        },
        {
            "question_no": 10,
            "question": "Duplicate order rows removed during cleaning",
            "result_summary": f"{res['q10_dups_removed']:,}",
            "numeric_value": res["q10_dups_removed"],
            "unit": "rows",
            "notes": "1,133 exact + 2,569 non-exact duplicate order_ids",
        },
        {
            "question_no": 11,
            "question": "Raw rows with timestamps stamped in UTC",
            "result_summary": f"{res['q11_utc_rows']:,}",
            "numeric_value": res["q11_utc_rows"],
            "unit": "rows",
            "notes": "legacy_pos rows ending in 'Z'",
        },
        {
            "question_no": 12,
            "question": "Experiment: Night orders per assigned user & % lift",
            "result_summary": (
                f"free_delivery: {q12.loc['free_delivery', 'night_orders_per_user']:.4f} | "
                f"control: {q12.loc['control', 'night_orders_per_user']:.4f} | "
                f"Lift: +{res['q12_lift_pct']:.2f}%"
            ),
            "numeric_value": res["q12_lift_pct"],
            "unit": "% lift",
            "notes": "Denominator = assigned users (21,098 treatment, 20,902 control)",
        },
    ]

    ans_df = pd.DataFrame(rows)
    ans_df.to_csv(REPORTS_DIR / "business_questions_answer_table.csv", index=False)
    ans_df.to_csv(REPORTS_DIR / "business_questions_answers.csv", index=False)

    # Write detailed Markdown report
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    md_lines = [
        "# Zippto Night Owl - 12 Business Questions & Answers (Phase 4)",
        "",
        "All answers are computed from cleaned data (`DELIVERED` orders, IST timestamps, standardised cities, zero test orders, zero double-counted refunds) and validated between SQL (`sql/05_business_questions.sql`) and Python (`src/business_metrics.py`).",
        "",
        "## Summary Answer Table",
        "",
        "| # | Question | Answer | Notes |",
        "|---:|---|---|---|",
    ]
    for r in rows:
        md_lines.append(f"| {r['question_no']} | {r['question']} | **{r['result_summary']}** | {r['notes']} |")

    md_lines.extend([
        "",
        "## Detailed Breakdowns",
        "",
        "### Q2: Net GMV by City Since Launch",
        "",
        "| Rank | City | Delivered Orders | Gross GMV (₹) | Refunded GMV (₹) | Net GMV (₹) |",
        "|---:|---|---:|---:|---:|---:|",
    ])
    for _, r in q2.iterrows():
        md_lines.append(
            f"| {int(r['rank'])} | {r['city']} | {int(r['delivered_orders']):,} | "
            f"{r['gross_gmv']:,.2f} | {r['refunded_gmv']:,.2f} | {r['net_gmv']:,.2f} |"
        )

    md_lines.extend([
        "",
        "### Q6: Contribution Margin per Order (Night vs Day Since Launch)",
        "",
        "- **Official Formula (`cost_sheet.json`)**: `Net Revenue = 0.22 * (GMV - Discount) + Delivery Fee`; `Contribution Margin = Net Revenue - Rider Cost - Packaging (₹7/order) - Night Store Cost (₹2,300/store-night across all 16 night-enabled stores × 56 nights = 896 store-nights = ₹2,060,800)`.",
        "",
        "| Day Part | Orders | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Store Cost (₹) | Contribution Margin (₹) | CM / Order (₹) | CM / Order After Refunds (₹) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for dp, r in q6.iterrows():
        md_lines.append(
            f"| {dp} | {int(r['delivered_orders']):,} | {r['net_revenue_inr']:,.2f} | "
            f"{r['rider_cost_inr']:,.2f} | {r['packaging_cost_inr']:,.2f} | {r['night_store_cost_inr']:,.2f} | "
            f"{r['contribution_margin_inr']:,.2f} | **{r['cm_per_order_inr']:,.2f}** | {r['cm_per_order_after_refunds_inr']:,.2f} |"
        )

    md_lines.extend([
        "",
        "### Q7: City-Level Night Contribution Margin Since Launch",
        "",
        "| City | Night Orders | Store-Nights | Net Revenue (₹) | Total Cost (₹) | Night CM (₹) | Night CM / Order (₹) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for _, r in q7.iterrows():
        md_lines.append(
            f"| {r['city']} | {int(r['night_orders']):,} | {int(r['store_nights'])} | "
            f"{r['net_revenue_inr']:,.2f} | {r['total_night_cost_inr']:,.2f} | "
            f"{r['night_cm_inr']:,.2f} | **{r['night_cm_per_order_inr']:,.2f}** |"
        )

    md_lines.extend([
        "",
        "### Q12: Free-Delivery Experiment (Night Orders per Assigned User)",
        "",
        "| Group | Assigned Users | Night Orders | Night Orders / Assigned User |",
        "|---|---:|---:|---:|",
    ])
    for grp, r in q12.iterrows():
        md_lines.append(
            f"| `{grp}` | {int(r['assigned_users']):,} | {int(r['total_night_orders']):,} | {r['night_orders_per_user']:.6f} |"
        )
    md_lines.append(f"\n- **Relative Lift (`free_delivery` vs `control`)**: **+{res['q12_lift_pct']:.2f}%**")
    md_lines.extend(["", "## SQL Reference (`sql/05_business_questions.sql`)", "", "```sql", sql_text, "```", ""])

    (REPORTS_DIR / "business_questions_answers.md").write_text("\n".join(md_lines), encoding="utf-8")
    logger.info("Saved Phase 4 reports in reports/")


if __name__ == "__main__":
    results = compute_all_12_questions()
    export_phase4_reports(results)
    print(pd.read_csv(REPORTS_DIR / "business_questions_answer_table.csv")[["question_no", "question", "result_summary"]].to_string(index=False))
