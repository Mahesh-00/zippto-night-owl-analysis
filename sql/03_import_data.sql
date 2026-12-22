-- =============================================================================
-- Zippto Night Owl - Phase 3: Import Cleaned CSV Data into MySQL 8
-- Note: Enable local_infile on server/client if using LOAD DATA LOCAL INFILE,
-- or run `python src/database.py` for automated loading.
-- =============================================================================

USE zippto_night_owl;

-- Optional: Enable local_infile if permitted by your MySQL user privileges
-- SET GLOBAL local_infile = 1;

-- 1. Load customers
LOAD DATA LOCAL INFILE 'data/processed/clean_customers.csv'
INTO TABLE customers
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(customer_id, city, signup_date);

-- 2. Load stores
LOAD DATA LOCAL INFILE 'data/processed/clean_stores.csv'
INTO TABLE stores
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(store_id, city, @v_night_enabled)
SET night_enabled = IF(LOWER(TRIM(@v_night_enabled)) IN ('true', '1'), 1, 0);

-- 3. Load riders
LOAD DATA LOCAL INFILE 'data/processed/clean_riders.csv'
INTO TABLE riders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(rider_id, city);

-- 4. Load experiment_assignments
LOAD DATA LOCAL INFILE 'data/processed/clean_experiment_assignments.csv'
INTO TABLE experiment_assignments
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(customer_id, experiment_group, assigned_at);

-- 5. Load cost_rider_by_hour
LOAD DATA LOCAL INFILE 'data/raw/cost_rider_by_hour.csv'
INTO TABLE cost_rider_by_hour
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(hour_ist, rider_cost_per_order);

-- 6. Insert cost_sheet (from data/raw/cost_sheet.json)
INSERT INTO cost_sheet (
    gross_margin_on_goods,
    packaging_cost_per_order,
    night_store_cost_per_store_per_night_inr,
    notes
) VALUES (
    0.2200,
    7.00,
    2300.00,
    'Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night''s orders.'
);

-- 7. Load orders (from data/processed/cleaned_orders.csv)
LOAD DATA LOCAL INFILE 'data/processed/cleaned_orders.csv'
INTO TABLE orders
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    order_id, customer_id, store_id, rider_id, city, @skip_created_at,
    source_system, status, gmv, discount, delivery_fee, promo_code,
    promised_minutes, @v_delivered_minutes, @v_is_test,
    created_at_raw, created_at_ist, @skip_city_raw, @skip_refund_oid,
    refund_amount, @skip_refund_ts, @v_is_refunded,
    order_date_ist, order_hour_ist, day_part, @v_is_night,
    @v_is_launch, week_number, @v_is_on_time
)
SET
    delivered_minutes = NULLIF(TRIM(@v_delivered_minutes), ''),
    is_test           = IF(LOWER(TRIM(@v_is_test)) IN ('true', '1'), 1, 0),
    is_refunded       = IF(LOWER(TRIM(@v_is_refunded)) IN ('true', '1'), 1, 0),
    is_night_order    = IF(LOWER(TRIM(@v_is_night)) IN ('true', '1'), 1, 0),
    is_since_launch   = IF(LOWER(TRIM(@v_is_launch)) IN ('true', '1'), 1, 0),
    is_on_time        = CASE
                            WHEN TRIM(@v_is_on_time) = '' THEN NULL
                            WHEN LOWER(TRIM(@v_is_on_time)) IN ('true', '1') THEN 1
                            ELSE 0
                        END;

-- 8. Load refunds (from data/processed/clean_refunds.csv)
LOAD DATA LOCAL INFILE 'data/processed/clean_refunds.csv'
INTO TABLE refunds
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n'
IGNORE 1 LINES
(
    refund_order_id, order_id, customer_id, store_id, rider_id,
    city, refund_created_at_ist, created_at_raw, source_system,
    refund_amount, refund_gmv_raw
);
