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
