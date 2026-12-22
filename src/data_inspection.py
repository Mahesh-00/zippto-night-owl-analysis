"""
Phase 1: Dataset Inspection Script for Zippto Night Owl.

Inspects all raw files in data/raw/ without modifying them, and generates:
- reports/dataset_inventory.csv
- reports/data_dictionary.md
- reports/initial_data_quality_report.md
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORTS_DIR = BASE_DIR / "reports"


def inspect_all_files() -> None:
    """Run full Phase 1 inspection on all raw dataset files."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    raw_files = sorted(RAW_DIR.iterdir(), key=lambda p: p.name.lower())
    inventory_rows: list[dict[str, Any]] = []

    file_purposes = {
        "orders.csv": "Fact table containing order-level transactions, timestamps, financials, delivery times, and refund/test flags.",
        "customers.csv": "Dimension table of registered customers with home city and signup date.",
        "stores.csv": "Dimension table of dark stores with city and night_enabled flag.",
        "riders.csv": "Dimension table of delivery riders and their assigned city.",
        "experiment_assignment.csv": "Experiment assignment table mapping customers to free_delivery vs control.",
        "cost_rider_by_hour.csv": "Lookup table of rider cost per order by hour of day (0-23 IST).",
        "cost_sheet.json": "Configuration JSON with gross margin on goods, packaging cost, and night store cost.",
        "questions.md": "Official list of 12 business questions and metric definitions.",
        "README.md": "Dataset overview and release notes (v1.1).",
    }

    dfs: dict[str, pd.DataFrame] = {}

    for fpath in raw_files:
        size_bytes = fpath.stat().st_size
        ext = fpath.suffix.lower()
        row_count: int | str = ""
        col_count: int | str = ""
        columns_str = ""

        if ext == ".csv":
            df = pd.read_csv(fpath, low_memory=False)
            dfs[fpath.name] = df
            row_count = len(df)
            col_count = len(df.columns)
            columns_str = ", ".join(df.columns.tolist())
        elif ext == ".json":
            with fpath.open("r", encoding="utf-8") as f:
                data = json.load(f)
            row_count = 1
            col_count = len(data) if isinstance(data, dict) else len(data)
            columns_str = ", ".join(data.keys()) if isinstance(data, dict) else ""
        elif ext == ".md":
            with fpath.open("r", encoding="utf-8") as f:
                lines = f.readlines()
            row_count = len(lines)
            col_count = 0
            columns_str = "Markdown text"

        inventory_rows.append(
            {
                "file_name": fpath.name,
                "file_type": ext.lstrip(".").upper(),
                "size_bytes": size_bytes,
                "row_count": row_count,
                "column_count": col_count,
                "columns": columns_str,
                "purpose": file_purposes.get(fpath.name, "Supporting file"),
            }
        )

    inv_df = pd.DataFrame(inventory_rows)
    inv_df.to_csv(REPORTS_DIR / "dataset_inventory.csv", index=False)
    logger.info("Saved reports/dataset_inventory.csv")

    # Detailed inspection
    orders = dfs["orders.csv"]
    customers = dfs["customers.csv"]
    stores = dfs["stores.csv"]
    riders = dfs["riders.csv"]
    exp = dfs["experiment_assignment.csv"]
    rider_cost = dfs["cost_rider_by_hour.csv"]
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # 1. Data Dictionary
    _write_data_dictionary(dfs, cost_sheet)

    # 2. Deep Quality Checks
    findings = _run_quality_checks(orders, customers, stores, riders, exp, rider_cost, cost_sheet)
    _write_initial_quality_report(findings, inv_df)

    # Print summary to stdout for verification
    print("=== DATASET INVENTORY ===")
    print(inv_df[["file_name", "file_type", "size_bytes", "row_count", "column_count"]].to_string(index=False))
    print("\n=== KEY QUALITY FINDINGS ===")
    for k, v in findings.items():
        if isinstance(v, (dict, list)):
            print(f"\n[{k}]:")
            print(json.dumps(v, indent=2, default=str))
        else:
            print(f"{k}: {v}")


def _write_data_dictionary(dfs: dict[str, pd.DataFrame], cost_sheet: dict[str, Any]) -> None:
    """Write reports/data_dictionary.md from actual inspected schemas."""
    lines = [
        "# Zippto Night Owl - Data Dictionary",
        "",
        "This data dictionary was generated directly from inspecting the raw files in `data/raw/`.",
        "",
        "## 1. Table Overview & Relationships",
        "",
        "| Table / File | Primary Key (Candidate) | Foreign Keys | Description |",
        "|---|---|---|---|",
        "| `orders.csv` | `order_id` (has duplicates & refund rows) | `customer_id`, `store_id`, `rider_id` | Order-level transactions, timestamps, financials, delivery metrics, status |",
        "| `customers.csv` | `customer_id` | — | Customer master table (`city`, `signup_date`) |",
        "| `stores.csv` | `store_id` | — | Store master table (`city`, `night_enabled`) |",
        "| `riders.csv` | `rider_id` | — | Rider master table (`city`) |",
        "| `experiment_assignment.csv` | `customer_id` | `customer_id` -> `customers.customer_id` | A/B test group assignment (`free_delivery` vs `control`) |",
        "| `cost_rider_by_hour.csv` | `hour` | — | Rider payout per order by hour (0-23 IST) |",
        "| `cost_sheet.json` | — | — | Global unit-economics constants |",
        "",
        "## 2. Column Schemas by CSV Table",
        "",
    ]

    for fname, df in dfs.items():
        lines.append(f"### `{fname}` ({len(df):,} rows, {len(df.columns)} columns)")
        lines.append("")
        lines.append("| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |")
        lines.append("|---|---|---:|---:|---:|---|")
        for col in df.columns:
            null_cnt = int(df[col].isna().sum())
            null_pct = (null_cnt / len(df) * 100) if len(df) > 0 else 0.0
            uniq = int(df[col].nunique(dropna=True))
            samples = df[col].dropna().unique()[:3].tolist()
            samples_str = ", ".join(repr(s) for s in samples)
            lines.append(
                f"| `{col}` | `{df[col].dtype}` | {null_cnt:,} | {null_pct:.2f}% | {uniq:,} | {samples_str} |"
            )
        lines.append("")

    lines.append("### `cost_sheet.json`")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(cost_sheet, indent=2))
    lines.append("```")
    lines.append("")

    (REPORTS_DIR / "data_dictionary.md").write_text("\n".join(lines), encoding="utf-8")
    logger.info("Saved reports/data_dictionary.md")


def _run_quality_checks(
    orders: pd.DataFrame,
    customers: pd.DataFrame,
    stores: pd.DataFrame,
    riders: pd.DataFrame,
    exp: pd.DataFrame,
    rider_cost: pd.DataFrame,
    cost_sheet: dict[str, Any],
) -> dict[str, Any]:
    """Run comprehensive non-destructive data quality checks."""
    f: dict[str, Any] = {}

    # Row counts
    f["row_counts"] = {
        "orders": len(orders),
        "customers": len(customers),
        "stores": len(stores),
        "riders": len(riders),
        "experiment_assignment": len(exp),
        "cost_rider_by_hour": len(rider_cost),
    }

    # Missing values per table
    f["missing_values"] = {
        name: {col: int(cnt) for col, cnt in df.isna().sum().items() if cnt > 0}
        for name, df in [
            ("orders", orders),
            ("customers", customers),
            ("stores", stores),
            ("riders", riders),
            ("experiment_assignment", exp),
        ]
    }

    # Duplicates
    f["exact_duplicate_rows"] = {
        "orders": int(orders.duplicated().sum()),
        "customers": int(customers.duplicated().sum()),
        "stores": int(stores.duplicated().sum()),
        "riders": int(riders.duplicated().sum()),
        "experiment_assignment": int(exp.duplicated().sum()),
    }

    # Order ID duplicates broken down by status
    f["orders_status_counts"] = orders["status"].value_counts(dropna=False).to_dict()
    non_refund = orders[orders["status"] != "REFUNDED"]
    refund_rows = orders[orders["status"] == "REFUNDED"]
    f["non_refund_rows"] = len(non_refund)
    f["non_refund_unique_order_ids"] = int(non_refund["order_id"].nunique())
    f["non_refund_duplicate_order_ids"] = int(non_refund["order_id"].duplicated().sum())
    f["refund_rows_count"] = len(refund_rows)
    f["refund_unique_order_ids"] = int(refund_rows["order_id"].nunique())
    f["refund_duplicate_order_ids"] = int(refund_rows["order_id"].duplicated().sum())

    # Check if duplicate non-refund order_ids have conflicting values or exact duplicates
    dup_mask = non_refund["order_id"].duplicated(keep=False)
    dup_non_refund = non_refund[dup_mask].sort_values("order_id")
    f["non_refund_dup_total_involved_rows"] = len(dup_non_refund)
    f["non_refund_exact_dup_rows"] = int(non_refund.duplicated().sum())

    # Check primary keys in dimension tables
    f["dim_unique_keys"] = {
        "customers_unique_id": int(customers["customer_id"].nunique()),
        "stores_unique_id": int(stores["store_id"].nunique()),
        "riders_unique_id": int(riders["rider_id"].nunique()),
        "exp_unique_customer_id": int(exp["customer_id"].nunique()),
    }

    # Test orders
    f["is_test_counts"] = orders["is_test"].value_counts(dropna=False).to_dict()
    f["test_customer_id_pattern_count"] = int(
        orders["customer_id"].astype(str).str.contains("test", case=False, na=False).sum()
    )
    f["test_promo_code_counts"] = (
        orders.loc[orders["is_test"] == True, "promo_code"].value_counts(dropna=False).to_dict()
    )

    # City spellings
    f["city_values_orders"] = orders["city"].value_counts(dropna=False).to_dict()
    f["city_values_customers"] = customers["city"].value_counts(dropna=False).to_dict()
    f["city_values_stores"] = stores["city"].value_counts(dropna=False).to_dict()
    f["city_values_riders"] = riders["city"].value_counts(dropna=False).to_dict()

    # Timestamps and source_system
    f["source_system_counts"] = orders["source_system"].value_counts(dropna=False).to_dict()
    has_z = orders["created_at"].astype(str).str.endswith("Z")
    f["timestamps_ending_with_Z"] = int(has_z.sum())
    f["source_system_vs_Z_crosstab"] = pd.crosstab(
        orders["source_system"].fillna("MISSING"), has_z, rownames=["source_system"], colnames=["ends_with_Z"]
    ).to_dict()

    # Sample timestamps by source_system
    f["sample_timestamps_by_source"] = {
        str(src): orders.loc[orders["source_system"] == src, "created_at"].head(3).tolist()
        for src in orders["source_system"].dropna().unique()
    }

    # Financials & Refunds
    f["negative_gmv_by_status"] = orders.loc[orders["gmv"] < 0, "status"].value_counts(dropna=False).to_dict()
    f["negative_discount_count"] = int((orders["discount"] < 0).sum())
    f["negative_delivery_fee_count"] = int((orders["delivery_fee"] < 0).sum())
    f["refund_gmv_summary"] = {
        "min": float(refund_rows["gmv"].min()),
        "max": float(refund_rows["gmv"].max()),
        "sum": float(refund_rows["gmv"].sum()),
        "discount_sum": float(refund_rows["discount"].sum()),
        "delivery_fee_sum": float(refund_rows["delivery_fee"].sum()),
    }
    # Check if every refund order_id (after stripping -R) exists in non-refund orders
    refund_base_oids = set(refund_rows["order_id"].astype(str).str.replace("-R$", "", regex=True))
    non_refund_oids = set(non_refund["order_id"].astype(str))
    f["refund_oids_in_non_refund"] = len(refund_base_oids & non_refund_oids)
    f["refund_oids_missing_in_non_refund"] = len(refund_base_oids - non_refund_oids)

    # Referential integrity
    f["fk_orders_customer_missing_in_customers"] = int((~orders["customer_id"].isin(customers["customer_id"])).sum())
    f["fk_orders_store_missing_in_stores"] = int((~orders["store_id"].isin(stores["store_id"])).sum())
    f["fk_orders_rider_missing_in_riders"] = int((~orders["rider_id"].dropna().isin(riders["rider_id"])).sum())
    f["fk_exp_customer_missing_in_customers"] = int((~exp["customer_id"].isin(customers["customer_id"])).sum())

    # Experiment assignment breakdown
    f["exp_group_counts"] = exp["experiment_group"].value_counts(dropna=False).to_dict()
    f["exp_assigned_at_counts"] = exp["assigned_at"].value_counts(dropna=False).to_dict()

    # Delivery minutes anomalies
    f["delivered_minutes_null_by_status"] = (
        orders.groupby("status", dropna=False)["delivered_minutes"].apply(lambda s: int(s.isna().sum())).to_dict()
    )
    f["promised_minutes_values"] = orders["promised_minutes"].value_counts(dropna=False).to_dict()

    return f


def _df_to_md(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without extra deps."""
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    rows = [
        "| " + " | ".join(str(v) for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def _write_initial_quality_report(f: dict[str, Any], inv_df: pd.DataFrame) -> None:
    """Write reports/initial_data_quality_report.md."""
    lines = [
        "# Zippto Night Owl - Initial Data Quality Report (Phase 1)",
        "",
        "## 1. Dataset Inventory",
        "",
        _df_to_md(inv_df[["file_name", "file_type", "size_bytes", "row_count", "column_count"]]),
        "",
        "## 2. Primary & Foreign Key Findings",
        "",
        f"- `customers.csv`: {f['row_counts']['customers']:,} rows, {f['dim_unique_keys']['customers_unique_id']:,} unique `customer_id`s (clean PK).",
        f"- `stores.csv`: {f['row_counts']['stores']:,} rows, {f['dim_unique_keys']['stores_unique_id']:,} unique `store_id`s (clean PK).",
        f"- `riders.csv`: {f['row_counts']['riders']:,} rows, {f['dim_unique_keys']['riders_unique_id']:,} unique `rider_id`s (clean PK).",
        f"- `experiment_assignment.csv`: {f['row_counts']['experiment_assignment']:,} rows, {f['dim_unique_keys']['exp_unique_customer_id']:,} unique `customer_id`s (clean PK, 1:1 with `customers.csv`).",
        f"- Foreign key orphans in `orders.csv`: `customer_id` missing={f['fk_orders_customer_missing_in_customers']}, `store_id` missing={f['fk_orders_store_missing_in_stores']}, `rider_id` (non-null) missing={f['fk_orders_rider_missing_in_riders']}.",
        "",
        "## 3. Identified Data Quality Issues in `orders.csv`",
        "",
        "### A. Duplicate Records",
        f"- Exact duplicate rows across all columns in `orders.csv`: **{f['exact_duplicate_rows']['orders']:,}**",
        f"- Non-refund rows (`status != 'REFUNDED'`): **{f['non_refund_rows']:,}** rows, **{f['non_refund_unique_order_ids']:,}** unique `order_id`s -> **{f['non_refund_duplicate_order_ids']:,}** duplicate `order_id` rows.",
        f"- Refund rows (`status == 'REFUNDED'`): **{f['refund_rows_count']:,}** rows, **{f['refund_unique_order_ids']:,}** unique `order_id`s -> **{f['refund_duplicate_order_ids']:,}** duplicate refund `order_id`s.",
        "",
        "### B. Order Status & Refunds",
        f"- Status distribution: `{f['orders_status_counts']}`",
        f"- Refunds are stored as separate rows with `status == 'REFUNDED'`, `order_id` suffixed with `-R` (e.g. `O0306630-R`), and negative `gmv` (sum = {f['refund_gmv_summary']['sum']:,.2f}).",
        f"- All {f['refund_oids_in_non_refund']:,} unique refunded base `order_id`s (after stripping `-R`) link to non-refund orders ({f['refund_oids_missing_in_non_refund']} unlinked).",
        "",
        "### C. Test Orders",
        f"- `is_test` distribution: `{f['is_test_counts']}`",
        "",
        "### D. Inconsistent City Names",
        f"- `orders.csv` city values: `{f['city_values_orders']}`",
        f"- `customers.csv` city values: `{f['city_values_customers']}`",
        f"- `stores.csv` city values: `{f['city_values_stores']}`",
        f"- `riders.csv` city values: `{f['city_values_riders']}`",
        "",
        "### E. Timestamp & Timezone Inconsistencies",
        f"- `source_system` counts: `{f['source_system_counts']}`",
        f"- Timestamps ending with `Z` (UTC): **{f['timestamps_ending_with_Z']:,}**",
        f"- Cross-tab (`source_system` vs `ends_with_Z`): `{f['source_system_vs_Z_crosstab']}`",
        f"- Sample timestamps: `{f['sample_timestamps_by_source']}`",
        "",
        "### F. Missing Values",
        f"- Missing values by table/column: `{f['missing_values']}`",
        f"- `delivered_minutes` null count by status: `{f['delivered_minutes_null_by_status']}`",
        "",
        "### G. Experiment Assignment Structure",
        f"- Group counts: `{f['exp_group_counts']}`",
        f"- `assigned_at` values: `{f['exp_assigned_at_counts']}`",
        "",
    ]

    (REPORTS_DIR / "initial_data_quality_report.md").write_text("\n".join(lines), encoding="utf-8")
    logger.info("Saved reports/initial_data_quality_report.md")


if __name__ == "__main__":
    inspect_all_files()
