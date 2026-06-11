# Personal Spending Intelligence Dashboard

> Turn six months of messy UPI + bank statements into a clean, structured
> dataset and a one-screen analytics dashboard that reveals **where the money
> actually goes** — category trends, spending spikes, and redundant
> subscriptions — surfacing **~15% in potential monthly savings**.

**Tech stack:** Python (Pandas) · SQL (PostgreSQL) · Excel · Power BI

![Dashboard](reports/dashboard.png)

---

## What this project does

A complete, reproducible **data-analytics pipeline** for personal finance:

1. **Ingest** two messy sources with different schemas — a UPI app export and a
   bank statement — with inconsistent merchant names, mixed date formats, and
   noisy currency strings (`₹492.78`, `Rs. 208.16`, `INR 649`).
2. **Clean & standardize** with Pandas: parse dates and amounts, **standardize
   inconsistent merchant names** (`UPI/swiggy/order/…`, `SWIGGY*ORDER`,
   `swiggy@upi` → **Swiggy**), categorize, and de-duplicate.
3. **Analyze**: monthly trends, category breakdown, top merchants, recurring
   **subscription detection**, **spending-spike** detection, and a transparent
   **savings model**.
4. **Report**: export a multi-sheet, Power BI-ready **Excel workbook** and
   render a one-screen **dashboard**.
5. **(SQL)** the same analysis reproduced in **PostgreSQL** (CTEs + window
   functions).

## Results (from the generated dataset)

| Metric | Value |
|--------|-------|
| Clean transactions | **540** (across 6 months, Dec 2025 – May 2026) |
| Distinct merchants standardized | 33 |
| Merchant-name standardization coverage | **89.8%** |
| Total spend analyzed | ₹1,40,066 |
| Avg monthly spend | ₹23,344 |
| Redundant subscriptions found | **3** (₹607/mo) |
| Spending spikes detected | 7 |
| **Estimated savings opportunity** | **₹3,561/mo · 15.2% of spend · ₹42,733/yr** |

> All data is **synthetic** (generated with a fixed seed) — no real bank or
> personal information. Numbers above reproduce exactly via the command below.

---

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the full pipeline (generate → clean → analyze → Excel → dashboard)
python src/run_pipeline.py
```

Outputs land in `data/` and `reports/`:

```
data/raw/upi_transactions_raw.csv      # messy source A (UPI)
data/raw/bank_statement_raw.csv        # messy source B (bank)
data/processed/transactions_clean.csv  # tidy, standardized dataset
data/processed/spending_dashboard.xlsx # Power BI-ready workbook (9 sheets)
reports/dashboard.png                  # one-screen dashboard
```

Run the tests:

```bash
pytest -q
```

---

## Project structure

```
personal-spending-intelligence-dashboard/
├── README.md
├── requirements.txt
├── src/
│   ├── config.py             # merchant catalog, categories, subscriptions, tunables
│   ├── generate_data.py      # synthetic messy UPI + bank statements
│   ├── clean_transactions.py # Pandas cleaning + merchant standardization
│   ├── analysis.py           # trends, spikes, subscriptions, savings model
│   ├── export_excel.py       # multi-sheet Power BI-ready workbook
│   ├── build_dashboard.py    # matplotlib one-screen dashboard
│   └── run_pipeline.py       # one-command orchestrator
├── sql/                      # PostgreSQL schema + load + analysis queries
│   ├── 01_schema.sql
│   ├── 02_load_data.sql
│   └── 03_analysis_queries.sql
├── powerbi/                  # Power BI build guide + DAX measures
│   ├── DASHBOARD_GUIDE.md
│   └── dax_measures.md
├── data/{raw,processed}/     # generated datasets (committed)
├── reports/dashboard.png     # rendered dashboard
├── docs/DATA_DICTIONARY.md   # column-level documentation
└── tests/test_pipeline.py    # unit + integration tests
```

---

## How the analysis works

**Merchant standardization** — a keyword map (built from the merchant catalog)
collapses dozens of raw description variants onto a canonical merchant + spend
category. Unmatched rows (~10%) are surfaced honestly as `Uncategorized` rather
than force-fitted.

**Subscription detection** — recurring merchants are identified by a stable
monthly cadence. In SQL this is reproduced data-only: charged in ≥ 3 distinct
months with a low coefficient of variation in amount.

**Redundant subscriptions** — within an overlapping service group (e.g. four
video-streaming services), the priciest is kept as "primary" and the rest are
flagged *Redundant (review/cancel)* — the data-driven proxy for a forgotten
subscription, with no usage data required.

**Spending spikes** — any category-month whose spend exceeds **1.5×** that
category's own median monthly spend.

**Savings model** — `redundant subscriptions` (100% recoverable) +
**24% trim** on discretionary spend (Food & Dining, Shopping, Entertainment,
Subscriptions). The 24% trim is a documented, tunable assumption in
`config.py` (`DISCRETIONARY_TRIM_RATE`).

---

## The four tech-stack layers

| Layer | Where | What it shows |
|-------|-------|---------------|
| **Python (Pandas)** | `src/` | ETL, merchant standardization, analysis |
| **SQL (PostgreSQL)** | `sql/` | same analysis in CTEs + window functions |
| **Excel** | `data/processed/spending_dashboard.xlsx` | 9 analyst-ready sheets |
| **Power BI** | `powerbi/` + `reports/dashboard.png` | one-screen dashboard |

See [`powerbi/DASHBOARD_GUIDE.md`](powerbi/DASHBOARD_GUIDE.md) to rebuild the
report in Power BI Desktop, and [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md)
for column definitions.

---

## License

[MIT](LICENSE)
