-- =====================================================================
-- Load the cleaned dataset into PostgreSQL
-- =====================================================================
--   psql -U postgres -d spending_db -f sql/02_load_data.sql
--
-- The clean CSV header is:
--   date,month,month_name,weekday,day,is_weekend,merchant,category,
--   direction,amount,signed_amount,is_subscription,is_discretionary,
--   source,raw_description,ref_no
--
-- `\copy` runs client-side, so the path is relative to where you launch psql
-- (the project root). Use this instead of server-side COPY when you are not the
-- postgres OS user.
-- =====================================================================

TRUNCATE transactions RESTART IDENTITY;

\copy transactions (txn_date, month, month_name, weekday, day, is_weekend, merchant, category, direction, amount, signed_amount, is_subscription, is_discretionary, source, raw_description, ref_no) FROM 'data/processed/transactions_clean.csv' WITH (FORMAT csv, HEADER true);

-- Sanity checks
SELECT COUNT(*)                         AS total_rows,
       MIN(txn_date)                    AS first_txn,
       MAX(txn_date)                    AS last_txn,
       COUNT(DISTINCT merchant)         AS distinct_merchants,
       COUNT(DISTINCT month)            AS months_covered
FROM transactions;
