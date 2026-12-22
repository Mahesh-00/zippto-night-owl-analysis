"""
Customer Behaviour Analysis for Zippto Night Owl.

Compares daytime ordering behaviour (since launch) between:
- Night Customers: placed >= 1 delivered night order since launch
- Day-Only Customers: placed >= 1 delivered day order since launch, 0 night orders

Also computes night repeat distribution (1, 2, 3, 4+ night orders).
Clearly distinguishes observed association from causation.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"


def run_customer_analysis() -> dict[str, Any]:
    """Run customer behaviour & repeat-order analysis and save CSVs."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)
    deliv_sl = orders[(orders["status"] == "DELIVERED") & (orders["is_since_launch"] == True)].copy()

    night_custs = set(deliv_sl.loc[deliv_sl["is_night_order"] == True, "customer_id"].unique())
    day_sl = deliv_sl[deliv_sl["is_night_order"] == False].copy()

    # Active customers since launch
    active_custs = deliv_sl[["customer_id", "city"]].drop_duplicates("customer_id").copy()
    active_custs["segment"] = np.where(
        active_custs["customer_id"].isin(night_custs),
        "Night Customers (>=1 Night Order)",
        "Day-Only Customers (0 Night Orders)",
    )

    day_agg = (
        day_sl.groupby("customer_id", as_index=False)
        .agg(day_orders=("order_id", "count"), day_gmv=("gmv", "sum"))
    )
    cust_df = active_custs.merge(day_agg, on="customer_id", how="left")
    cust_df["day_orders"] = cust_df["day_orders"].fillna(0).astype(int)
    cust_df["day_gmv"] = cust_df["day_gmv"].fillna(0.0)
    cust_df["day_repeat"] = (cust_df["day_orders"] >= 2).astype(int)

    seg_summary = (
        cust_df.groupby("segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_day_orders_per_customer=("day_orders", "mean"),
            avg_day_gmv_per_customer=("day_gmv", "mean"),
            day_repeat_rate_pct=("day_repeat", lambda s: float(s.mean() * 100.0)),
        )
    )
    _, p_day_ord = stats.ttest_ind(
        cust_df.loc[cust_df["segment"].str.startswith("Night"), "day_orders"],
        cust_df.loc[cust_df["segment"].str.startswith("Day-Only"), "day_orders"],
        equal_var=False,
    )

    # Night repeat distribution
    night_only = deliv_sl[deliv_sl["is_night_order"] == True]
    n_counts = night_only.groupby("customer_id")["order_id"].count()
    dist = pd.DataFrame({"night_orders": n_counts})
    dist["bucket"] = pd.cut(
        dist["night_orders"],
        bins=[0, 1, 2, 3, 5, 1000],
        labels=["1 order", "2 orders", "3 orders", "4-5 orders", "6+ orders"],
    )
    repeat_dist = (
        dist.groupby("bucket", as_index=False, observed=False)
        .agg(customers=("night_orders", "count"))
    )
    repeat_dist["share_pct"] = 100.0 * repeat_dist["customers"] / repeat_dist["customers"].sum()

    seg_summary.to_csv(REPORTS_DIR / "customer_daytime_comparison.csv", index=False)
    repeat_dist.to_csv(REPORTS_DIR / "customer_night_repeat_dist.csv", index=False)
    logger.info("Customer analysis complete (p_day_orders=%.4g)", p_day_ord)
    return {
        "segment_summary": seg_summary,
        "repeat_dist": repeat_dist,
        "p_day_orders": float(p_day_ord),
    }


if __name__ == "__main__":
    res = run_customer_analysis()
    print(res["segment_summary"].to_string(index=False))
    print("\n", res["repeat_dist"].to_string(index=False))
