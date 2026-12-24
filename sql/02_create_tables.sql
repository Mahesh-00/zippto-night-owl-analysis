-- =============================================================================
-- Zippto Night Owl - Phase 3: Create Relational Schema
-- Target RDBMS: MySQL (verified on MySQL Community Server - GPL 26.7.0)
-- =============================================================================

USE zippto_night_owl;

-- Drop child tables before parent tables if recreating
DROP TABLE IF EXISTS refunds;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS experiment_assignments;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS stores;
DROP TABLE IF EXISTS riders;
DROP TABLE IF EXISTS cost_rider_by_hour;
DROP TABLE IF EXISTS cost_sheet;

-- 1. Customers Dimension
CREATE TABLE customers (
    customer_id VARCHAR(20) NOT NULL,
    city        VARCHAR(30) NOT NULL,
    signup_date DATE        NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    INDEX idx_customers_city (city),
    INDEX idx_customers_signup (signup_date)
) ENGINE=InnoDB;

-- 2. Stores Dimension
CREATE TABLE stores (
    store_id      VARCHAR(20) NOT NULL,
    city          VARCHAR(30) NOT NULL,
    night_enabled BOOLEAN     NOT NULL,
    CONSTRAINT pk_stores PRIMARY KEY (store_id),
    INDEX idx_stores_city (city),
    INDEX idx_stores_night (night_enabled)
) ENGINE=InnoDB;

-- 3. Riders Dimension
CREATE TABLE riders (
    rider_id VARCHAR(20) NOT NULL,
    city     VARCHAR(30) NOT NULL,
    CONSTRAINT pk_riders PRIMARY KEY (rider_id),
    INDEX idx_riders_city (city)
) ENGINE=InnoDB;

-- 4. Experiment Assignments (1:1 with customers)
CREATE TABLE experiment_assignments (
    customer_id      VARCHAR(20) NOT NULL,
    experiment_group VARCHAR(20) NOT NULL,
    assigned_at      DATE        NOT NULL,
    CONSTRAINT pk_experiment_assignments PRIMARY KEY (customer_id),
    CONSTRAINT fk_exp_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_exp_group CHECK (experiment_group IN ('free_delivery', 'control')),
    INDEX idx_exp_group (experiment_group)
) ENGINE=InnoDB;

-- 5. Rider Cost by Hour Lookup
CREATE TABLE cost_rider_by_hour (
    hour_ist            TINYINT       NOT NULL,
    rider_cost_per_order DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_cost_rider_by_hour PRIMARY KEY (hour_ist),
    CONSTRAINT chk_hour_range CHECK (hour_ist BETWEEN 0 AND 23)
) ENGINE=InnoDB;

-- 6. Cost Sheet Configuration
CREATE TABLE cost_sheet (
    cost_id                                INT           NOT NULL AUTO_INCREMENT,
    gross_margin_on_goods                  DECIMAL(6,4)  NOT NULL,
    packaging_cost_per_order               DECIMAL(10,2) NOT NULL,
    night_store_cost_per_store_per_night_inr DECIMAL(10,2) NOT NULL,
    notes                                  TEXT          NULL,
    CONSTRAINT pk_cost_sheet PRIMARY KEY (cost_id)
) ENGINE=InnoDB;

-- 7. Orders Fact Table (DELIVERED and CANCELLED; refunds stored separately & linked)
CREATE TABLE orders (
    order_id              VARCHAR(20)   NOT NULL,
    customer_id           VARCHAR(20)   NOT NULL,
    store_id              VARCHAR(20)   NOT NULL,
    rider_id              VARCHAR(20)   NOT NULL,
    city                  VARCHAR(30)   NOT NULL,
    created_at_raw        VARCHAR(30)   NOT NULL,
    created_at_ist        DATETIME      NOT NULL,
    source_system         VARCHAR(20)   NOT NULL,
    status                VARCHAR(20)   NOT NULL,
    gmv                   DECIMAL(12,2) NOT NULL,
    discount              DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    delivery_fee          DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    promo_code            VARCHAR(20)   NOT NULL DEFAULT 'NONE',
    promised_minutes      INT           NOT NULL,
    delivered_minutes     DECIMAL(6,2)  NULL,
    is_test               BOOLEAN       NOT NULL DEFAULT FALSE,
    is_refunded           BOOLEAN       NOT NULL DEFAULT FALSE,
    refund_amount         DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    order_date_ist        DATE          NOT NULL,
    order_hour_ist        TINYINT       NOT NULL,
    day_part              VARCHAR(10)   NOT NULL,
    is_night_order        BOOLEAN       NOT NULL,
    is_since_launch       BOOLEAN       NOT NULL,
    week_number           TINYINT       NOT NULL,
    is_on_time            BOOLEAN       NULL,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_orders_store FOREIGN KEY (store_id)
        REFERENCES stores (store_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_orders_rider FOREIGN KEY (rider_id)
        REFERENCES riders (rider_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_orders_hour_cost FOREIGN KEY (order_hour_ist)
        REFERENCES cost_rider_by_hour (hour_ist)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_orders_status CHECK (status IN ('DELIVERED', 'CANCELLED')),
    CONSTRAINT chk_orders_day_part CHECK (day_part IN ('Night', 'Day')),
    INDEX idx_orders_customer (customer_id),
    INDEX idx_orders_store (store_id),
    INDEX idx_orders_city (city),
    INDEX idx_orders_created_ist (created_at_ist),
    INDEX idx_orders_date_ist (order_date_ist),
    INDEX idx_orders_status_launch_night (status, is_since_launch, is_night_order),
    INDEX idx_orders_week (week_number)
) ENGINE=InnoDB;

-- 8. Refunds Table (1:1 or N:1 linked to orders via order_id)
CREATE TABLE refunds (
    refund_order_id       VARCHAR(25)   NOT NULL,
    order_id              VARCHAR(20)   NOT NULL,
    customer_id           VARCHAR(20)   NOT NULL,
    store_id              VARCHAR(20)   NOT NULL,
    rider_id              VARCHAR(20)   NOT NULL,
    city                  VARCHAR(30)   NOT NULL,
    refund_created_at_ist DATETIME      NOT NULL,
    created_at_raw        VARCHAR(30)   NOT NULL,
    source_system         VARCHAR(20)   NOT NULL,
    refund_amount         DECIMAL(12,2) NOT NULL,
    refund_gmv_raw        DECIMAL(12,2) NOT NULL,
    CONSTRAINT pk_refunds PRIMARY KEY (refund_order_id),
    CONSTRAINT uq_refunds_order_id UNIQUE (order_id),
    CONSTRAINT fk_refunds_order FOREIGN KEY (order_id)
        REFERENCES orders (order_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_store FOREIGN KEY (store_id)
        REFERENCES stores (store_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_refunds_rider FOREIGN KEY (rider_id)
        REFERENCES riders (rider_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT chk_refund_positive CHECK (refund_amount >= 0),
    INDEX idx_refunds_city (city),
    INDEX idx_refunds_created_ist (refund_created_at_ist)
) ENGINE=InnoDB;
