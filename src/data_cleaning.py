"""
Phase 2: Reproducible Data Cleaning Pipeline for Zippto Night Owl.

Reads raw data from data/raw/ (never modifying raw files) and produces:
- data/processed/cleaned_orders.csv
- data/processed/clean_refunds.csv
- data/processed/clean_customers.csv
- data/processed/clean_stores.csv
- data/processed/clean_riders.csv
- data/processed/clean_experiment_assignments.csv
- reports/cleaning_summary.csv
- reports/duplicate_resolution_log.csv
- reports/data_cleaning_report.md
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"

LAUNCH_TS_IST = pd.Timestamp("2026-09-28 00:00:00")
WEEK_START_IST = pd.Timestamp("2026-08-03 00:00:00")

CITY_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


def standardize_city(series: pd.Series) -> pd.Series:
    """Standardise city names by stripping whitespace, lowercasing, and mapping aliases."""
    cleaned = series.astype(str).str.strip().str.lower().map(CITY_MAP)
    unmapped = series[cleaned.isna()]
    if not unmapped.empty:
        raise ValueError(f"Unmapped city values found: {unmapped.unique().tolist()}")
    return cleaned


def convert_timestamps_to_ist(df: pd.DataFrame) -> tuple[pd.Series, int]:
    """
    Convert mixed UTC (legacy_pos, ending with 'Z') and IST (app) timestamps to naive IST.

    Returns (created_at_ist_series, utc_row_count).
    """
    raw_ts = df["created_at"].astype(str)
    is_utc = raw_ts.str.endswith("Z") | (df["source_system"] == "legacy_pos")
    utc_count = int(is_utc.sum())

    ts_ist = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    if utc_count > 0:
        ts_ist.loc[is_utc] = (
            pd.to_datetime(raw_ts.loc[is_utc], utc=True)
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )
    if (~is_utc).any():
        ts_ist.loc[~is_utc] = pd.to_datetime(raw_ts.loc[~is_utc], utc=False)

    if ts_ist.isna().any():
        raise ValueError(f"Failed to parse {int(ts_ist.isna().sum())} timestamps.")
    return ts_ist, utc_count


def run_cleaning_pipeline() -> dict[str, Any]:
    """Execute the full Phase 2 data cleaning pipeline and return summary stats."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv")
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DIR / "riders.csv")
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv")

    summary_steps: list[dict[str, Any]] = []
    df = orders_raw.copy()
    initial_rows = len(df)
    logger.info("Loaded raw orders: %d rows", initial_rows)

    # Step 1: Preserve raw timestamp and convert to IST
    df["created_at_raw"] = df["created_at"]
    df["created_at_ist"], utc_rows_count = convert_timestamps_to_ist(df)
    summary_steps.append(
        {
            "step": 1,
            "issue": "Mixed UTC and IST timestamps",
            "rows_affected": utc_rows_count,
            "cleaning_method": "Converted legacy_pos ('Z' UTC) timestamps to Asia/Kolkata (+05:30) IST; preserved raw timestamp in created_at_raw.",
            "rows_before": len(df),
            "rows_after": len(df),
        }
    )

    # Step 2: Standardise city names
    df["city_raw"] = df["city"]
    df["city"] = standardize_city(df["city"])
    city_changed_count = int((df["city_raw"] != df["city"]).sum())
    summary_steps.append(
        {
            "step": 2,
            "issue": "Inconsistent city spellings & trailing spaces",
            "rows_affected": city_changed_count,
            "cleaning_method": "Mapped aliases (Bangalore/BLR/bengaluru -> Bengaluru, Bombay/mumbai -> Mumbai, Gurgaon/gurugram -> Gurugram, Hyd/hyderabad -> Hyderabad).",
            "rows_before": len(df),
            "rows_after": len(df),
        }
    )

    # Step 3: Remove exact duplicate rows (on raw columns)
    rows_before_exact = len(df)
    exact_dup_mask = orders_raw.duplicated(keep="first")
    exact_dup_count = int(exact_dup_mask.sum())
    df = df.loc[~exact_dup_mask].copy()
    summary_steps.append(
        {
            "step": 3,
            "issue": "Exact duplicate rows across all raw columns",
            "rows_affected": exact_dup_count,
            "cleaning_method": "Removed exact duplicate rows keeping first occurrence.",
            "rows_before": rows_before_exact,
            "rows_after": len(df),
        }
    )

    # Step 4: Investigate and resolve remaining duplicate order_ids (e.g., app vs legacy_pos, city spelling variants)
    rows_before_oid_dup = len(df)
    # Prefer 'app' over 'legacy_pos' deterministically, then keep first
    df["_source_priority"] = df["source_system"].map({"app": 0, "legacy_pos": 1}).fillna(2)
    df = df.sort_values(["order_id", "_source_priority", "created_at_ist"]).reset_index(drop=True)

    dup_oid_mask = df.duplicated(subset=["order_id"], keep=False)
    dup_subset = df.loc[dup_oid_mask].copy()

    # Verify zero conflicts on core business columns among duplicate order_ids
    conflict_cols = [
        "customer_id", "store_id", "rider_id", "city", "created_at_ist",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes", "is_test",
    ]
    conflicts = {}
    for col in conflict_cols:
        n_conf = int(dup_subset.groupby("order_id")[col].nunique(dropna=False).gt(1).sum())
        if n_conf > 0:
            conflicts[col] = n_conf
    if conflicts:
        raise RuntimeError(f"Unresolved field conflicts in duplicate order_ids: {conflicts}")

    # Build duplicate resolution log for all duplicate order_ids (including exact & non-exact)
    kept_mask = ~df.duplicated(subset=["order_id"], keep="first")
    dup_subset["resolution_action"] = np.where(
        ~dup_subset.duplicated(subset=["order_id"], keep="first"), "KEPT", "REMOVED"
    )
    dup_subset["resolution_reason"] = (
        "Zero business-field conflicts after IST conversion and city standardisation; retained preferred source_system (app > legacy_pos)."
    )
    log_cols = [
        "order_id", "source_system", "city_raw", "city", "created_at_raw",
        "created_at_ist", "status", "gmv", "resolution_action", "resolution_reason",
    ]
    dup_subset[log_cols].to_csv(REPORTS_DIR / "duplicate_resolution_log.csv", index=False)

    oid_dup_removed = int((~kept_mask).sum())
    df = df.loc[kept_mask].drop(columns=["_source_priority"]).copy()
    total_dups_removed = exact_dup_count + oid_dup_removed

    summary_steps.append(
        {
            "step": 4,
            "issue": "Non-exact duplicate order_ids (app vs legacy_pos / city variants)",
            "rows_affected": oid_dup_removed,
            "cleaning_method": "Verified 0 business-field conflicts after IST + city normalisation; retained app over legacy_pos.",
            "rows_before": rows_before_oid_dup,
            "rows_after": len(df),
        }
    )

    # Step 5: Exclude test orders
    rows_before_test = len(df)
    test_mask = (df["is_test"] == True) | (df["customer_id"].astype(str).str.contains("TEST", case=False, na=False))
    test_count = int(test_mask.sum())
    df = df.loc[~test_mask].copy()
    summary_steps.append(
        {
            "step": 5,
            "issue": "Test / QA orders (is_test == True, C_TEST_QA)",
            "rows_affected": test_count,
            "cleaning_method": "Excluded all test orders from analytical dataset.",
            "rows_before": rows_before_test,
            "rows_after": len(df),
        }
    )

    # Step 6: Separate refund rows and link them to original orders
    rows_before_refund_sep = len(df)
    refund_mask = df["status"] == "REFUNDED"
    refunds_df = df.loc[refund_mask].copy()
    orders_df = df.loc[~refund_mask].copy()

    refunds_df["refund_order_id"] = refunds_df["order_id"]
    refunds_df["order_id"] = refunds_df["refund_order_id"].astype(str).str.replace("-R$", "", regex=True)
    refunds_df["refund_amount"] = refunds_df["gmv"].abs()
    refunds_df["refund_gmv_raw"] = refunds_df["gmv"]
    refunds_df["refund_created_at_ist"] = refunds_df["created_at_ist"]

    # Verify all refunds link to an order in orders_df
    unlinked = set(refunds_df["order_id"]) - set(orders_df["order_id"])
    if unlinked:
        raise RuntimeError(f"Found {len(unlinked)} unlinked refund orders!")

    # Aggregate refunds per order_id (in case of multiple partial refunds) and link to orders_df
    refund_agg = (
        refunds_df.groupby("order_id", as_index=False)
        .agg(
            refund_order_id=("refund_order_id", "first"),
            refund_amount=("refund_amount", "sum"),
            refund_created_at_ist=("refund_created_at_ist", "max"),
        )
    )
    orders_df = orders_df.merge(refund_agg, on="order_id", how="left")
    orders_df["is_refunded"] = orders_df["refund_amount"].notna()
    orders_df["refund_amount"] = orders_df["refund_amount"].fillna(0.0)

    summary_steps.append(
        {
            "step": 6,
            "issue": "Negative refund rows mixed into orders table",
            "rows_affected": len(refunds_df),
            "cleaning_method": "Separated REFUNDED rows (-R suffix) into clean_refunds.csv and linked refund_amount & is_refunded onto original orders.",
            "rows_before": rows_before_refund_sep,
            "rows_after": len(orders_df),
        }
    )

    # Step 7: Derived IST time & delivery features (preserving missing values appropriately)
    orders_df["order_date_ist"] = orders_df["created_at_ist"].dt.date
    orders_df["order_hour_ist"] = orders_df["created_at_ist"].dt.hour
    orders_df["day_part"] = np.where(orders_df["order_hour_ist"].isin([0, 1, 2, 3]), "Night", "Day")
    orders_df["is_night_order"] = orders_df["day_part"] == "Night"
    orders_df["is_since_launch"] = orders_df["created_at_ist"] >= LAUNCH_TS_IST
    orders_df["week_number"] = ((orders_df["created_at_ist"] - WEEK_START_IST).dt.days // 7) + 1

    # On-time flag: only defined for delivered orders (where delivered_minutes is non-null)
    orders_df["is_on_time"] = np.where(
        orders_df["status"] == "DELIVERED",
        orders_df["delivered_minutes"] <= orders_df["promised_minutes"],
        pd.NA,
    )
    orders_df["promo_code"] = orders_df["promo_code"].fillna("NONE")

    summary_steps.append(
        {
            "step": 7,
            "issue": "Missing promo_code and delivered_minutes on non-delivered orders",
            "rows_affected": int(orders_df["delivered_minutes"].isna().sum()),
            "cleaning_method": "Replaced missing promo_code with 'NONE'; preserved NaN in delivered_minutes for CANCELLED orders (never imputed 0).",
            "rows_before": len(orders_df),
            "rows_after": len(orders_df),
        }
    )

    # Save processed datasets
    orders_df.to_csv(PROCESSED_DIR / "cleaned_orders.csv", index=False)
    refunds_cols = [
        "refund_order_id", "order_id", "customer_id", "store_id", "rider_id",
        "city", "refund_created_at_ist", "created_at_raw", "source_system",
        "refund_amount", "refund_gmv_raw",
    ]
    refunds_df[refunds_cols].to_csv(PROCESSED_DIR / "clean_refunds.csv", index=False)

    # Clean & save dimension tables
    customers["city"] = standardize_city(customers["city"])
    customers["signup_date"] = pd.to_datetime(customers["signup_date"]).dt.date
    customers.to_csv(PROCESSED_DIR / "clean_customers.csv", index=False)

    stores["city"] = standardize_city(stores["city"])
    stores.to_csv(PROCESSED_DIR / "clean_stores.csv", index=False)

    riders["city"] = standardize_city(riders["city"])
    riders.to_csv(PROCESSED_DIR / "clean_riders.csv", index=False)

    exp["assigned_at"] = pd.to_datetime(exp["assigned_at"]).dt.date
    exp.to_csv(PROCESSED_DIR / "clean_experiment_assignments.csv", index=False)

    # Save cleaning summary CSV
    summary_df = pd.DataFrame(summary_steps)
    summary_df.to_csv(REPORTS_DIR / "cleaning_summary.csv", index=False)

    # Write data_cleaning_report.md
    delivered_count = int((orders_df["status"] == "DELIVERED").sum())
    cancelled_count = int((orders_df["status"] == "CANCELLED").sum())

    stats = {
        "raw_rows": initial_rows,
        "utc_rows_converted": utc_rows_count,
        "city_values_standardized": city_changed_count,
        "exact_duplicates_removed": exact_dup_count,
        "non_exact_oid_duplicates_removed": oid_dup_removed,
        "total_duplicates_removed": total_dups_removed,
        "test_orders_excluded": test_count,
        "refund_rows_separated": len(refunds_df),
        "cleaned_orders_total": len(orders_df),
        "cleaned_delivered_orders": delivered_count,
        "cleaned_cancelled_orders": cancelled_count,
        "min_ist_timestamp": str(orders_df["created_at_ist"].min()),
        "max_ist_timestamp": str(orders_df["created_at_ist"].max()),
        "unique_order_ids_in_cleaned": int(orders_df["order_id"].nunique()),
    }

    _write_cleaning_report(summary_df, stats)
    logger.info("Phase 2 cleaning complete: %s", stats)
    return stats


def _df_to_md(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = [
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def _write_cleaning_report(summary_df: pd.DataFrame, stats: dict[str, Any]) -> None:
    lines = [
        "# Zippto Night Owl - Data Cleaning Report (Phase 2)",
        "",
        "## 1. Cleaning Pipeline Summary",
        "",
        _df_to_md(summary_df),
        "",
        "## 2. Final Record Counts & Validation",
        "",
        f"- **Raw rows (`orders.csv`)**: {stats['raw_rows']:,}",
        f"- **UTC timestamps converted to IST**: {stats['utc_rows_converted']:,}",
        f"- **City values standardised**: {stats['city_values_standardized']:,}",
        f"- **Exact duplicate rows removed**: {stats['exact_duplicates_removed']:,}",
        f"- **Non-exact duplicate `order_id` rows removed (after IST + city normalisation)**: {stats['non_exact_oid_duplicates_removed']:,}",
        f"- **Total duplicate rows removed**: {stats['total_duplicates_removed']:,}",
        f"- **Test orders excluded (`is_test == True`)**: {stats['test_orders_excluded']:,}",
        f"- **Refund rows separated & linked (`clean_refunds.csv`)**: {stats['refund_rows_separated']:,}",
        f"- **Final `cleaned_orders.csv` rows**: {stats['cleaned_orders_total']:,} ({stats['unique_order_ids_in_cleaned']:,} unique `order_id`s)",
        f"  - `DELIVERED`: {stats['cleaned_delivered_orders']:,}",
        f"  - `CANCELLED`: {stats['cleaned_cancelled_orders']:,}",
        f"- **IST Date Range**: `{stats['min_ist_timestamp']}` to `{stats['max_ist_timestamp']}`",
        "",
        "## 3. Duplicate Investigation Finding",
        "",
        "All duplicate `order_id` pairs (`app` vs `legacy_pos`, `app` vs `app`, `legacy_pos` vs `legacy_pos`) were checked across all 13 business columns after converting UTC timestamps to IST and standardising city spellings. **Zero conflicting values** were found. We retained `app` over `legacy_pos` deterministically and logged every duplicate pair in `reports/duplicate_resolution_log.csv`.",
        "",
    ]
    (REPORTS_DIR / "data_cleaning_report.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run_cleaning_pipeline()
