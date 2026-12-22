# Zippto Night Owl - Data Dictionary

This data dictionary was generated directly from inspecting the raw files in `data/raw/`.

## 1. Table Overview & Relationships

| Table / File | Primary Key (Candidate) | Foreign Keys | Description |
|---|---|---|---|
| `orders.csv` | `order_id` (has duplicates & refund rows) | `customer_id`, `store_id`, `rider_id` | Order-level transactions, timestamps, financials, delivery metrics, status |
| `customers.csv` | `customer_id` | — | Customer master table (`city`, `signup_date`) |
| `stores.csv` | `store_id` | — | Store master table (`city`, `night_enabled`) |
| `riders.csv` | `rider_id` | — | Rider master table (`city`) |
| `experiment_assignment.csv` | `customer_id` | `customer_id` -> `customers.customer_id` | A/B test group assignment (`free_delivery` vs `control`) |
| `cost_rider_by_hour.csv` | `hour` | — | Rider payout per order by hour (0-23 IST) |
| `cost_sheet.json` | — | — | Global unit-economics constants |

## 2. Column Schemas by CSV Table

### `cost_rider_by_hour.csv` (24 rows, 2 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `hour` | `int64` | 0 | 0.00% | 24 | 0, 1, 2 |
| `rider_cost_per_order` | `float64` | 0 | 0.00% | 3 | 58.0, 42.0, 34.0 |

### `customers.csv` (42,000 rows, 3 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `customer_id` | `str` | 0 | 0.00% | 42,000 | 'C000000', 'C000001', 'C000002' |
| `city` | `str` | 0 | 0.00% | 4 | 'Bengaluru', 'Mumbai', 'Gurugram' |
| `signup_date` | `str` | 0 | 0.00% | 400 | '2026-04-28', '2026-02-14', '2026-07-30' |

### `experiment_assignment.csv` (42,000 rows, 3 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `customer_id` | `str` | 0 | 0.00% | 42,000 | 'C000000', 'C000001', 'C000002' |
| `experiment_group` | `str` | 0 | 0.00% | 2 | 'control', 'free_delivery' |
| `assigned_at` | `str` | 0 | 0.00% | 1 | '2026-09-28' |

### `orders.csv` (340,249 rows, 15 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `order_id` | `str` | 0 | 0.00% | 336,547 | 'O0070731', 'O0281663', 'O0129039' |
| `customer_id` | `str` | 0 | 0.00% | 40,403 | 'C035633', 'C000552', 'C001505' |
| `store_id` | `str` | 0 | 0.00% | 28 | 'SGUR06', 'SMUM04', 'SBEN04' |
| `rider_id` | `str` | 0 | 0.00% | 240 | 'RGUR039', 'RMUM037', 'RBEN045' |
| `city` | `str` | 0 | 0.00% | 13 | 'Gurugram', 'mumbai', 'Bengaluru' |
| `created_at` | `str` | 0 | 0.00% | 333,070 | '2026-08-24T13:17:47Z', '2026-11-10 18:02:19', '2026-09-22 07:25:16' |
| `source_system` | `str` | 0 | 0.00% | 2 | 'legacy_pos', 'app' |
| `status` | `str` | 0 | 0.00% | 3 | 'DELIVERED', 'REFUNDED', 'CANCELLED' |
| `gmv` | `float64` | 0 | 0.00% | 105,242 | 675.72, 491.49, 953.03 |
| `discount` | `float64` | 0 | 0.00% | 5,120 | 0.0, 66.98, 37.76 |
| `delivery_fee` | `float64` | 0 | 0.00% | 3 | 15.0, 25.0, 0.0 |
| `promo_code` | `str` | 280,899 | 82.56% | 2 | 'SAVE15', 'NIGHT15' |
| `promised_minutes` | `int64` | 0 | 0.00% | 2 | 10, 15 |
| `delivered_minutes` | `float64` | 18,921 | 5.56% | 24 | 13.0, 9.0, 10.0 |
| `is_test` | `bool` | 0 | 0.00% | 2 | False, True |

### `riders.csv` (240 rows, 2 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `rider_id` | `str` | 0 | 0.00% | 240 | 'RBEN000', 'RBEN001', 'RBEN002' |
| `city` | `str` | 0 | 0.00% | 4 | 'Bengaluru', 'Mumbai', 'Gurugram' |

### `stores.csv` (28 rows, 3 columns)

| Column | Pandas Dtype | Null Count | Null % | Unique Values | Sample Values |
|---|---|---:|---:|---:|---|
| `store_id` | `str` | 0 | 0.00% | 28 | 'SBEN00', 'SBEN01', 'SBEN02' |
| `city` | `str` | 0 | 0.00% | 4 | 'Bengaluru', 'Mumbai', 'Gurugram' |
| `night_enabled` | `bool` | 0 | 0.00% | 2 | True, False |

### `cost_sheet.json`

```json
{
  "gross_margin_on_goods": 0.22,
  "packaging_cost_per_order": 7.0,
  "night_store_cost_per_store_per_night_inr": 2300.0,
  "notes": "Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."
}
```
