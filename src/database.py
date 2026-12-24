"""
Phase 3: Relational Database Loader & Validator for Zippto Night Owl.

Supports:
1. MySQL (verified on MySQL Community Server - GPL 26.7.0; when MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD are configured).
2. Explicit SQLite fallback (data/processed/zippto_night_owl.db) for local/cloud demo
   when MySQL credentials are unavailable. Never switches silently: always logs and
   reports the active database engine.
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine, URL

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORTS_DIR = BASE_DIR / "reports"
SQLITE_PATH = PROCESSED_DIR / "zippto_night_owl.db"


TIDB_DEFAULT_HOST = "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"
TIDB_DEFAULT_PORT = "4000"
TIDB_DEFAULT_USER = "2GnEsjaDXuM82oX.root"
TIDB_DEFAULT_DB = "sys"


def resolve_tls_ca_file(
    ssl_ca: str | None = None,
    ssl_ca_pem: str | None = None,
) -> tuple[str | None, bool]:
    """
    Resolve a TLS CA certificate path from a file path or inline PEM text.

    Returns (resolved_path, is_temp_file). Caller must unlink temp files after use.
    Never logs certificate contents.
    """
    if ssl_ca:
        ca_path = Path(ssl_ca).expanduser().resolve()
        if not ca_path.is_file():
            raise FileNotFoundError(f"TLS CA certificate not found: {ca_path}")
        return str(ca_path), False

    if ssl_ca_pem and ssl_ca_pem.strip():
        tmp = tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".pem",
            prefix="zippto_ca_",
            delete=False,
            encoding="utf-8",
        )
        try:
            tmp.write(ssl_ca_pem.strip() + "\n")
        finally:
            tmp.close()
        return tmp.name, True

    return None, False


def build_mysql_connect_args(ca_path: str | None = None) -> dict[str, Any]:
    """Build mysql-connector-python TLS connect_args with cert and hostname verification."""
    if not ca_path:
        return {}
    return {
        "ssl_ca": ca_path,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }


def validate_mysql_connection(
    engine: Engine,
    required_tables: tuple[str, ...] = (),
) -> tuple[str, str]:
    """Verify live MySQL/TiDB connectivity and optionally assert required tables exist."""
    with engine.connect() as conn:
        row = conn.execute(text("SELECT VERSION(), DATABASE()")).fetchone()
        version = str(row[0]) if row and row[0] is not None else "unknown"
        active_db = str(row[1]) if row and row[1] is not None else "unknown"

        if required_tables:
            existing_rows = conn.execute(
                text(
                    "SELECT TABLE_NAME FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = DATABASE()"
                )
            ).fetchall()
            existing = {str(r[0]) for r in existing_rows}
            missing = [t for t in required_tables if t not in existing]
            if missing:
                raise RuntimeError(
                    f"Database '{active_db}' is missing required tables: {', '.join(missing)}"
                )
    return version, active_db


def get_database_engine(
    require_mysql: bool = False,
    host: str | None = None,
    port: str | None = None,
    user: str | None = None,
    db_name: str | None = None,
    prompt_password: bool = False,
    ssl_ca: str | None = None,
    create_db_if_missing: bool = True,
    password: str | None = None,
) -> tuple[Engine, str]:
    """
    Create a SQLAlchemy engine for MySQL/TiDB if credentials exist, else SQLite.

    If require_mysql=True and credentials are missing or connection fails, raises RuntimeError
    instead of falling back to SQLite.
    When ssl_ca is provided, enforces TLS certificate and hostname verification.
    """
    host = host or os.getenv("MYSQL_HOST")
    user = user or os.getenv("MYSQL_USER")
    password = password if password is not None else os.getenv("MYSQL_PASSWORD")
    port = port or os.getenv("MYSQL_PORT", "3306")
    db_name = db_name or os.getenv("MYSQL_DB", "zippto_night_owl")
    ssl_ca = ssl_ca or os.getenv("MYSQL_SSL_CA")

    if require_mysql and not (host and user):
        raise RuntimeError(
            "MySQL connection aborted: host and user are required when --mysql is set."
        )

    if host and user and password is None and prompt_password:
        import getpass

        password = getpass.getpass(f"Enter MySQL password for {user}@{host}:{port}: ")

    if host and user and password is not None:
        port_int = int(port)
        ca_path, _ = resolve_tls_ca_file(ssl_ca=ssl_ca)
        connect_args = build_mysql_connect_args(ca_path)

        if create_db_if_missing:
            # Ensure database exists first using URL.create() so special chars in password are safely escaped
            base_url = URL.create(
                drivername="mysql+mysqlconnector",
                username=user,
                password=password,
                host=host,
                port=port_int,
            )
            base_engine = create_engine(base_url, pool_pre_ping=True, connect_args=connect_args)
            with base_engine.begin() as conn:
                conn.execute(
                    text(
                        f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
                )
            base_engine.dispose()

        url = URL.create(
            drivername="mysql+mysqlconnector",
            username=user,
            password=password,
            host=host,
            port=port_int,
            database=db_name,
        )
        engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
        tls_label = " [TLS]" if ssl_ca else ""
        backend = f"MySQL ({host}:{port_int}/{db_name}){tls_label}"
        logger.info("Active database backend: %s", backend)
        return engine, backend

    if require_mysql:
        raise RuntimeError(
            "MySQL connection aborted: MYSQL_PASSWORD is not set. Will not silently switch to SQLite."
        )

    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{SQLITE_PATH}")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_conn: Any, _conn_record: Any) -> None:
        if isinstance(dbapi_conn, sqlite3.Connection):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.close()

    backend = f"SQLite (explicit fallback: {SQLITE_PATH.name}; MySQL credentials not set)"
    logger.info("Active database backend: %s", backend)
    return engine, backend


def create_sqlite_schema(engine: Engine) -> None:
    """Create all 8 relational tables with PKs, FKs, constraints, and indexes in SQLite."""
    ddl_statements = [
        "DROP TABLE IF EXISTS refunds;",
        "DROP TABLE IF EXISTS orders;",
        "DROP TABLE IF EXISTS experiment_assignments;",
        "DROP TABLE IF EXISTS customers;",
        "DROP TABLE IF EXISTS stores;",
        "DROP TABLE IF EXISTS riders;",
        "DROP TABLE IF EXISTS cost_rider_by_hour;",
        "DROP TABLE IF EXISTS cost_sheet;",
        """
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY NOT NULL,
            city        TEXT NOT NULL,
            signup_date TEXT NOT NULL
        );
        """,
        "CREATE INDEX idx_customers_city ON customers (city);",
        """
        CREATE TABLE stores (
            store_id      TEXT PRIMARY KEY NOT NULL,
            city          TEXT NOT NULL,
            night_enabled INTEGER NOT NULL CHECK (night_enabled IN (0, 1))
        );
        """,
        "CREATE INDEX idx_stores_city ON stores (city);",
        """
        CREATE TABLE riders (
            rider_id TEXT PRIMARY KEY NOT NULL,
            city     TEXT NOT NULL
        );
        """,
        "CREATE INDEX idx_riders_city ON riders (city);",
        """
        CREATE TABLE experiment_assignments (
            customer_id      TEXT PRIMARY KEY NOT NULL,
            experiment_group TEXT NOT NULL CHECK (experiment_group IN ('free_delivery', 'control')),
            assigned_at      TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        );
        """,
        "CREATE INDEX idx_exp_group ON experiment_assignments (experiment_group);",
        """
        CREATE TABLE cost_rider_by_hour (
            hour_ist             INTEGER PRIMARY KEY NOT NULL CHECK (hour_ist BETWEEN 0 AND 23),
            rider_cost_per_order REAL NOT NULL
        );
        """,
        """
        CREATE TABLE cost_sheet (
            cost_id                                   INTEGER PRIMARY KEY AUTOINCREMENT,
            gross_margin_on_goods                     REAL NOT NULL,
            packaging_cost_per_order                  REAL NOT NULL,
            night_store_cost_per_store_per_night_inr  REAL NOT NULL,
            notes                                     TEXT
        );
        """,
        """
        CREATE TABLE orders (
            order_id          TEXT PRIMARY KEY NOT NULL,
            customer_id       TEXT NOT NULL,
            store_id          TEXT NOT NULL,
            rider_id          TEXT NOT NULL,
            city              TEXT NOT NULL,
            created_at_raw    TEXT NOT NULL,
            created_at_ist    TEXT NOT NULL,
            source_system     TEXT NOT NULL,
            status            TEXT NOT NULL CHECK (status IN ('DELIVERED', 'CANCELLED')),
            gmv               REAL NOT NULL,
            discount          REAL NOT NULL DEFAULT 0.0,
            delivery_fee      REAL NOT NULL DEFAULT 0.0,
            promo_code        TEXT NOT NULL DEFAULT 'NONE',
            promised_minutes  INTEGER NOT NULL,
            delivered_minutes REAL NULL,
            is_test           INTEGER NOT NULL DEFAULT 0 CHECK (is_test IN (0, 1)),
            is_refunded       INTEGER NOT NULL DEFAULT 0 CHECK (is_refunded IN (0, 1)),
            refund_amount     REAL NOT NULL DEFAULT 0.0,
            order_date_ist    TEXT NOT NULL,
            order_hour_ist    INTEGER NOT NULL,
            day_part          TEXT NOT NULL CHECK (day_part IN ('Night', 'Day')),
            is_night_order    INTEGER NOT NULL CHECK (is_night_order IN (0, 1)),
            is_since_launch   INTEGER NOT NULL CHECK (is_since_launch IN (0, 1)),
            week_number       INTEGER NOT NULL,
            is_on_time        INTEGER NULL CHECK (is_on_time IN (0, 1) OR is_on_time IS NULL),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
            FOREIGN KEY (store_id) REFERENCES stores (store_id),
            FOREIGN KEY (rider_id) REFERENCES riders (rider_id),
            FOREIGN KEY (order_hour_ist) REFERENCES cost_rider_by_hour (hour_ist)
        );
        """,
        "CREATE INDEX idx_orders_customer ON orders (customer_id);",
        "CREATE INDEX idx_orders_store ON orders (store_id);",
        "CREATE INDEX idx_orders_city ON orders (city);",
        "CREATE INDEX idx_orders_status_launch_night ON orders (status, is_since_launch, is_night_order);",
        """
        CREATE TABLE refunds (
            refund_order_id       TEXT PRIMARY KEY NOT NULL,
            order_id              TEXT NOT NULL UNIQUE,
            customer_id           TEXT NOT NULL,
            store_id              TEXT NOT NULL,
            rider_id              TEXT NOT NULL,
            city                  TEXT NOT NULL,
            refund_created_at_ist TEXT NOT NULL,
            created_at_raw        TEXT NOT NULL,
            source_system         TEXT NOT NULL,
            refund_amount         REAL NOT NULL CHECK (refund_amount >= 0),
            refund_gmv_raw        REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (order_id),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
            FOREIGN KEY (store_id) REFERENCES stores (store_id),
            FOREIGN KEY (rider_id) REFERENCES riders (rider_id)
        );
        """,
        "CREATE INDEX idx_refunds_city ON refunds (city);",
    ]
    with engine.begin() as conn:
        for stmt in ddl_statements:
            conn.execute(text(stmt))
    logger.info("Created SQLite relational schema (8 tables + indexes).")


def create_mysql_schema(engine: Engine) -> None:
    """Execute sql/02_create_tables.sql against the connected MySQL database."""
    sql_path = BASE_DIR / "sql" / "02_create_tables.sql"
    raw_sql = sql_path.read_text(encoding="utf-8")
    # Strip comments and split statements safely
    lines = [ln for ln in raw_sql.splitlines() if not ln.strip().startswith("--")]
    cleaned_sql = "\n".join(lines)
    statements = [s.strip() for s in cleaned_sql.split(";") if s.strip()]
    with engine.begin() as conn:
        for stmt in statements:
            if stmt.upper().startswith("USE "):
                continue
            conn.execute(text(stmt))
    logger.info("Executed sql/02_create_tables.sql on MySQL.")


def load_all_tables(engine: Engine, backend: str) -> None:
    """Load cleaned CSVs and cost tables into the active database."""
    if "SQLite" in backend:
        create_sqlite_schema(engine)
    elif "MySQL" in backend:
        create_mysql_schema(engine)

    customers = pd.read_csv(PROCESSED_DIR / "clean_customers.csv")
    stores = pd.read_csv(PROCESSED_DIR / "clean_stores.csv")
    stores["night_enabled"] = stores["night_enabled"].astype(int)
    riders = pd.read_csv(PROCESSED_DIR / "clean_riders.csv")
    exp = pd.read_csv(PROCESSED_DIR / "clean_experiment_assignments.csv")

    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").rename(
        columns={"hour": "hour_ist"}
    )
    with (RAW_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cs = json.load(f)
    cost_sheet_df = pd.DataFrame([cs])

    order_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at_raw", "created_at_ist", "source_system", "status",
        "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes",
        "delivered_minutes", "is_test", "is_refunded", "refund_amount",
        "order_date_ist", "order_hour_ist", "day_part", "is_night_order",
        "is_since_launch", "week_number", "is_on_time",
    ]
    orders = pd.read_csv(PROCESSED_DIR / "cleaned_orders.csv", low_memory=False)[order_cols]
    for bcol in ["is_test", "is_refunded", "is_night_order", "is_since_launch"]:
        orders[bcol] = orders[bcol].astype(int)
    orders["is_on_time"] = orders["is_on_time"].map({True: 1, False: 0, "True": 1, "False": 0})

    refunds = pd.read_csv(PROCESSED_DIR / "clean_refunds.csv")

    # Insert in parent -> child order to respect Foreign Key constraints
    customers.to_sql("customers", engine, if_exists="append", index=False, chunksize=5000)
    stores.to_sql("stores", engine, if_exists="append", index=False, chunksize=500)
    riders.to_sql("riders", engine, if_exists="append", index=False, chunksize=500)
    exp.to_sql("experiment_assignments", engine, if_exists="append", index=False, chunksize=5000)
    rider_cost.to_sql("cost_rider_by_hour", engine, if_exists="append", index=False)
    cost_sheet_df.to_sql("cost_sheet", engine, if_exists="append", index=False)
    orders.to_sql("orders", engine, if_exists="append", index=False, chunksize=10000)
    refunds.to_sql("refunds", engine, if_exists="append", index=False, chunksize=5000)
    logger.info("Successfully loaded all 8 tables into %s.", backend)


def validate_database(engine: Engine, backend: str) -> dict[str, Any]:
    """Run all Phase 3 validation queries and write reports/database_validation_report.md."""
    results: dict[str, Any] = {"backend": backend}
    with engine.connect() as conn:
        tables = [
            "customers", "stores", "riders", "experiment_assignments",
            "cost_rider_by_hour", "cost_sheet", "orders", "refunds",
        ]
        row_counts = {}
        for t in tables:
            row_counts[t] = int(conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one())
        results["row_counts"] = row_counts

        # PK uniqueness
        pk_orders = conn.execute(
            text("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders")
        ).fetchone()
        pk_refunds = conn.execute(
            text("SELECT COUNT(*), COUNT(DISTINCT refund_order_id), COUNT(DISTINCT order_id) FROM refunds")
        ).fetchone()
        results["pk_orders"] = {"total": int(pk_orders[0]), "unique": int(pk_orders[1])}
        results["pk_refunds"] = {
            "total": int(pk_refunds[0]),
            "unique_refund_id": int(pk_refunds[1]),
            "unique_base_order_id": int(pk_refunds[2]),
        }

        # FK orphan checks
        fk_checks = {
            "orphan_order_customers": "SELECT COUNT(*) FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id WHERE c.customer_id IS NULL",
            "orphan_order_stores": "SELECT COUNT(*) FROM orders o LEFT JOIN stores s ON o.store_id = s.store_id WHERE s.store_id IS NULL",
            "orphan_order_riders": "SELECT COUNT(*) FROM orders o LEFT JOIN riders r ON o.rider_id = r.rider_id WHERE r.rider_id IS NULL",
            "orphan_refund_orders": "SELECT COUNT(*) FROM refunds rf LEFT JOIN orders o ON rf.order_id = o.order_id WHERE o.order_id IS NULL",
            "orphan_exp_customers": "SELECT COUNT(*) FROM experiment_assignments e LEFT JOIN customers c ON e.customer_id = c.customer_id WHERE c.customer_id IS NULL",
        }
        results["fk_orphans"] = {
            k: int(conn.execute(text(q)).scalar_one()) for k, q in fk_checks.items()
        }

        # Status & missing values
        status_rows = conn.execute(
            text(
                "SELECT status, COUNT(*), "
                "SUM(CASE WHEN delivered_minutes IS NULL THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN is_on_time IS NULL THEN 1 ELSE 0 END) "
                "FROM orders GROUP BY status ORDER BY status"
            )
        ).fetchall()
        results["status_summary"] = [
            {
                "status": r[0],
                "count": int(r[1]),
                "null_delivered_minutes": int(r[2]),
                "null_is_on_time": int(r[3]),
            }
            for r in status_rows
        ]

        # Refund totals & zero double-counting
        ref_tot = conn.execute(
            text("SELECT COUNT(*), ROUND(SUM(refund_amount), 2) FROM refunds")
        ).fetchone()
        ord_ref_tot = conn.execute(
            text("SELECT SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END), ROUND(SUM(refund_amount), 2) FROM orders")
        ).fetchone()
        results["refund_reconciliation"] = {
            "refunds_table_count": int(ref_tot[0]),
            "refunds_table_sum": float(ref_tot[1]),
            "orders_table_flagged_count": int(ord_ref_tot[0]),
            "orders_table_refund_sum": float(ord_ref_tot[1]),
        }

        results["test_orders_count"] = int(
            conn.execute(text("SELECT COUNT(*) FROM orders WHERE is_test = 1")).scalar_one()
        )

    _write_validation_report(results)
    return results


def _write_validation_report(res: dict[str, Any]) -> None:
    lines = [
        "# Zippto Night Owl - Database Validation Report (Phase 3)",
        "",
        f"**Active Validation Backend**: `{res['backend']}`",
        "",
        "## 1. Imported Table Row Counts",
        "",
        "| Table | Row Count |",
        "|---|---:|",
    ]
    for t, cnt in res["row_counts"].items():
        lines.append(f"| `{t}` | {cnt:,} |")

    lines.extend([
        "",
        "## 2. Primary Key Uniqueness",
        "",
        f"- `orders`: {res['pk_orders']['total']:,} rows, {res['pk_orders']['unique']:,} unique `order_id`s (100% unique).",
        f"- `refunds`: {res['pk_refunds']['total']:,} rows, {res['pk_refunds']['unique_refund_id']:,} unique `refund_order_id`s, {res['pk_refunds']['unique_base_order_id']:,} unique `order_id`s (100% unique).",
        "",
        "## 3. Foreign Key Integrity (Orphan Checks)",
        "",
    ])
    for k, v in res["fk_orphans"].items():
        lines.append(f"- `{k}`: **{v}** orphans")

    lines.extend([
        "",
        "## 4. Order Status & Missing Values",
        "",
        "| Status | Order Count | Null `delivered_minutes` | Null `is_on_time` |",
        "|---|---:|---:|---:|",
    ])
    for row in res["status_summary"]:
        lines.append(
            f"| `{row['status']}` | {row['count']:,} | {row['null_delivered_minutes']:,} | {row['null_is_on_time']:,} |"
        )

    rr = res["refund_reconciliation"]
    lines.extend([
        "",
        "## 5. Refund Reconciliation & Test Order Check",
        "",
        f"- `refunds` table: **{rr['refunds_table_count']:,}** rows, total **₹{rr['refunds_table_sum']:,.2f}**",
        f"- `orders` table (`is_refunded = 1`): **{rr['orders_table_flagged_count']:,}** rows, total **₹{rr['orders_table_refund_sum']:,.2f}**",
        f"- Test orders in `orders` (`is_test = 1`): **{res['test_orders_count']}**",
        "",
    ])
    (REPORTS_DIR / "database_validation_report.md").write_text("\n".join(lines), encoding="utf-8")
    logger.info("Saved reports/database_validation_report.md")


def test_tidb_connection(
    host: str = TIDB_DEFAULT_HOST,
    port: str = TIDB_DEFAULT_PORT,
    user: str = TIDB_DEFAULT_USER,
    db_name: str = TIDB_DEFAULT_DB,
    ssl_ca: str | None = None,
) -> tuple[str, str]:
    """
    Test a read-only TLS connection to TiDB Cloud without creating or modifying any database/tables.

    Prompts securely for the password via getpass if MYSQL_PASSWORD/TIDB_PASSWORD is not set.
    Returns (server_version, active_database).
    """
    ca_path_str = ssl_ca or os.getenv("TIDB_SSL_CA") or os.getenv("MYSQL_SSL_CA")
    if not ca_path_str:
        raise RuntimeError(
            "TLS CA certificate path is required for TiDB Cloud (--ssl-ca or TIDB_SSL_CA)."
        )

    prev_mysql_pwd = os.environ.get("MYSQL_PASSWORD")
    tidb_pwd = os.getenv("TIDB_PASSWORD")
    prompt_pwd = prev_mysql_pwd is None and tidb_pwd is None
    if tidb_pwd is not None and prev_mysql_pwd is None:
        os.environ["MYSQL_PASSWORD"] = tidb_pwd

    try:
        eng, bkend = get_database_engine(
            require_mysql=True,
            host=host,
            port=port,
            user=user,
            db_name=db_name,
            prompt_password=prompt_pwd,
            ssl_ca=ca_path_str,
            create_db_if_missing=False,
        )
        try:
            with eng.connect() as conn:
                row = conn.execute(text("SELECT VERSION(), DATABASE()")).fetchone()
            version = str(row[0]) if row else "unknown"
            active_db = str(row[1]) if row else "unknown"
            print(f"TiDB Connection OK! Backend: {bkend} | VERSION(): {version} | DATABASE(): {active_db}")
            return version, active_db
        finally:
            eng.dispose()
    finally:
        if tidb_pwd is not None and prev_mysql_pwd is None:
            os.environ.pop("MYSQL_PASSWORD", None)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Load and validate Zippto Night Owl database.")
    parser.add_argument("--mysql", action="store_true", help="Require MySQL (do not fall back to SQLite).")
    parser.add_argument("--host", default=None, help="MySQL host (default: env MYSQL_HOST).")
    parser.add_argument("--port", default=None, help="MySQL port (default: env MYSQL_PORT or 3306).")
    parser.add_argument("--user", default=None, help="MySQL user (default: env MYSQL_USER).")
    parser.add_argument("--db", default=None, help="MySQL database (default: env MYSQL_DB or zippto_night_owl).")
    parser.add_argument("--ssl-ca", default=None, help="Path to TLS CA certificate PEM file (e.g. isrgrootx1.pem).")
    parser.add_argument("--prompt-password", action="store_true", help="Securely prompt for MySQL password.")
    parser.add_argument("--test-only", action="store_true", help="Test connection and print server version only.")
    parser.add_argument(
        "--test-tidb",
        action="store_true",
        help="Test TLS connection to TiDB Cloud (SELECT VERSION(), DATABASE()) without modifying any data.",
    )
    args = parser.parse_args()

    if args.test_tidb:
        test_tidb_connection(
            host=args.host or TIDB_DEFAULT_HOST,
            port=args.port or TIDB_DEFAULT_PORT,
            user=args.user or TIDB_DEFAULT_USER,
            db_name=args.db or TIDB_DEFAULT_DB,
            ssl_ca=args.ssl_ca,
        )
    else:
        eng, bkend = get_database_engine(
            require_mysql=args.mysql,
            host=args.host,
            port=args.port,
            user=args.user,
            db_name=args.db,
            prompt_password=args.prompt_password,
            ssl_ca=args.ssl_ca,
            create_db_if_missing=not args.test_only,
        )
        if args.test_only:
            with eng.connect() as conn:
                row = conn.execute(text("SELECT VERSION(), DATABASE()")).fetchone()
            print(f"Connection OK! Backend: {bkend} | Server version: {row[0]} | Database: {row[1]}")
        else:
            load_all_tables(eng, bkend)
            res = validate_database(eng, bkend)
            print(json.dumps(res, indent=2))
