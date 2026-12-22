-- =============================================================================
-- Zippto Night Owl - Phase 6: A/B Experiment Analysis (MySQL 8)
-- Randomisation unit: customer_id (assigned_users: free_delivery vs control)
-- =============================================================================

USE zippto_night_owl;

-- -----------------------------------------------------------------------------
-- 1. Randomisation Balance Check: City Distribution & Pre-Launch (Weeks 1-8)
-- -----------------------------------------------------------------------------
SELECT
    ea.experiment_group,
    c.city,
    COUNT(DISTINCT ea.customer_id) AS assigned_users,
    COUNT(o.order_id) AS pre_launch_orders,
    ROUND(COUNT(o.order_id) / COUNT(DISTINCT ea.customer_id), 4) AS pre_launch_orders_per_user,
    ROUND(COALESCE(SUM(o.gmv), 0) / COUNT(DISTINCT ea.customer_id), 2) AS pre_launch_gmv_per_user
FROM experiment_assignments ea
JOIN customers c ON ea.customer_id = c.customer_id
LEFT JOIN orders o
    ON ea.customer_id = o.customer_id
   AND o.status = 'DELIVERED'
   AND o.is_since_launch = 0
GROUP BY ea.experiment_group, c.city
ORDER BY c.city, ea.experiment_group DESC;

-- -----------------------------------------------------------------------------
-- 2. User-Level Experiment Summary Since Launch (Denominator = Assigned Users)
-- -----------------------------------------------------------------------------
WITH user_metrics AS (
    SELECT
        ea.experiment_group,
        ea.customer_id,
        SUM(CASE WHEN o.is_night_order = 1 THEN 1 ELSE 0 END) AS night_orders,
        COUNT(o.order_id) AS total_orders,
        COALESCE(SUM(CASE WHEN o.is_night_order = 1 THEN o.gmv ELSE 0 END), 0) AS night_gmv,
        COALESCE(SUM(o.gmv), 0) AS total_gmv,
        COALESCE(SUM(
            CASE WHEN o.is_night_order = 1
                 THEN cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
                      - rc.rider_cost_per_order - cs.packaging_cost_per_order
                 ELSE 0 END
        ), 0) AS night_variable_cm,
        COALESCE(SUM(
            cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
            - rc.rider_cost_per_order - cs.packaging_cost_per_order
        ), 0) AS total_variable_cm
    FROM experiment_assignments ea
    LEFT JOIN orders o
        ON ea.customer_id = o.customer_id
       AND o.status = 'DELIVERED'
       AND o.is_since_launch = 1
    LEFT JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
    CROSS JOIN cost_sheet cs
    GROUP BY ea.experiment_group, ea.customer_id
)
SELECT
    experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) AS converted_night_users,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_conversion_pct,
    SUM(night_orders) AS total_night_orders,
    ROUND(AVG(night_orders), 4) AS night_orders_per_user,
    SUM(total_orders) AS total_orders_since_launch,
    ROUND(AVG(total_orders), 4) AS total_orders_per_user,
    ROUND(SUM(night_gmv) / NULLIF(SUM(night_orders), 0), 2) AS night_aov_inr,
    ROUND(AVG(night_gmv), 2) AS night_gmv_per_user_inr,
    ROUND(AVG(night_variable_cm), 2) AS night_var_cm_per_user_inr,
    ROUND(SUM(night_variable_cm) / NULLIF(SUM(night_orders), 0), 2) AS night_var_cm_per_order_inr,
    ROUND(AVG(total_variable_cm), 2) AS total_var_cm_per_user_inr
FROM user_metrics
GROUP BY experiment_group
ORDER BY experiment_group DESC;

-- -----------------------------------------------------------------------------
-- 3. Week-by-Week Novelty Effect Check (Weeks 9-16)
-- -----------------------------------------------------------------------------
WITH group_sizes AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment_assignments
    GROUP BY experiment_group
)
SELECT
    o.week_number,
    ea.experiment_group,
    gs.assigned_users,
    COUNT(DISTINCT o.customer_id) AS active_night_users,
    COUNT(o.order_id) AS night_orders,
    ROUND(COUNT(o.order_id) / gs.assigned_users, 4) AS night_orders_per_user,
    ROUND(AVG(o.gmv), 2) AS night_aov_inr,
    ROUND(
        SUM(cs.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
            - rc.rider_cost_per_order - cs.packaging_cost_per_order) / COUNT(o.order_id),
        2
    ) AS night_var_cm_per_order_inr
FROM orders o
JOIN experiment_assignments ea ON o.customer_id = ea.customer_id
JOIN group_sizes gs ON ea.experiment_group = gs.experiment_group
JOIN cost_rider_by_hour rc ON o.order_hour_ist = rc.hour_ist
CROSS JOIN cost_sheet cs
WHERE o.status = 'DELIVERED'
  AND o.is_since_launch = 1
  AND o.is_night_order = 1
GROUP BY o.week_number, ea.experiment_group, gs.assigned_users
ORDER BY o.week_number, ea.experiment_group DESC;
