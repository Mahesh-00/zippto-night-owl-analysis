"""
Safe, reproducible migration script: Local MySQL (zippto_night_owl) -> TiDB Cloud.

Features:
- Preserves schema (column types, PKs, FKs, CHECK constraints, indexes) from sql/02_create_tables.sql.
- Migrates parent tables before dependent child tables.
- Streams and inserts rows in configurable batches (preserving exact SQL types & NULLs).
- Safe to rerun with explicit --if-exists handling (replace | truncate | fail).
- Enforces TLS certificate + hostname verification for TiDB Cloud.
- Never modifies or deletes the local MySQL source database.
- Validates row counts, PK uniqueness, FK orphans, refund reconciliation, and order status counts.
"""

from __future__ import annotations

import argparse
import getpass
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, Table, text
from sqlalchemy.engine import Engine

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.database import (
    TIDB_DEFAULT_HOST,
    TIDB_DEFAULT_PORT,
    TIDB_DEFAULT_USER,
    get_database_engine,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_CA_PATH = r"C:\Users\TECH-GENIUSES\Documents\isrgrootx1.pem"
DEFAULT_DB_NAME = "zippto_night_owl"
DEFAULT_LOCAL_HOST = "localhost"
DEFAULT_LOCAL_PORT = "3307"
DEFAULT_LOCAL_USER = "root"

# Parent -> Child insertion order (respects Foreign Key constraints)
MIGRATION_ORDER: list[tuple[str, str, int]] = [
    ("customers", "customer_id", 42_000),
    ("stores", "store_id", 28),
    ("riders", "rider_id", 240),
    ("experiment_assignments", "customer_id", 42_000),
    ("cost_rider_by_hour", "hour_ist", 24),
    ("cost_sheet", "cost_id", 1),
    ("orders", "order_id", 325_642),
    ("refunds", "refund_order_id", 10_005),
]

# Child -> Parent order for safe DROP / TRUNCATE
REVERSE_ORDER: list[str] = [t for t, _, _ in reversed(MIGRATION_ORDER)]


def _resolve_password(env_vars: list[str], prompt_label: str) -> str:
    """Read password from environment variables or prompt securely via getpass."""
    for var in env_vars:
        val = os.getenv(var)
        if val is not None:
            return val
    return getpass.getpass(f"Enter password for {prompt_label}: ")


def _get_existing_tables(engine: Engine, db_name: str) -> set[str]:
    """Return the set of table names currently present in the target database."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = :db_name"
            ),
            {"db_name": db_name},
        ).fetchall()
    return {str(r[0]) for r in rows}


def prepare_target_schema(target_engine: Engine, db_name: str, if_exists: str) -> None:
    """
    Create or prepare the 8 tables in TiDB Cloud according to --if-exists policy.

    - fail: Abort if any of the 8 target tables already exist.
    - truncate: Keep existing schema; delete rows in child-to-parent order (creates schema if missing).
    - replace: Drop existing tables in child-to-parent order and recreate from sql/02_create_tables.sql.
    """
    expected_tables = {t for t, _, _ in MIGRATION_ORDER}
    existing = _get_existing_tables(target_engine, db_name) & expected_tables

    if existing and if_exists == "fail":
        raise RuntimeError(
            f"Target database '{db_name}' already has tables: {sorted(existing)}. "
            "Re-run with --if-exists replace or --if-exists truncate."
        )

    if existing and if_exists == "truncate":
        missing = expected_tables - existing
        if missing:
            raise RuntimeError(
                f"Cannot truncate: target database '{db_name}' is missing tables {sorted(missing)}. "
                "Use --if-exists replace to recreate the full schema."
            )
        logger.info("Truncating existing target tables in child-to-parent order...")
        with target_engine.begin() as conn:
            for tbl in REVERSE_ORDER:
                conn.execute(text(f"DELETE FROM `{tbl}`"))
        logger.info("Cleared all %d target tables.", len(REVERSE_ORDER))
        return

    # replace (or fresh target with no existing tables)
    sql_path = ROOT_DIR / "sql" / "02_create_tables.sql"
    raw_sql = sql_path.read_text(encoding="utf-8")
    lines = [ln for ln in raw_sql.splitlines() if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "\n".join(lines).split(";") if s.strip()]

    if existing:
        logger.info("Existing target tables found (%s); replacing schema from %s...", sorted(existing), sql_path.name)
    else:
        logger.info("Creating schema in TiDB Cloud from %s...", sql_path.name)

    with target_engine.begin() as conn:
        for stmt in statements:
            if stmt.upper().startswith("USE "):
                continue
            conn.execute(text(stmt))
    logger.info("Target schema ready (8 tables, PKs, FKs, constraints, indexes).")


def migrate_table(
    source_engine: Engine,
    target_engine: Engine,
    table_name: str,
    pk_col: str,
    batch_size: int,
) -> dict[str, Any]:
    """Stream rows from local MySQL in batches and insert into TiDB Cloud."""
    t0 = time.perf_counter()
    target_meta = MetaData()
    target_table = Table(table_name, target_meta, autoload_with=target_engine)

    migrated = 0
    with source_engine.connect() as src_conn:
        src_count = int(src_conn.execute(text(f"SELECT COUNT(*) FROM `{table_name}`")).scalar_one())
        result = src_conn.execution_options(stream_results=True).execute(
            text(f"SELECT * FROM `{table_name}` ORDER BY `{pk_col}`")
        )
        mappings = result.mappings()

        while True:
            batch = mappings.fetchmany(batch_size)
            if not batch:
                break
            rows = [dict(row) for row in batch]
            with target_engine.begin() as tgt_conn:
                tgt_conn.execute(target_table.insert(), rows)
            migrated += len(rows)
            if src_count > batch_size:
                logger.info("  [%s] %d / %d rows migrated...", table_name, migrated, src_count)

    elapsed = time.perf_counter() - t0
    logger.info("Migrated %-24s %8d rows in %.2fs", table_name, migrated, elapsed)
    return {"table": table_name, "source_rows": src_count, "migrated_rows": migrated, "seconds": round(elapsed, 2)}


def validate_migration(source_engine: Engine, target_engine: Engine) -> dict[str, Any]:
    """Validate row counts, PK uniqueness, FK orphans, refund reconciliation, and order statuses."""
    report: dict[str, Any] = {
        "row_counts": [],
        "pk_checks": [],
        "fk_orphans": {},
        "refund_reconciliation": {},
        "order_statuses": [],
        "passed": True,
    }

    with source_engine.connect() as src_conn, target_engine.connect() as tgt_conn:
        # 1. Row counts & PK uniqueness across all 8 tables
        for table_name, pk_col, expected_rows in MIGRATION_ORDER:
            src_cnt = int(src_conn.execute(text(f"SELECT COUNT(*) FROM `{table_name}`")).scalar_one())
            tgt_stats = tgt_conn.execute(
                text(f"SELECT COUNT(*), COUNT(DISTINCT `{pk_col}`) FROM `{table_name}`")
            ).fetchone()
            tgt_cnt = int(tgt_stats[0])
            tgt_distinct_pk = int(tgt_stats[1])

            count_ok = (tgt_cnt == expected_rows) and (tgt_cnt == src_cnt)
            pk_ok = tgt_cnt == tgt_distinct_pk
            if not (count_ok and pk_ok):
                report["passed"] = False

            report["row_counts"].append({
                "table": table_name,
                "expected": expected_rows,
                "source": src_cnt,
                "target": tgt_cnt,
                "match": count_ok,
            })
            report["pk_checks"].append({
                "table": table_name,
                "pk_col": pk_col,
                "total": tgt_cnt,
                "distinct_pk": tgt_distinct_pk,
                "unique": pk_ok,
            })

        # 2. Foreign-key orphan checks
        fk_queries = {
            "experiment_assignments -> customers": (
                "SELECT COUNT(*) FROM experiment_assignments e "
                "LEFT JOIN customers c ON e.customer_id = c.customer_id WHERE c.customer_id IS NULL"
            ),
            "orders -> customers": (
                "SELECT COUNT(*) FROM orders o "
                "LEFT JOIN customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL"
            ),
            "orders -> stores": (
                "SELECT COUNT(*) FROM orders o "
                "LEFT JOIN stores s ON o.store_id = s.store_id WHERE s.store_id IS NULL"
            ),
            "orders -> riders": (
                "SELECT COUNT(*) FROM orders o "
                "LEFT JOIN riders r ON o.rider_id = r.rider_id WHERE r.rider_id IS NULL"
            ),
            "orders -> cost_rider_by_hour": (
                "SELECT COUNT(*) FROM orders o "
                "LEFT JOIN cost_rider_by_hour h ON o.order_hour_ist = h.hour_ist WHERE h.hour_ist IS NULL"
            ),
            "refunds -> orders": (
                "SELECT COUNT(*) FROM refunds rf "
                "LEFT JOIN orders o ON rf.order_id = o.order_id WHERE o.order_id IS NULL"
            ),
            "refunds -> customers": (
                "SELECT COUNT(*) FROM refunds rf "
                "LEFT JOIN customers c ON rf.customer_id = c.customer_id WHERE c.customer_id IS NULL"
            ),
            "refunds -> stores": (
                "SELECT COUNT(*) FROM refunds rf "
                "LEFT JOIN stores s ON rf.store_id = s.store_id WHERE s.store_id IS NULL"
            ),
            "refunds -> riders": (
                "SELECT COUNT(*) FROM refunds rf "
                "LEFT JOIN riders r ON rf.rider_id = r.rider_id WHERE r.rider_id IS NULL"
            ),
        }
        for label, sql in fk_queries.items():
            orphans = int(tgt_conn.execute(text(sql)).scalar_one())
            report["fk_orphans"][label] = orphans
            if orphans != 0:
                report["passed"] = False

        # 3. Refund reconciliation (target vs source)
        tgt_ref = tgt_conn.execute(
            text("SELECT COUNT(*), ROUND(SUM(refund_amount), 2) FROM refunds")
        ).fetchone()
        tgt_ord_ref = tgt_conn.execute(
            text("SELECT SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END), ROUND(SUM(refund_amount), 2) FROM orders")
        ).fetchone()
        src_ref = src_conn.execute(
            text("SELECT COUNT(*), ROUND(SUM(refund_amount), 2) FROM refunds")
        ).fetchone()

        ref_ok = (
            int(tgt_ref[0]) == int(tgt_ord_ref[0]) == int(src_ref[0])
            and float(tgt_ref[1]) == float(tgt_ord_ref[1]) == float(src_ref[1])
        )
        if not ref_ok:
            report["passed"] = False

        report["refund_reconciliation"] = {
            "source_refunds_count": int(src_ref[0]),
            "source_refunds_sum": float(src_ref[1]),
            "target_refunds_count": int(tgt_ref[0]),
            "target_refunds_sum": float(tgt_ref[1]),
            "target_orders_flagged_count": int(tgt_ord_ref[0]),
            "target_orders_refund_sum": float(tgt_ord_ref[1]),
            "match": ref_ok,
        }

        # 4. Order status breakdown (DELIVERED vs CANCELLED)
        src_statuses = {
            r[0]: int(r[1])
            for r in src_conn.execute(text("SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY status")).fetchall()
        }
        tgt_statuses = {
            r[0]: int(r[1])
            for r in tgt_conn.execute(text("SELECT status, COUNT(*) FROM orders GROUP BY status ORDER BY status")).fetchall()
        }
        for st_name in sorted(set(src_statuses) | set(tgt_statuses)):
            s_cnt = src_statuses.get(st_name, 0)
            t_cnt = tgt_statuses.get(st_name, 0)
            match = s_cnt == t_cnt
            if not match:
                report["passed"] = False
            report["order_statuses"].append({
                "status": st_name,
                "source": s_cnt,
                "target": t_cnt,
                "match": match,
            })

    return report


def print_report(migration_stats: list[dict[str, Any]], validation: dict[str, Any]) -> None:
    """Print a clean, human-readable migration and validation summary."""
    print("\n" + "=" * 78)
    print("ZIPPTO NIGHT OWL — LOCAL MYSQL -> TIDB CLOUD MIGRATION REPORT")
    print("=" * 78)

    if migration_stats:
        print("\n1. Migration Throughput")
        print(f"   {'Table':<26} {'Source':>10} {'Migrated':>10} {'Time (s)':>10}")
        print(f"   {'-' * 26} {'-' * 10} {'-' * 10} {'-' * 10}")
        for m in migration_stats:
            print(f"   {m['table']:<26} {m['source_rows']:>10,} {m['migrated_rows']:>10,} {m['seconds']:>10.2f}")

    print("\n2. Row Count & Primary Key Validation")
    print(f"   {'Table':<26} {'Expected':>10} {'Source':>10} {'TiDB':>10} {'PK Unique':>10} {'Status':>8}")
    print(f"   {'-' * 26} {'-' * 10} {'-' * 10} {'-' * 10} {'-' * 10} {'-' * 8}")
    pk_map = {p["table"]: p["unique"] for p in validation["pk_checks"]}
    for rc in validation["row_counts"]:
        pk_ok = pk_map.get(rc["table"], False)
        status = "PASS" if (rc["match"] and pk_ok) else "FAIL"
        print(
            f"   {rc['table']:<26} {rc['expected']:>10,} {rc['source']:>10,} "
            f"{rc['target']:>10,} {str(pk_ok):>10} {status:>8}"
        )

    print("\n3. Foreign Key Orphan Checks")
    for rel, cnt in validation["fk_orphans"].items():
        status = "PASS" if cnt == 0 else "FAIL"
        print(f"   - {rel:<38} orphans={cnt} [{status}]")

    rr = validation["refund_reconciliation"]
    print("\n4. Refund Reconciliation")
    print(f"   - Source refunds : {rr['source_refunds_count']:,} rows | ₹{rr['source_refunds_sum']:,.2f}")
    print(f"   - TiDB refunds   : {rr['target_refunds_count']:,} rows | ₹{rr['target_refunds_sum']:,.2f}")
    print(f"   - TiDB orders    : {rr['target_orders_flagged_count']:,} flagged | ₹{rr['target_orders_refund_sum']:,.2f}")
    print(f"   - Status         : {'PASS' if rr['match'] else 'FAIL'}")

    print("\n5. Order Status Breakdown")
    for st in validation["order_statuses"]:
        print(
            f"   - {st['status']:<12} source={st['source']:,} | TiDB={st['target']:,} "
            f"[{'PASS' if st['match'] else 'FAIL'}]"
        )

    print("\n" + "=" * 78)
    print(f"OVERALL MIGRATION VALIDATION: {'PASS' if validation['passed'] else 'FAIL'}")
    print("=" * 78 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Migrate Zippto Night Owl (8 tables) from local MySQL to TiDB Cloud."
    )
    parser.add_argument("--source-host", default=os.getenv("MYSQL_HOST", DEFAULT_LOCAL_HOST))
    parser.add_argument("--source-port", default=os.getenv("MYSQL_PORT", DEFAULT_LOCAL_PORT))
    parser.add_argument("--source-user", default=os.getenv("MYSQL_USER", DEFAULT_LOCAL_USER))
    parser.add_argument("--source-db", default=os.getenv("MYSQL_DB", DEFAULT_DB_NAME))

    parser.add_argument("--target-host", default=os.getenv("TIDB_HOST", TIDB_DEFAULT_HOST))
    parser.add_argument("--target-port", default=os.getenv("TIDB_PORT", TIDB_DEFAULT_PORT))
    parser.add_argument("--target-user", default=os.getenv("TIDB_USER", TIDB_DEFAULT_USER))
    parser.add_argument("--target-db", default=os.getenv("TIDB_DB", DEFAULT_DB_NAME))
    parser.add_argument("--ssl-ca", default=os.getenv("TIDB_SSL_CA", DEFAULT_CA_PATH))

    parser.add_argument(
        "--if-exists",
        choices=["replace", "truncate", "fail"],
        default="replace",
        help="How to handle existing tables in TiDB Cloud (default: replace).",
    )
    parser.add_argument("--batch-size", type=int, default=2000, help="Insert batch size (default: 2000).")
    parser.add_argument("--validate-only", action="store_true", help="Skip migration and run validation only.")
    args = parser.parse_args()

    src_pwd = _resolve_password(
        ["LOCAL_MYSQL_PASSWORD", "MYSQL_PASSWORD"],
        f"local MySQL ({args.source_user}@{args.source_host}:{args.source_port})",
    )
    tgt_pwd = _resolve_password(
        ["TIDB_PASSWORD"],
        f"TiDB Cloud ({args.target_user}@{args.target_host}:{args.target_port})",
    )

    src_engine, _ = get_database_engine(
        require_mysql=True,
        host=args.source_host,
        port=args.source_port,
        user=args.source_user,
        db_name=args.source_db,
        password=src_pwd,
        create_db_if_missing=False,
    )
    tgt_engine, _ = get_database_engine(
        require_mysql=True,
        host=args.target_host,
        port=args.target_port,
        user=args.target_user,
        db_name=args.target_db,
        password=tgt_pwd,
        ssl_ca=args.ssl_ca,
        create_db_if_missing=not args.validate_only,
    )

    try:
        migration_stats: list[dict[str, Any]] = []
        if not args.validate_only:
            prepare_target_schema(tgt_engine, args.target_db, args.if_exists)
            for table_name, pk_col, _ in MIGRATION_ORDER:
                stats = migrate_table(src_engine, tgt_engine, table_name, pk_col, args.batch_size)
                migration_stats.append(stats)

        validation = validate_migration(src_engine, tgt_engine)
        print_report(migration_stats, validation)
        if not validation["passed"]:
            sys.exit(1)
    finally:
        src_engine.dispose()
        tgt_engine.dispose()


if __name__ == "__main__":
    main()
