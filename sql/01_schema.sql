-- =====================================================================
-- Personal Spending Intelligence — PostgreSQL schema
-- =====================================================================
-- Run order:  01_schema.sql -> 02_load_data.sql -> 03_analysis_queries.sql
--
--   psql -U postgres -d spending_db -f sql/01_schema.sql
--
-- The fact table mirrors data/processed/transactions_clean.csv (the output of
-- the Python cleaning pipeline). A small category dimension lets you re-bucket
-- merchants in SQL without touching the fact rows.
-- =====================================================================

DROP TABLE IF EXISTS transactions CASCADE;
DROP TABLE IF EXISTS dim_category CASCADE;

-- ---------------------------------------------------------------------
-- Category dimension
-- ---------------------------------------------------------------------
CREATE TABLE dim_category (
    category         TEXT PRIMARY KEY,
    is_discretionary BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO dim_category (category, is_discretionary) VALUES
    ('Food & Dining',      TRUE),
    ('Groceries',          FALSE),
    ('Transport',          FALSE),
    ('Shopping',           TRUE),
    ('Subscriptions',      TRUE),
    ('Entertainment',      TRUE),
    ('Utilities & Bills',  FALSE),
    ('Rent',               FALSE),
    ('Health & Fitness',   FALSE),
    ('Education',          FALSE),
    ('Cash & Transfers',   FALSE),
    ('Income',             FALSE),
    ('Uncategorized',      FALSE);

-- ---------------------------------------------------------------------
-- Transactions fact table
-- ---------------------------------------------------------------------
CREATE TABLE transactions (
    txn_id           BIGSERIAL PRIMARY KEY,
    txn_date         DATE        NOT NULL,
    month            TEXT        NOT NULL,   -- 'YYYY-MM'
    month_name       TEXT        NOT NULL,   -- 'Dec 2025'
    weekday          TEXT        NOT NULL,
    day              SMALLINT    NOT NULL,
    is_weekend       BOOLEAN     NOT NULL,
    merchant         TEXT        NOT NULL,
    category         TEXT        NOT NULL REFERENCES dim_category(category),
    direction        TEXT        NOT NULL CHECK (direction IN ('debit','credit')),
    amount           NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    signed_amount    NUMERIC(12,2) NOT NULL,
    is_subscription  BOOLEAN     NOT NULL,
    is_discretionary BOOLEAN     NOT NULL,
    source           TEXT        NOT NULL CHECK (source IN ('UPI','Bank')),
    raw_description  TEXT,
    ref_no           TEXT
);

CREATE INDEX idx_txn_date     ON transactions (txn_date);
CREATE INDEX idx_txn_month    ON transactions (month);
CREATE INDEX idx_txn_merchant ON transactions (merchant);
CREATE INDEX idx_txn_category ON transactions (category);
CREATE INDEX idx_txn_dir      ON transactions (direction);
