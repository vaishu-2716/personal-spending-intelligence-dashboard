-- =====================================================================
-- Personal Spending Intelligence — analytical queries
-- =====================================================================
-- These mirror src/analysis.py in pure SQL (CTEs + window functions).
-- Run individually, or all at once:
--   psql -U postgres -d spending_db -f sql/03_analysis_queries.sql
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Monthly summary: spend, income, net, savings rate
-- ---------------------------------------------------------------------
WITH m AS (
    SELECT month,
           SUM(amount) FILTER (WHERE direction = 'debit')  AS total_spend,
           SUM(amount) FILTER (WHERE direction = 'credit') AS total_income,
           COUNT(*)    FILTER (WHERE direction = 'debit')  AS txn_count
    FROM transactions
    GROUP BY month
)
SELECT month,
       total_spend,
       total_income,
       (total_income - total_spend)                              AS net_savings,
       ROUND((total_income - total_spend) / NULLIF(total_income,0), 3) AS savings_rate,
       ROUND(total_spend / NULLIF(txn_count,0), 2)               AS avg_txn_value
FROM m
ORDER BY month;

-- ---------------------------------------------------------------------
-- 2. Category share of spend
-- ---------------------------------------------------------------------
SELECT category,
       SUM(amount)                                               AS total_spend,
       COUNT(*)                                                  AS txn_count,
       ROUND(100.0 * SUM(amount) / SUM(SUM(amount)) OVER (), 2)  AS pct_of_spend
FROM transactions
WHERE direction = 'debit'
GROUP BY category
ORDER BY total_spend DESC;

-- ---------------------------------------------------------------------
-- 3. Category trend by month (pivot via FILTER)
-- ---------------------------------------------------------------------
SELECT category,
       SUM(amount) FILTER (WHERE month = '2025-12') AS dec_2025,
       SUM(amount) FILTER (WHERE month = '2026-01') AS jan_2026,
       SUM(amount) FILTER (WHERE month = '2026-02') AS feb_2026,
       SUM(amount) FILTER (WHERE month = '2026-03') AS mar_2026,
       SUM(amount) FILTER (WHERE month = '2026-04') AS apr_2026,
       SUM(amount) FILTER (WHERE month = '2026-05') AS may_2026,
       SUM(amount)                                  AS total
FROM transactions
WHERE direction = 'debit'
GROUP BY category
ORDER BY total DESC;

-- ---------------------------------------------------------------------
-- 4. Top merchants by spend
-- ---------------------------------------------------------------------
SELECT merchant,
       category,
       SUM(amount)            AS total_spend,
       COUNT(*)               AS txn_count,
       ROUND(AVG(amount), 2)  AS avg_txn
FROM transactions
WHERE direction = 'debit'
GROUP BY merchant, category
ORDER BY total_spend DESC
LIMIT 15;

-- ---------------------------------------------------------------------
-- 5. Recurring subscription detection (data-driven, no flag needed)
--    A merchant is "recurring" if it is charged in >= 3 distinct months
--    with a low coefficient of variation in amount (stable price).
-- ---------------------------------------------------------------------
SELECT merchant,
       category,
       COUNT(DISTINCT month)                          AS months_charged,
       ROUND(AVG(amount), 2)                          AS avg_monthly_amount,
       ROUND(STDDEV_POP(amount), 2)                   AS amount_stddev,
       ROUND(SUM(amount), 2)                          AS total_paid,
       ROUND(AVG(amount) * 12, 2)                     AS annualized_cost
FROM transactions
WHERE direction = 'debit'
GROUP BY merchant, category
HAVING COUNT(DISTINCT month) >= 3
   AND COALESCE(STDDEV_POP(amount), 0) / NULLIF(AVG(amount), 0) < 0.15
ORDER BY annualized_cost DESC;

-- ---------------------------------------------------------------------
-- 6. Spending spikes: category-months that exceed 1.5x the category's
--    median monthly spend (window function over per-category monthly sums)
-- ---------------------------------------------------------------------
WITH cat_month AS (
    SELECT category, month, SUM(amount) AS month_spend
    FROM transactions
    WHERE direction = 'debit'
    GROUP BY category, month
),
cat_median AS (
    -- PERCENTILE_CONT is an ordered-set aggregate, so it must be used with
    -- GROUP BY here (it cannot be an OVER() window function in PostgreSQL).
    SELECT category,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY month_spend) AS category_median
    FROM cat_month
    GROUP BY category
)
SELECT cm.category, cm.month, cm.month_spend,
       ROUND(med.category_median, 2)                          AS category_median,
       ROUND(cm.month_spend / NULLIF(med.category_median, 0), 2) AS ratio,
       ROUND(cm.month_spend - med.category_median, 2)         AS excess_amount
FROM cat_month cm
JOIN cat_median med USING (category)
WHERE cm.month_spend >= 1.5 * med.category_median
  AND cm.month_spend > 0
ORDER BY excess_amount DESC;

-- ---------------------------------------------------------------------
-- 7. Savings opportunity (discretionary trim @ 24% + redundant subs)
-- ---------------------------------------------------------------------
WITH base AS (
    SELECT COUNT(DISTINCT month)                                       AS months,
           SUM(amount) FILTER (WHERE direction = 'debit')              AS total_spend,
           SUM(amount) FILTER (WHERE direction = 'debit'
                               AND is_discretionary)                   AS disc_spend
    FROM transactions
)
SELECT ROUND(total_spend / months, 2)                       AS avg_monthly_spend,
       ROUND(disc_spend  / months, 2)                       AS avg_monthly_discretionary,
       ROUND((disc_spend / months) * 0.24, 2)               AS discretionary_trim_monthly,
       ROUND(((disc_spend / months) * 0.24)
             / NULLIF(total_spend / months, 0), 3)          AS est_savings_rate_excl_subs
FROM base;
