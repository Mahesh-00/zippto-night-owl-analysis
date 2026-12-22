# Zippto Night Owl - Database Validation Report (Phase 3)

**Active Validation Backend**: `MySQL (localhost:3307/zippto_night_owl)`

## 1. Imported Table Row Counts

| Table | Row Count |
|---|---:|
| `customers` | 42,000 |
| `stores` | 28 |
| `riders` | 240 |
| `experiment_assignments` | 42,000 |
| `cost_rider_by_hour` | 24 |
| `cost_sheet` | 1 |
| `orders` | 325,642 |
| `refunds` | 10,005 |

## 2. Primary Key Uniqueness

- `orders`: 325,642 rows, 325,642 unique `order_id`s (100% unique).
- `refunds`: 10,005 rows, 10,005 unique `refund_order_id`s, 10,005 unique `order_id`s (100% unique).

## 3. Foreign Key Integrity (Orphan Checks)

- `orphan_order_customers`: **0** orphans
- `orphan_order_stores`: **0** orphans
- `orphan_order_riders`: **0** orphans
- `orphan_refund_orders`: **0** orphans
- `orphan_exp_customers`: **0** orphans

## 4. Order Status & Missing Values

| Status | Order Count | Null `delivered_minutes` | Null `is_on_time` |
|---|---:|---:|---:|
| `CANCELLED` | 8,661 | 8,661 | 8,661 |
| `DELIVERED` | 316,981 | 0 | 0 |

## 5. Refund Reconciliation & Test Order Check

- `refunds` table: **10,005** rows, total **₹3,374,553.45**
- `orders` table (`is_refunded = 1`): **10,005** rows, total **₹3,374,553.45**
- Test orders in `orders` (`is_test = 1`): **0**
