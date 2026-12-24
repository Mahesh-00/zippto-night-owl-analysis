# Zippto Night Owl - Relational Database Design (Phase 3)

## 1. Database Overview
- **Database Name**: `zippto_night_owl`
- **Target RDBMS**: MySQL (verified on MySQL Community Server - GPL `26.7.0`; `InnoDB`, `utf8mb4_unicode_ci`)
- **Explicit Local/Cloud Fallback**: SQLite (`data/processed/zippto_night_owl.db` with `PRAGMA foreign_keys = ON`) via `src/database.py` when MySQL credentials are not configured.

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    customers ||--o{ orders : places
    customers ||--|| experiment_assignments : assigned_to
    stores ||--o{ orders : fulfills
    riders ||--o{ orders : delivers
    cost_rider_by_hour ||--o{ orders : prices_hour
    orders ||--o| refunds : has_refund
    customers ||--o{ refunds : receives
    stores ||--o{ refunds : issues
    riders ||--o{ refunds : linked_to

    customers {
        varchar customer_id PK
        varchar city
        date signup_date
    }
    stores {
        varchar store_id PK
        varchar city
        boolean night_enabled
    }
    riders {
        varchar rider_id PK
        varchar city
    }
    experiment_assignments {
        varchar customer_id PK,FK
        varchar experiment_group
        date assigned_at
    }
    cost_rider_by_hour {
        tinyint hour_ist PK
        decimal rider_cost_per_order
    }
    cost_sheet {
        int cost_id PK
        decimal gross_margin_on_goods
        decimal packaging_cost_per_order
        decimal night_store_cost_per_store_per_night_inr
        text notes
    }
    orders {
        varchar order_id PK
        varchar customer_id FK
        varchar store_id FK
        varchar rider_id FK
        varchar city
        datetime created_at_ist
        varchar status
        decimal gmv
        decimal discount
        decimal delivery_fee
        boolean is_refunded
        decimal refund_amount
        tinyint order_hour_ist FK
        boolean is_night_order
        boolean is_since_launch
        boolean is_on_time
    }
    refunds {
        varchar refund_order_id PK
        varchar order_id FK,UK
        varchar customer_id FK
        varchar store_id FK
        varchar rider_id FK
        decimal refund_amount
        decimal refund_gmv_raw
    }
```

## 3. Tables, Keys, Constraints & Indexes

| Table | Primary Key | Foreign Keys | Key Constraints & Indexes |
|---|---|---|---|
| `customers` | `customer_id` | — | `idx_customers_city`, `idx_customers_signup` |
| `stores` | `store_id` | — | `idx_stores_city`, `idx_stores_night` |
| `riders` | `rider_id` | — | `idx_riders_city` |
| `experiment_assignments` | `customer_id` | `customer_id -> customers` | `chk_exp_group` (`free_delivery`, `control`), `idx_exp_group` |
| `cost_rider_by_hour` | `hour_ist` | — | `chk_hour_range` (`0..23`) |
| `cost_sheet` | `cost_id` (AUTO_INCREMENT) | — | Stores `0.22` margin, `7.00` packaging, `2300.00` night store cost |
| `orders` | `order_id` | `customer_id`, `store_id`, `rider_id`, `order_hour_ist` | `chk_orders_status` (`DELIVERED`, `CANCELLED`), `chk_orders_day_part` (`Night`, `Day`), composite index `idx_orders_status_launch_night` |
| `refunds` | `refund_order_id` | `order_id`, `customer_id`, `store_id`, `rider_id` | `uq_refunds_order_id` (prevents duplicate refund per order), `chk_refund_positive` |

## 4. Anti-Double-Counting Design
- `orders` stores only `DELIVERED` (`316,981`) and `CANCELLED` (`8,661`) orders.
- Negative refund rows are stored separately in `refunds` (`10,005` rows) with a `UNIQUE` constraint on `order_id`, and `refund_amount` / `is_refunded` are linked to `orders` for convenient single-table queries without ever inflating or offsetting `gmv` rows.

## 5. Step-by-Step Execution in MySQL Workbench
1. Open **MySQL Workbench** and connect to your local **MySQL Server** instance (`localhost:3307`, verified on `26.7.0`).
2. Open and execute `sql/01_create_database.sql` (creates `zippto_night_owl`).
3. Open and execute `sql/02_create_tables.sql` (creates all 8 tables, PKs, FKs, checks, and indexes).
4. **Data Import** (choose either Option A or Option B):
   - **Option A (Recommended — Python Loader)**: Set your MySQL environment variables (`MYSQL_HOST=localhost`, `MYSQL_USER=root`, `MYSQL_PASSWORD=...`, `MYSQL_DB=zippto_night_owl`) and run `.venv\Scripts\python.exe src/database.py`.
   - **Option B (SQL `LOAD DATA LOCAL INFILE`)**: Ensure `OPT_LOCAL_INFILE=1` is enabled in your MySQL Workbench connection (Edit Connection -> Advanced -> Others -> `OPT_LOCAL_INFILE=1`), update relative CSV paths in `sql/03_import_data.sql` to absolute paths if needed, and execute `sql/03_import_data.sql`.
5. Open and execute `sql/04_validate_database.sql` to verify row counts, PK uniqueness, FK integrity, and refund totals.
