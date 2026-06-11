# SQL Layer (PostgreSQL)

The Python pipeline does the cleaning; this layer demonstrates the same
analysis in **PostgreSQL** (CTEs, window functions, `FILTER`, ordered-set
aggregates) and lets you query the dataset relationally.

## Setup

```bash
# 1. Create a database
createdb spending_db

# 2. Build schema + load the clean CSV + run the analysis
#    (run from the PROJECT ROOT so the \copy relative path resolves)
psql -d spending_db -f sql/01_schema.sql
psql -d spending_db -f sql/02_load_data.sql
psql -d spending_db -f sql/03_analysis_queries.sql
```

> `02_load_data.sql` uses `\copy` (client-side), so launch `psql` from the
> repo root where `data/processed/transactions_clean.csv` exists.

## Files

| File | Purpose |
|------|---------|
| `01_schema.sql` | `transactions` fact table + `dim_category` + indexes |
| `02_load_data.sql` | `\copy` load from the clean CSV + sanity counts |
| `03_analysis_queries.sql` | 7 analytical queries (mirror `src/analysis.py`) |

## Queries in `03_analysis_queries.sql`

1. Monthly summary (spend / income / net / savings rate)
2. Category share of spend (`SUM() OVER ()` for the % of total)
3. Category trend by month (pivot via `FILTER`)
4. Top 15 merchants by spend
5. **Recurring subscription detection** — purely data-driven: charged in ≥ 3
   distinct months with a low coefficient of variation (stable price)
6. **Spending spikes** — category-months exceeding 1.5× the category median
   (`PERCENTILE_CONT ... WITHIN GROUP`)
7. Savings opportunity (discretionary trim)
