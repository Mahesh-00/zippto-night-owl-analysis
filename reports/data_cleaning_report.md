# Zippto Night Owl - Data Cleaning Report (Phase 2)

## 1. Cleaning Pipeline Summary

| step | issue | rows_affected | cleaning_method | rows_before | rows_after |
| --- | --- | --- | --- | --- | --- |
| 1 | Mixed UTC and IST timestamps | 102224 | Converted legacy_pos ('Z' UTC) timestamps to Asia/Kolkata (+05:30) IST; preserved raw timestamp in created_at_raw. | 340249 | 340249 |
| 2 | Inconsistent city spellings & trailing spaces | 102359 | Mapped aliases (Bangalore/BLR/bengaluru -> Bengaluru, Bombay/mumbai -> Mumbai, Gurgaon/gurugram -> Gurugram, Hyd/hyderabad -> Hyderabad). | 340249 | 340249 |
| 3 | Exact duplicate rows across all raw columns | 1133 | Removed exact duplicate rows keeping first occurrence. | 340249 | 339116 |
| 4 | Non-exact duplicate order_ids (app vs legacy_pos / city variants) | 2569 | Verified 0 business-field conflicts after IST + city normalisation; retained app over legacy_pos. | 339116 | 336547 |
| 5 | Test / QA orders (is_test == True, C_TEST_QA) | 900 | Excluded all test orders from analytical dataset. | 336547 | 335647 |
| 6 | Negative refund rows mixed into orders table | 10005 | Separated REFUNDED rows (-R suffix) into clean_refunds.csv and linked refund_amount & is_refunded onto original orders. | 335647 | 325642 |
| 7 | Missing promo_code and delivered_minutes on non-delivered orders | 8661 | Replaced missing promo_code with 'NONE'; preserved NaN in delivered_minutes for CANCELLED orders (never imputed 0). | 325642 | 325642 |

## 2. Final Record Counts & Validation

- **Raw rows (`orders.csv`)**: 340,249
- **UTC timestamps converted to IST**: 102,224
- **City values standardised**: 102,359
- **Exact duplicate rows removed**: 1,133
- **Non-exact duplicate `order_id` rows removed (after IST + city normalisation)**: 2,569
- **Total duplicate rows removed**: 3,702
- **Test orders excluded (`is_test == True`)**: 900
- **Refund rows separated & linked (`clean_refunds.csv`)**: 10,005
- **Final `cleaned_orders.csv` rows**: 325,642 (325,642 unique `order_id`s)
  - `DELIVERED`: 316,981
  - `CANCELLED`: 8,661
- **IST Date Range**: `2026-08-03 06:00:31` to `2026-11-22 23:59:33`

## 3. Duplicate Investigation Finding

All duplicate `order_id` pairs (`app` vs `legacy_pos`, `app` vs `app`, `legacy_pos` vs `legacy_pos`) were checked across all 13 business columns after converting UTC timestamps to IST and standardising city spellings. **Zero conflicting values** were found. We retained `app` over `legacy_pos` deterministically and logged every duplicate pair in `reports/duplicate_resolution_log.csv`.
