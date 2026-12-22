-- =============================================================================
-- Zippto Night Owl - Phase 3: Database Validation Queries
-- =============================================================================

USE zippto_night_owl;

-- 1. Verify Row Counts Across All 8 Tables
SELECT 'customers' AS table_name, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'stores', COUNT(*) FROM stores
UNION ALL SELECT 'riders', COUNT(*) FROM riders
UNION ALL SELECT 'experiment_assignments', COUNT(*) FROM experiment_assignments
UNION ALL SELECT 'cost_rider_by_hour', COUNT(*) FROM cost_rider_by_hour
UNION ALL SELECT 'cost_sheet', COUNT(*) FROM cost_sheet
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'refunds', COUNT(*) FROM refunds;

-- 2. Verify Primary Key Uniqueness
SELECT
    COUNT(*) AS total_orders,
    COUNT(DISTINCT order_id) AS unique_order_ids
FROM orders;

SELECT
    COUNT(*) AS total_refunds,
    COUNT(DISTINCT refund_order_id) AS unique_refund_ids,
    COUNT(DISTINCT order_id) AS unique_refunded_base_orders
FROM refunds;

-- 3. Verify Foreign Key Integrity (Orphan Checks)
SELECT COUNT(*) AS orphan_order_customers
FROM orders o LEFT JOIN customers c ON o.customer_id = c.customer_id
WHERE c.customer_id IS NULL;

SELECT COUNT(*) AS orphan_order_stores
FROM orders o LEFT JOIN stores s ON o.store_id = s.store_id
WHERE s.store_id IS NULL;

SELECT COUNT(*) AS orphan_order_riders
FROM orders o LEFT JOIN riders r ON o.rider_id = r.rider_id
WHERE r.rider_id IS NULL;

SELECT COUNT(*) AS orphan_refund_orders
FROM refunds rf LEFT JOIN orders o ON rf.order_id = o.order_id
WHERE o.order_id IS NULL;

-- 4. Verify Order Status Breakdown & Missing Values
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(CASE WHEN delivered_minutes IS NULL THEN 1 ELSE 0 END) AS null_delivered_minutes,
    SUM(CASE WHEN is_on_time IS NULL THEN 1 ELSE 0 END) AS null_is_on_time
FROM orders
GROUP BY status;

-- 5. Verify Refund Totals & Zero Double-Counting
SELECT
    COUNT(*) AS refund_table_rows,
    ROUND(SUM(refund_amount), 2) AS refund_table_total_inr
FROM refunds;

SELECT
    SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) AS flagged_refund_orders,
    ROUND(SUM(refund_amount), 2) AS orders_table_refund_total_inr
FROM orders;

-- 6. Verify No Test Orders Exist
SELECT COUNT(*) AS test_order_count FROM orders WHERE is_test = 1;
