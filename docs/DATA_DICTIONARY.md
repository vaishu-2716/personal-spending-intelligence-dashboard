# Data Dictionary

## Raw inputs (`data/raw/`)

Two sources with **different schemas**, intentionally messy to mimic real
exports. The pipeline unifies them.

### `upi_transactions_raw.csv` (UPI app export)

| Column | Example | Notes |
|--------|---------|-------|
| `txn_date` | `03-Dec-2025`, `03/12/2025` | mixed day-first date formats |
| `description` | `UPI/swiggy/order/8347`, `ZOMATO LTD` | inconsistent merchant strings |
| `amount` | `₹492.78`, `Rs. 208.16`, `INR 649` | currency symbols, commas, padding |
| `txn_type` | `DR`, `DEBIT`, `Dr` | debit/credit encoded inconsistently |
| `ref_no` | `UPI100423` | transaction reference |

### `bank_statement_raw.csv` (bank account statement)

| Column | Example | Notes |
|--------|---------|-------|
| `Date` | `01.12.2025` | day-first |
| `Narration` | `AMAZON SELLER SVCS` | upper-cased merchant text |
| `Withdrawal Amt` | `Rs. 887.80` | debit side (blank for credits) |
| `Deposit Amt` | `INR 30000` | credit side (blank for debits) |
| `Ref No` | `BNK100517` | transaction reference |

## Clean output (`data/processed/transactions_clean.csv`)

The analysis-ready, unified, de-duplicated dataset.

| Column | Type | Description |
|--------|------|-------------|
| `date` | date | Parsed transaction date |
| `month` | text | `YYYY-MM` bucket |
| `month_name` | text | e.g. `Dec 2025` |
| `weekday` | text | Day of week |
| `day` | int | Day of month (1–31) |
| `is_weekend` | bool | Saturday/Sunday flag |
| `merchant` | text | **Standardized** canonical merchant name |
| `category` | text | Spending category (see below) |
| `direction` | text | `debit` or `credit` |
| `amount` | float | Absolute transaction amount (₹) |
| `signed_amount` | float | Negative for debits, positive for credits |
| `is_subscription` | bool | Recurring subscription merchant |
| `is_discretionary` | bool | Trimmable category (Food/Shopping/Entertainment/Subscriptions) |
| `source` | text | `UPI` or `Bank` |
| `raw_description` | text | Original messy string (kept for audit) |
| `ref_no` | text | Source reference id |

### Categories

`Food & Dining`, `Groceries`, `Transport`, `Shopping`, `Subscriptions`,
`Entertainment`, `Utilities & Bills`, `Rent`, `Health & Fitness`, `Education`,
`Cash & Transfers`, `Income`, `Uncategorized`.

`Uncategorized` / `Unknown Merchant` capture transactions the keyword
standardizer could not confidently map (~10% — surfaced honestly rather than
force-fitted).

## Derived insight tables (Excel sheets / `analysis.py`)

| Sheet | Source function | Content |
|-------|-----------------|---------|
| Summary | `savings_opportunity` | KPIs + savings model |
| Monthly | `monthly_summary` | spend/income/net/savings rate per month |
| Category x Month | `category_by_month` | category trend matrix |
| Category Share | `category_share` | totals + % of spend |
| Top Merchants | `top_merchants` | ranked spend |
| Subscriptions | `subscriptions` | recurring + redundant flags |
| Spikes | `spending_spikes` | category-months > 1.5× baseline |
| Weekday | `weekday_pattern` | spend by day of week |
