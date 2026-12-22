# Zippto Night Owl - Initial Data Quality Report (Phase 1)

## 1. Dataset Inventory

| file_name | file_type | size_bytes | row_count | column_count |
| --- | --- | --- | --- | --- |
| cost_rider_by_hour.csv | CSV | 208 | 24 | 2 |
| cost_sheet.json | JSON | 324 | 1 | 4 |
| customers.csv | CSV | 1172579 | 42000 | 3 |
| experiment_assignment.csv | CSV | 1260629 | 42000 | 3 |
| orders.csv | CSV | 36922116 | 340249 | 15 |
| questions.md | MD | 1811 | 22 | 0 |
| README.md | MD | 810 | 11 | 0 |
| riders.csv | CSV | 4094 | 240 | 2 |
| stores.csv | CSV | 628 | 28 | 3 |

## 2. Primary & Foreign Key Findings

- `customers.csv`: 42,000 rows, 42,000 unique `customer_id`s (clean PK).
- `stores.csv`: 28 rows, 28 unique `store_id`s (clean PK).
- `riders.csv`: 240 rows, 240 unique `rider_id`s (clean PK).
- `experiment_assignment.csv`: 42,000 rows, 42,000 unique `customer_id`s (clean PK, 1:1 with `customers.csv`).
- Foreign key orphans in `orders.csv`: `customer_id` missing=917, `store_id` missing=0, `rider_id` (non-null) missing=0.

## 3. Identified Data Quality Issues in `orders.csv`

### A. Duplicate Records
- Exact duplicate rows across all columns in `orders.csv`: **1,133**
- Non-refund rows (`status != 'REFUNDED'`): **330,121** rows, **326,542** unique `order_id`s -> **3,579** duplicate `order_id` rows.
- Refund rows (`status == 'REFUNDED'`): **10,128** rows, **10,005** unique `order_id`s -> **123** duplicate refund `order_id`s.

### B. Order Status & Refunds
- Status distribution: `{'DELIVERED': 321328, 'REFUNDED': 10128, 'CANCELLED': 8793}`
- Refunds are stored as separate rows with `status == 'REFUNDED'`, `order_id` suffixed with `-R` (e.g. `O0306630-R`), and negative `gmv` (sum = -3,414,789.14).
- All 10,005 unique refunded base `order_id`s (after stripping `-R`) link to non-refund orders (0 unlinked).

### C. Test Orders
- `is_test` distribution: `{False: 339332, True: 917}`

### D. Inconsistent City Names
- `orders.csv` city values: `{'Bengaluru': 80300, 'Mumbai': 72839, 'Gurugram': 42640, 'Hyderabad': 42111, 'Bombay': 15687, 'mumbai': 15577, 'bengaluru ': 11624, 'Bangalore': 11578, 'BLR': 11501, 'Gurgaon': 9228, 'gurugram': 9088, 'hyderabad ': 9041, 'Hyd': 9035}`
- `customers.csv` city values: `{'Bengaluru': 14374, 'Mumbai': 12641, 'Gurugram': 7527, 'Hyderabad': 7458}`
- `stores.csv` city values: `{'Bengaluru': 7, 'Mumbai': 7, 'Gurugram': 7, 'Hyderabad': 7}`
- `riders.csv` city values: `{'Bengaluru': 60, 'Mumbai': 60, 'Gurugram': 60, 'Hyderabad': 60}`

### E. Timestamp & Timezone Inconsistencies
- `source_system` counts: `{'app': 238025, 'legacy_pos': 102224}`
- Timestamps ending with `Z` (UTC): **102,224**
- Cross-tab (`source_system` vs `ends_with_Z`): `{False: {'app': 238025, 'legacy_pos': 0}, True: {'app': 0, 'legacy_pos': 102224}}`
- Sample timestamps: `{'legacy_pos': ['2026-08-24T13:17:47Z', '2026-11-18T16:38:54Z', '2026-10-21T12:39:11Z'], 'app': ['2026-11-10 18:02:19', '2026-09-22 07:25:16', '2026-08-04 12:01:43']}`

### F. Missing Values
- Missing values by table/column: `{'orders': {'promo_code': 280899, 'delivered_minutes': 18921}, 'customers': {}, 'stores': {}, 'riders': {}, 'experiment_assignment': {}}`
- `delivered_minutes` null count by status: `{'CANCELLED': 8793, 'DELIVERED': 0, 'REFUNDED': 10128}`

### G. Experiment Assignment Structure
- Group counts: `{'free_delivery': 21098, 'control': 20902}`
- `assigned_at` values: `{'2026-09-28': 42000}`
