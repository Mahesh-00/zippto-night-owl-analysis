# Ask the Data — Accuracy Audit Report

## 1. Issue Identified
When testing `"highest revenue generated night"`, the initial `revenue_sales` handler ranked cities by **Net GMV** (`GMV - Refunds`) instead of **Net Revenue** (`0.22 * (GMV - Discount) + Delivery Fee`), and used a hardcoded interpretation string that referred to night-only results as overall post-launch results.

## 2. Fixes Applied
1. **Strict Metric Separation (`src/ask_data_engine.py`)**: Split `revenue_sales` into `net_revenue` (`Net Revenue = 0.22 * (GMV - Discount) + Delivery Fee`) and `net_gmv` (`Net GMV = GMV - Refunds`).
2. **Dynamic Scope-Accurate Interpretation**: Replaced hardcoded text with dynamically computed top-2 share and explicit scope labels (`post-launch night`, `post-launch day`, `post-launch overall`, `16-week overall`).
3. **Mandatory Metadata Strip (`app/pages/09_Ask_the_Data.py`)**: Every answer now displays `Metric`, `Date Range`, `Status`, `Time Period`, and `Cities`.

## 3. SQL Queries & Verified Results (Since Launch: `2026-09-28` to `2026-11-22` IST, `DELIVERED`)

### A. Night Net Revenue & Night Net GMV by City
```sql
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr,
    ROUND(SUM(0.22 * (gmv - discount) + delivery_fee), 2) AS net_revenue_inr
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1
  AND is_night_order = 1
GROUP BY city
ORDER BY net_revenue_inr DESC;
```

| Rank | City | Night Orders | Night Net Revenue (₹) | Night Net GMV (₹) |
|---:|---|---:|---:|---:|
| 1 | **Bengaluru** | 10,070 | **1,151,934.28** | **4,672,821.09** |
| 2 | Mumbai | 8,973 | 1,014,023.42 | 4,124,152.04 |
| 3 | Gurugram | 5,239 | 590,355.05 | 2,402,155.15 |
| 4 | Hyderabad | 5,061 | 580,268.83 | 2,362,027.70 |

### B. Overall Net Revenue & Net GMV by City (Since Launch)
| Rank | City | Orders | Overall Net Revenue (₹) | Overall Net GMV (₹) |
|---:|---|---:|---:|---:|
| 1 | **Bengaluru** | 58,749 | **7,908,524.64** | **32,123,771.74** |
| 2 | Mumbai | 53,326 | 7,177,319.68 | 29,164,027.49 |
| 3 | Gurugram | 31,009 | 4,183,615.17 | 17,017,372.66 |
| 4 | Hyderabad | 30,642 | 4,134,386.83 | 16,815,852.52 |

## 4. Audit Test Results
All 4 accuracy test cases (`highest revenue generated night`, `highest net gmv at night`, `Which city generated the highest net revenue?`, `Top city by Net GMV since launch?`) and all 34 total NL test cases passed with **0 discrepancies**.
