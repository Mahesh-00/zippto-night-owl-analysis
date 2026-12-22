-- =============================================================================
-- Zippto Night Owl - Phase 5: Detailed Unit Economics Analysis (MySQL 8)
-- =============================================================================

USE zippto_night_owl;

-- -----------------------------------------------------------------------------
-- 1. Night vs Day Overall Unit Economics Waterfall (Since Launch)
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
        COUNT(*) AS store_nights,
        COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS night_store_cost_inr
    FROM stores s
    CROSS JOIN launch_dates d
    CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
)
SELECT
    o.day_part,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(o.discount), 2) AS discounts_inr,
    ROUND(SUM(o.refund_amount), 2) AS refunds_inr,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 2) AS net_revenue_inr,
    ROUND(SUM(rc.rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(cs.packaging_cost_per_order), 2) AS packaging_cost_inr,
    ROUND(CASE WHEN o.day_part = 'Night' THEN MAX(nsn.night_store_cost_inr) ELSE 0 END, 2) AS night_store_cost_inr,
    ROUND(
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(rc.rider_cost_per_order)
        - SUM(cs.packaging_cost_per_order)
        - (CASE WHEN o.day_part = 'Night' THEN MAX(nsn.night_store_cost_inr) ELSE 0 END),
        2
    ) AS contribution_margin_inr,
    ROUND(
        (
            SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(rc.rider_cost_per_order)
            - SUM(cs.packaging_cost_per_order)
            - (CASE WHEN o.day_part = 'Night' THEN MAX(nsn.night_store_cost_inr) ELSE 0 END)
        ) / COUNT(*),
        2
    ) AS cm_per_order_inr
FROM orders o
JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
CROSS JOIN cost_sheet cs
CROSS JOIN night_store_nights nsn
WHERE o.status = 'DELIVERED'
  AND o.is_since_launch = 1
GROUP BY o.day_part
ORDER BY o.day_part DESC;

-- -----------------------------------------------------------------------------
-- 2. Night Unit Economics by City (Including All 896 Night Store-Nights)
-- -----------------------------------------------------------------------------
WITH RECURSIVE launch_dates AS (
    SELECT DATE('2026-09-28') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM launch_dates
    WHERE dt < (SELECT MAX(order_date_ist) FROM orders WHERE is_since_launch = 1)
),
city_store_nights AS (
    SELECT
        s.city,
        COUNT(*) AS store_nights,
        COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS night_store_cost_inr
    FROM stores s
    CROSS JOIN launch_dates d
    CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
    GROUP BY s.city
)
SELECT
    o.city,
    COUNT(*) AS night_orders,
    MAX(csn.store_nights) AS store_nights,
    ROUND(COUNT(*) / MAX(csn.store_nights), 2) AS orders_per_store_night,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(o.discount), 2) AS discounts_inr,
    ROUND(SUM(o.refund_amount), 2) AS refunds_inr,
    ROUND(SUM(o.delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 2) AS net_revenue_inr,
    ROUND(SUM(rc.rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(cs.packaging_cost_per_order), 2) AS packaging_cost_inr,
    ROUND(MAX(csn.night_store_cost_inr), 2) AS night_store_cost_inr,
    ROUND(
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(rc.rider_cost_per_order)
        - SUM(cs.packaging_cost_per_order)
        - MAX(csn.night_store_cost_inr),
        2
    ) AS contribution_margin_inr,
    ROUND(
        (
            SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(rc.rider_cost_per_order)
            - SUM(cs.packaging_cost_per_order)
            - MAX(csn.night_store_cost_inr)
        ) / COUNT(*),
        2
    ) AS cm_per_order_inr
FROM orders o
JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
CROSS JOIN cost_sheet cs
JOIN city_store_nights csn ON o.city = csn.city
WHERE o.status = 'DELIVERED'
  AND o.is_since_launch = 1
  AND o.is_night_order = 1
GROUP BY o.city
ORDER BY cm_per_order_inr ASC;

-- -----------------------------------------------------------------------------
-- 3. Night Contribution Margin by Hour (00:00 - 03:59 IST)
--    Allocates the ₹2,060,800 night store cost proportionally by hourly share
--    or shows pre-store-cost (variable CM) and fully allocated CM.
-- -----------------------------------------------------------------------------
WITH RECURSIVE launch_dates AS (
    SELECT DATE('2026-09-28') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM launch_dates
    WHERE dt < (SELECT MAX(order_date_ist) FROM orders WHERE is_since_launch = 1)
),
total_store_cost AS (
    SELECT COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS total_cost
    FROM stores s CROSS JOIN launch_dates d CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
),
night_totals AS (
    SELECT COUNT(*) AS total_night_orders
    FROM orders
    WHERE status = 'DELIVERED' AND is_since_launch = 1 AND is_night_order = 1
)
SELECT
    o.order_hour_ist,
    COUNT(*) AS night_orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 2) AS net_revenue_inr,
    ROUND(SUM(rc.rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(cs.packaging_cost_per_order), 2) AS packaging_cost_inr,
    ROUND(
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
        - SUM(rc.rider_cost_per_order)
        - SUM(cs.packaging_cost_per_order),
        2
    ) AS variable_cm_before_store_cost_inr,
    ROUND(
        (
            SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(rc.rider_cost_per_order)
            - SUM(cs.packaging_cost_per_order)
        ) / COUNT(*),
        2
    ) AS variable_cm_per_order_inr,
    ROUND(MAX(tsc.total_cost) * (COUNT(*) / MAX(nt.total_night_orders)), 2) AS allocated_store_cost_inr,
    ROUND(
        (
            SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee)
            - SUM(rc.rider_cost_per_order)
            - SUM(cs.packaging_cost_per_order)
            - MAX(tsc.total_cost) * (COUNT(*) / MAX(nt.total_night_orders))
        ) / COUNT(*),
        2
    ) AS fully_allocated_cm_per_order_inr
FROM orders o
JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
CROSS JOIN cost_sheet cs
CROSS JOIN total_store_cost tsc
CROSS JOIN night_totals nt
WHERE o.status = 'DELIVERED'
  AND o.is_since_launch = 1
  AND o.is_night_order = 1
GROUP BY o.order_hour_ist
ORDER BY o.order_hour_ist;

-- -----------------------------------------------------------------------------
-- 4. Store-Level Night Unit Economics (All 16 Night-Enabled Stores)
-- -----------------------------------------------------------------------------
WITH RECURSIVE launch_dates AS (
    SELECT DATE('2026-09-28') AS dt
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM launch_dates
    WHERE dt < (SELECT MAX(order_date_ist) FROM orders WHERE is_since_launch = 1)
),
store_nights AS (
    SELECT
        s.store_id,
        s.city,
        COUNT(*) AS store_nights,
        COUNT(*) * MAX(cs.night_store_cost_per_store_per_night_inr) AS store_cost_inr
    FROM stores s
    CROSS JOIN launch_dates d
    CROSS JOIN cost_sheet cs
    WHERE s.night_enabled = 1
    GROUP BY s.store_id, s.city
)
SELECT
    sn.store_id,
    sn.city,
    COUNT(o.order_id) AS night_orders,
    sn.store_nights,
    ROUND(COUNT(o.order_id) / sn.store_nights, 2) AS orders_per_night,
    ROUND(COALESCE(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0), 2) AS net_revenue_inr,
    ROUND(COALESCE(SUM(rc.rider_cost_per_order), 0), 2) AS rider_cost_inr,
    ROUND(COALESCE(SUM(cs.packaging_cost_per_order), 0), 2) AS packaging_cost_inr,
    ROUND(sn.store_cost_inr, 2) AS night_store_cost_inr,
    ROUND(
        COALESCE(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0)
        - COALESCE(SUM(rc.rider_cost_per_order), 0)
        - COALESCE(SUM(cs.packaging_cost_per_order), 0)
        - sn.store_cost_inr,
        2
    ) AS contribution_margin_inr,
    ROUND(
        (
            COALESCE(SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee), 0)
            - COALESCE(SUM(rc.rider_cost_per_order), 0)
            - COALESCE(SUM(cs.packaging_cost_per_order), 0)
            - sn.store_cost_inr
        ) / NULLIF(COUNT(o.order_id), 0),
        2
    ) AS cm_per_order_inr
FROM store_nights sn
LEFT JOIN orders o
    ON sn.store_id = o.store_id
   AND o.status = 'DELIVERED'
   AND o.is_since_launch = 1
   AND o.is_night_order = 1
LEFT JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
CROSS JOIN cost_sheet cs
GROUP BY sn.store_id, sn.city, sn.store_nights, sn.store_cost_inr
ORDER BY cm_per_order_inr ASC;
