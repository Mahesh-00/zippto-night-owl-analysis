# Zippto Night Owl - 12 Business Questions & Answers (Phase 4)

All answers are computed from cleaned data (`DELIVERED` orders, IST timestamps, standardised cities, zero test orders, zero double-counted refunds) and validated between SQL (`sql/05_business_questions.sql`) and Python (`src/business_metrics.py`).

## Summary Answer Table

| # | Question | Answer | Notes |
|---:|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | status = 'DELIVERED' across all 16 weeks |
| 2 | Net GMV (GMV - Refunds) by city since launch & rank | **#1 Bengaluru: ₹32,123,771.74; #2 Mumbai: ₹29,164,027.49; #3 Gurugram: ₹17,017,372.66; #4 Hyderabad: ₹16,815,852.52** | Since launch (2026-09-28 IST), DELIVERED orders |
| 3 | Night order share since launch (%) | **16.89% (29,343 / 173,726)** | Night = 00:00-04:00 IST |
| 4 | Average Order Value (GMV) for Night vs Day since launch | **Night: ₹475.08 | Day: ₹575.30** | Day AOV = ₹575.30 |
| 5 | On-time delivery % for Night vs Day since launch | **Night: 80.31% | Day: 66.58%** | Day On-Time = 66.58% |
| 6 | Contribution margin per order for Night vs Day since launch | **Night: ₹-21.52 | Day: ₹97.17** | Includes all 896 store-nights (₹2,060,800); Day CM/order = ₹97.17 |
| 7 | City with most negative contribution margin per night order | **Hyderabad (₹-52.14/order)** | Hyderabad: ₹-52.14; Gurugram: ₹-50.65; Mumbai: ₹-9.41; Bengaluru: ₹-1.77 |
| 8 | Night repeat rate (>=2 night orders / >=1 night order) | **85.72% (7,687 / 8,968)** | Since launch, DELIVERED night orders |
| 9 | Refund rate (Refunded GMV / GMV %) for Night vs Day since launch | **Night: 2.72% | Day: 1.81%** | Day Refund Rate = 1.81% |
| 10 | Duplicate order rows removed during cleaning | **3,702** | 1,133 exact + 2,569 non-exact duplicate order_ids |
| 11 | Raw rows with timestamps stamped in UTC | **102,224** | legacy_pos rows ending in 'Z' |
| 12 | Experiment: Night orders per assigned user & % lift | **free_delivery: 0.7467 | control: 0.6501 | Lift: +14.86%** | Denominator = assigned users (21,098 treatment, 20,902 control) |

## Detailed Breakdowns

### Q2: Net GMV by City Since Launch

| Rank | City | Delivered Orders | Gross GMV (₹) | Refunded GMV (₹) | Net GMV (₹) |
|---:|---|---:|---:|---:|---:|
| 1 | Bengaluru | 58,749 | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
| 2 | Mumbai | 53,326 | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
| 3 | Gurugram | 31,009 | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
| 4 | Hyderabad | 30,642 | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

### Q6: Contribution Margin per Order (Night vs Day Since Launch)

- **Official Formula (`cost_sheet.json`)**: `Net Revenue = 0.22 * (GMV - Discount) + Delivery Fee`; `Contribution Margin = Net Revenue - Rider Cost - Packaging (₹7/order) - Night Store Cost (₹2,300/store-night across all 16 night-enabled stores × 56 nights = 896 store-nights = ₹2,060,800)`.

| Day Part | Orders | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Store Cost (₹) | Contribution Margin (₹) | CM / Order (₹) | CM / Order After Refunds (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Day | 144,383 | 20,067,264.76 | 5,026,270.00 | 1,010,681.00 | 0.00 | 14,030,313.76 | **97.17** | 86.76 |
| Night | 29,343 | 3,336,581.57 | 1,701,894.00 | 205,401.00 | 2,060,800.00 | -631,513.43 | **-21.52** | -34.44 |

### Q7: City-Level Night Contribution Margin Since Launch

| City | Night Orders | Store-Nights | Net Revenue (₹) | Total Cost (₹) | Night CM (₹) | Night CM / Order (₹) |
|---|---:|---:|---:|---:|---:|---:|
| Hyderabad | 5,061 | 224 | 580,268.83 | 844,165.00 | -263,896.17 | **-52.14** |
| Gurugram | 5,239 | 224 | 590,355.05 | 855,735.00 | -265,379.95 | **-50.65** |
| Mumbai | 8,973 | 224 | 1,014,023.42 | 1,098,445.00 | -84,421.58 | **-9.41** |
| Bengaluru | 10,070 | 224 | 1,151,934.28 | 1,169,750.00 | -17,815.72 | **-1.77** |

### Q12: Free-Delivery Experiment (Night Orders per Assigned User)

| Group | Assigned Users | Night Orders | Night Orders / Assigned User |
|---|---:|---:|---:|
| `control` | 20,902 | 13,589 | 0.650129 |
| `free_delivery` | 21,098 | 15,754 | 0.746706 |

- **Relative Lift (`free_delivery` vs `control`)**: **+14.86%**

## SQL Reference (`sql/05_business_questions.sql`)

```sql
-- =============================================================================
-- Zippto Night Owl - Phase 4: The 12 Business Questions (MySQL 8)
-- Definitions:
--   Night = 00:00 to 04:00 IST (order_hour_ist IN (0, 1, 2, 3); is_night_order = 1)
--   Day   = all other hours (is_night_order = 0)
--   Since launch = created_at_ist >= '2026-09-28 00:00:00' (is_since_launch = 1)
--   Cleaned delivered orders = status = 'DELIVERED'
-- =============================================================================

USE zippto_night_owl;

-- -----------------------------------------------------------------------------
-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM orders
WHERE status = 'DELIVERED';

-- -----------------------------------------------------------------------------
-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank cities.
-- -----------------------------------------------------------------------------
SELECT
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv) - SUM(refund_amount), 2) AS net_gmv_inr,
    RANK() OVER (ORDER BY (SUM(gmv) - SUM(refund_amount)) DESC) AS city_rank
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- -----------------------------------------------------------------------------
-- Q3: What share of orders since launch are night orders (%)?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_delivered_orders_since_launch,
    SUM(CASE WHEN is_night_order = 1 THEN 1 ELSE 0 END) AS night_delivered_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night_order = 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_order_share_pct
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1;

-- -----------------------------------------------------------------------------
-- Q4: What is the average order value (GMV) of night orders and day orders since launch?
-- -----------------------------------------------------------------------------
SELECT
    day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_inr
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- -----------------------------------------------------------------------------
-- Q5: What is the on-time % (delivered <= promised minutes) for night and day since launch?
-- -----------------------------------------------------------------------------
SELECT
    day_part,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN is_on_time = 1 THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * SUM(CASE WHEN is_on_time = 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS on_time_pct
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- -----------------------------------------------------------------------------
-- Q6: Contribution margin per order for night and day orders since launch.
--     Net Revenue = 22% * (GMV - discount) + delivery_fee (from cost_sheet.json)
--     Costs = rider_cost + packaging_cost (7.0) + night_store_cost (2300/store-night)
--     Includes ALL night-enabled store-nights since launch (including 0-order nights).
-- -----------------------------------------------------------------------------
WITH RECURSIVE launch_dates AS (
    SELECT DATE('2026-09-28') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM launch_dates
    WHERE dt < (SELECT MAX(order_date_ist) FROM orders WHERE is_since_launch = 1)
),
night_store_nights AS (
    SELECT
        COUNT(*) AS total_store_nights,
        COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS total_night_store_cost_inr
    FROM stores s
    CROSS JOIN launch_dates d
    CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
),
order_economics AS (
    SELECT
        o.day_part,
        COUNT(*) AS delivered_orders,
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_inr,
        SUM(rc.rider_cost_per_order) AS rider_cost_inr,
        SUM(cs.packaging_cost_per_order) AS packaging_cost_inr,
        SUM(o.refund_amount) AS refunded_gmv_inr
    FROM orders o
    JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
    CROSS JOIN cost_sheet cs
    WHERE o.status = 'DELIVERED'
      AND o.is_since_launch = 1
    GROUP BY o.day_part
)
SELECT
    oe.day_part,
    oe.delivered_orders,
    ROUND(oe.net_revenue_inr, 2) AS net_revenue_inr,
    ROUND(oe.rider_cost_inr, 2) AS rider_cost_inr,
    ROUND(oe.packaging_cost_inr, 2) AS packaging_cost_inr,
    ROUND(CASE WHEN oe.day_part = 'Night' THEN nsn.total_night_store_cost_inr ELSE 0 END, 2) AS night_store_cost_inr,
    ROUND(
        oe.net_revenue_inr
        - oe.rider_cost_inr
        - oe.packaging_cost_inr
        - (CASE WHEN oe.day_part = 'Night' THEN nsn.total_night_store_cost_inr ELSE 0 END),
        2
    ) AS contribution_margin_inr,
    ROUND(
        (
            oe.net_revenue_inr
            - oe.rider_cost_inr
            - oe.packaging_cost_inr
            - (CASE WHEN oe.day_part = 'Night' THEN nsn.total_night_store_cost_inr ELSE 0 END)
        ) / oe.delivered_orders,
        2
    ) AS contribution_margin_per_order_inr
FROM order_economics oe
CROSS JOIN night_store_nights nsn
ORDER BY oe.day_part DESC;

-- -----------------------------------------------------------------------------
-- Q7: Which city has the most negative contribution margin per night order?
-- -----------------------------------------------------------------------------
WITH RECURSIVE launch_dates AS (
    SELECT DATE('2026-09-28') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM launch_dates
    WHERE dt < (SELECT MAX(order_date_ist) FROM orders WHERE is_since_launch = 1)
),
city_night_store_costs AS (
    SELECT
        s.city,
        COUNT(*) AS store_nights,
        COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS night_store_cost_inr
    FROM stores s
    CROSS JOIN launch_dates d
    CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
    GROUP BY s.city
),
city_night_orders AS (
    SELECT
        o.city,
        COUNT(*) AS night_delivered_orders,
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_inr,
        SUM(rc.rider_cost_per_order) AS rider_cost_inr,
        SUM(cs.packaging_cost_per_order) AS packaging_cost_inr
    FROM orders o
    JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
    CROSS JOIN cost_sheet cs
    WHERE o.status = 'DELIVERED'
      AND o.is_since_launch = 1
      AND o.is_night_order = 1
    GROUP BY o.city
)
SELECT
    cno.city,
    cno.night_delivered_orders,
    cnsc.store_nights,
    ROUND(cno.net_revenue_inr, 2) AS net_revenue_inr,
    ROUND(cno.rider_cost_inr + cno.packaging_cost_inr + cnsc.night_store_cost_inr, 2) AS total_night_cost_inr,
    ROUND(cno.net_revenue_inr - (cno.rider_cost_inr + cno.packaging_cost_inr + cnsc.night_store_cost_inr), 2) AS night_cm_inr,
    ROUND((cno.net_revenue_inr - (cno.rider_cost_inr + cno.packaging_cost_inr + cnsc.night_store_cost_inr)) / cno.night_delivered_orders, 2) AS night_cm_per_order_inr
FROM city_night_orders cno
JOIN city_night_store_costs cnsc ON cno.city = cnsc.city
ORDER BY night_cm_per_order_inr ASC;

-- -----------------------------------------------------------------------------
-- Q8: Night repeat rate (% of night customers since launch with >= 2 night orders)
-- -----------------------------------------------------------------------------
WITH night_cust_counts AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders
    WHERE status = 'DELIVERED'
      AND is_since_launch = 1
      AND is_night_order = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers_1plus,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS night_customers_2plus,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM night_cust_counts;

-- -----------------------------------------------------------------------------
-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
-- -----------------------------------------------------------------------------
SELECT
    day_part,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_pct
FROM orders
WHERE status = 'DELIVERED'
  AND is_since_launch = 1
GROUP BY day_part
ORDER BY day_part DESC;

-- -----------------------------------------------------------------------------
-- Q10: Duplicate order rows removed (audited from Phase 2 cleaning log)
-- Note: Cleaned MySQL table contains 0 duplicates; see reports/cleaning_summary.csv
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS cleaned_orders_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids_remaining
FROM orders;

-- -----------------------------------------------------------------------------
-- Q11: Raw rows with timestamps stamped in UTC (legacy_pos 'Z' timestamps)
-- Note: Raw CSV audit = 102,224 rows; below shows remaining legacy_pos rows in cleaned orders
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*) AS cleaned_orders_originating_as_utc
FROM orders
WHERE created_at_raw LIKE '%Z';

-- -----------------------------------------------------------------------------
-- Q12: Experiment: night orders per assigned user (free_delivery vs control) & % lift
-- -----------------------------------------------------------------------------
WITH user_night_orders AS (
    SELECT
        ea.experiment_group,
        ea.customer_id,
        COUNT(o.order_id) AS night_orders
    FROM experiment_assignments ea
    LEFT JOIN orders o
        ON ea.customer_id = o.customer_id
       AND o.status = 'DELIVERED'
       AND o.is_since_launch = 1
       AND o.is_night_order = 1
    GROUP BY ea.experiment_group, ea.customer_id
),
group_summary AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        SUM(night_orders) / COUNT(*) AS night_orders_per_user
    FROM user_night_orders
    GROUP BY experiment_group
)
SELECT
    gs.experiment_group,
    gs.assigned_users,
    gs.total_night_orders,
    ROUND(gs.night_orders_per_user, 6) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN gs.experiment_group = 'free_delivery' THEN gs.night_orders_per_user END) OVER ()
            - MAX(CASE WHEN gs.experiment_group = 'control' THEN gs.night_orders_per_user END) OVER ()
        ) / MAX(CASE WHEN gs.experiment_group = 'control' THEN gs.night_orders_per_user END) OVER (),
        4
    ) AS lift_pct_free_delivery_vs_control
FROM group_summary gs
ORDER BY gs.experiment_group DESC;

```
