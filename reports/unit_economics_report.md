# Zippto Night Owl - Unit Economics Report (Phase 5)

## 1. Methodology & Refund Treatment
- **Official Net Revenue (`cost_sheet.json`)**: `0.22 * (GMV - Discount) + Delivery Fee`.
- **Direct Variable Costs**: Hourly Rider Cost (`₹58` for 00–03 IST, `₹42` for 04–05 & 22–23 IST, `₹34` for 06–21 IST) + Packaging (`₹7/order`).
- **Night Store Operating Cost**: `₹2,300` per night-enabled store per night across all **896** store-nights (`16 stores × 56 nights` since `2026-09-28`, including zero-order store-nights) = **₹2,060,800**.
- **Refund Transparency**: Both official `cost_sheet.json` Contribution Margin (`cm_per_order_inr`) and Refund-Adjusted Contribution Margin (`cm_after_refunds_per_order_inr`, subtracting full refunded GMV) are shown. Contribution Margin is **not** Net Profit (excludes corporate overhead, tech, marketing).

## 2. Night vs Day Unit Economics (Actual)

| day_part | delivered_orders | gross_gmv_inr | discounts_inr | refunds_inr | delivery_fee_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | variable_cm_inr | variable_cm_per_order_inr | contribution_margin_inr | cm_per_order_inr | cm_after_refunds_inr | cm_after_refunds_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night | 29343 | 13,940,154.26 | 318,078.94 | 378,998.28 | 339,725.00 | 3,336,581.57 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | 1,429,286.57 | 48.71 | -631,513.43 | -21.52 | -1,010,511.71 | -34.44 |
| Day | 144383 | 83,063,651.18 | 1,693,106.82 | 1,503,782.75 | 2,165,745.00 | 20,067,264.76 | 5,026,270.00 | 1,010,681.00 | 0.00 | 14,030,313.76 | 97.17 | 14,030,313.76 | 97.17 | 12,526,531.01 | 86.76 |

## 3. Night Unit Economics by City (Actual)

| city | delivered_orders | gross_gmv_inr | discounts_inr | refunds_inr | delivery_fee_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | variable_cm_inr | variable_cm_per_order_inr | contribution_margin_inr | cm_per_order_inr | cm_after_refunds_inr | cm_after_refunds_per_order_inr | store_nights | orders_per_store_night |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | 5061 | 2,420,228.80 | 56,052.32 | 58,201.10 | 60,150.00 | 580,268.83 | 293,538.00 | 35,427.00 | 515,200.00 | 251,303.83 | 49.65 | -263,896.17 | -52.14 | -322,097.27 | -63.64 | 224 | 22.59 |
| Gurugram | 5239 | 2,469,618.56 | 57,209.25 | 67,463.41 | 59,625.00 | 590,355.05 | 303,862.00 | 36,673.00 | 515,200.00 | 249,820.05 | 47.68 | -265,379.95 | -50.65 | -332,843.36 | -63.53 | 224 | 23.39 |
| Mumbai | 8973 | 4,243,680.65 | 96,642.38 | 119,528.61 | 101,675.00 | 1,014,023.42 | 520,434.00 | 62,811.00 | 515,200.00 | 430,778.42 | 48.01 | -84,421.58 | -9.41 | -203,950.19 | -22.73 | 224 | 40.06 |
| Bengaluru | 10070 | 4,806,626.25 | 108,174.99 | 133,805.16 | 118,275.00 | 1,151,934.28 | 584,060.00 | 70,490.00 | 515,200.00 | 497,384.28 | 49.39 | -17,815.72 | -1.77 | -151,620.88 | -15.06 | 224 | 44.96 |

## 4. Night Unit Economics by Hour 00:00–03:59 IST (Actual)

| order_hour_ist | delivered_orders | gross_gmv_inr | discounts_inr | refunds_inr | delivery_fee_inr | net_revenue_inr | rider_cost_inr | packaging_cost_inr | night_store_cost_inr | variable_cm_inr | variable_cm_per_order_inr | contribution_margin_inr | cm_per_order_inr | cm_after_refunds_inr | cm_after_refunds_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 12281 | 5,841,368.25 | 131,265.48 | 163,522.59 | 142,000.00 | 1,398,222.61 | 712,298.00 | 85,967.00 | 862,511.84 | 599,957.61 | 48.85 | -262,554.23 | -21.38 | 436,435.02 | 35.54 |
| 1 | 8796 | 4,164,579.29 | 96,179.62 | 102,756.04 | 100,625.00 | 995,672.93 | 510,168.00 | 61,572.00 | 617,755.40 | 423,932.93 | 48.20 | -193,822.48 | -22.04 | 321,176.89 | 36.51 |
| 2 | 5303 | 2,519,532.77 | 58,462.73 | 66,655.49 | 62,750.00 | 604,185.41 | 307,574.00 | 37,121.00 | 372,437.12 | 259,490.41 | 48.93 | -112,946.71 | -21.30 | 192,834.92 | 36.36 |
| 3 | 2963 | 1,414,673.95 | 32,171.11 | 46,064.16 | 34,350.00 | 338,500.62 | 171,854.00 | 20,741.00 | 208,095.64 | 145,905.62 | 49.24 | -62,190.02 | -20.99 | 99,841.46 | 33.70 |

## 5. Break-Even & Sensitivity Analysis (Hypothetical Scenarios)

- **Current Night Density**: **32.75** orders per store-night (`29,343 / 896`).
- **Break-Even Density Required (at current variable CM/order)**: **47.22** orders per store-night (`₹2,300 / variable CM per order`).

| scenario | night_orders | store_nights | orders_per_store_night | net_revenue_inr | total_cost_inr | contribution_margin_inr | cm_per_order_inr |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0. Actual Baseline (All 4 Cities) | 29,343.00 | 896 | 32.75 | 3,336,581.57 | 3,968,095.00 | -631,513.43 | -21.52 |
| 1. +₹15 Delivery Fee (Flat) | 29,343.00 | 896 | 32.75 | 3,776,726.57 | 3,968,095.00 | -191,368.43 | -6.52 |
| 2. Eliminate Night Discounts (-100%) | 29,343.00 | 896 | 32.75 | 3,406,558.94 | 3,968,095.00 | -561,536.06 | -19.14 |
| 3. +50% Night Order Volume | 44,014.00 | 896 | 49.12 | 5,004,872.36 | 4,921,742.50 | 83,129.86 | 1.89 |
| 4. Operate Bengaluru & Mumbai Only | 19,043.00 | 448 | 42.51 | 2,165,957.70 | 2,268,195.00 | -102,237.30 | -5.37 |
| 5. Bengaluru & Mumbai + ₹15 Fee + 20% Volume Growth | 22,852.00 | 448 | 51.01 | 2,941,923.24 | 2,515,754.00 | 426,169.24 | 18.65 |
