# Power BI Dashboard — Build Guide

This guide rebuilds the one-screen **Personal Spending Intelligence Dashboard**
in Power BI Desktop. The Python pipeline already produces a Power BI-ready
dataset and a reference image (`reports/dashboard.png`) showing the target
layout — match that.

> **Why no `.pbix` in the repo?** Power BI files are binary and can't be
> generated from code or reviewed in a diff. Instead the repo ships the clean
> dataset + every measure + this guide, so the report is reproducible in
> minutes. The `reports/dashboard.png` is a faithful preview of the result.

---

## 1. Load the data

1. Open **Power BI Desktop** → **Home → Get Data → Excel workbook**.
2. Select `data/processed/spending_dashboard.xlsx`.
3. In the Navigator, tick **Transactions** (and optionally `Monthly`,
   `Subscriptions`, `Spikes` for quick tables). Click **Transform Data**.
4. In Power Query, confirm types:
   - `date` → Date
   - `amount`, `signed_amount` → Decimal Number
   - `is_weekend`, `is_subscription`, `is_discretionary` → True/False
   - everything else → Text
5. **Close & Apply**.

> Prefer CSV? Get Data → Text/CSV → `data/processed/transactions_clean.csv`.

## 2. Add the measures

Create a `_Measures` table and paste everything from
[`dax_measures.md`](./dax_measures.md). Hide its dummy column.

## 3. Add a date table (optional but recommended)

```dax
Calendar =
ADDCOLUMNS (
    CALENDAR ( DATE (2025,12,1), DATE (2026,5,31) ),
    "Month", FORMAT ( [Date], "YYYY-MM" ),
    "Month Name", FORMAT ( [Date], "MMM YYYY" )
)
```
Mark it as a date table and relate `Calendar[Date]` → `Transactions[date]`.

## 4. Page setup

- Canvas: **16:9**, background `#F4F4F8`.
- Title text box: **"Personal Spending Intelligence Dashboard"** + a subtitle
  with the date range and transaction count.
- Theme accent: `#5B5BD6` (indigo), positive `#16C79A`, alert `#E63946`.

## 5. Visuals (top to bottom, matching the reference PNG)

| Zone | Visual | Fields |
|------|--------|--------|
| KPI row | 4 × **Card** | `Total Spend`, `Avg Monthly Spend`, `Est. Monthly Savings`, `Subscription Count` |
| Mid-left | **Clustered column + line** | Axis `month`; columns `Total Spend`, `Total Income`; line `Net Savings` |
| Mid-right | **Donut** | Legend `category`; Values `Total Spend` |
| Lower-left | **Line chart** | Axis `month`; Legend `category`; Values `Total Spend` (filter to top 5 categories) |
| Lower-right | **Clustered bar** | Axis `merchant`; Values `Total Spend`; Top-N 10 filter |
| Bottom | **Table/Matrix** | `merchant`, `category`, `Subscription Spend`, status — filter `is_subscription = True` |

## 6. Subscriptions & "redundant" flag

Power BI can't infer "redundant" without the service-type grouping. Two options:

- **Simplest:** import the **Subscriptions** sheet (already has a `status`
  column flagging `Redundant (review/cancel)`), and use it directly in the
  bottom table with conditional formatting (red background where status starts
  with "Redundant").
- **In-model:** add a `service_type` column via Power Query (map merchant →
  type) and a measure that flags all-but-the-priciest service per type.

## 7. Spending-spike highlight

Build a **Matrix**: rows `category`, columns `month`, values `Total Spend`.
Add conditional formatting on the cell background driven by `Spike Ratio`
(red when ≥ 1.5) so spike months pop visually.

## 8. Interactivity

- Add a **slicer** on `month` and one on `category`.
- Enable cross-filtering so clicking a category filters merchants + trend.
- Add a **tooltip page** showing per-merchant detail on hover.

## 9. Publish

- **File → Save as** `Personal-Spending-Intelligence.pbix` (keep it out of git —
  see `.gitignore`).
- Optionally **Publish** to Power BI Service and export a PDF/PNG into
  `reports/` for the README.

---

### Checklist (matches `reports/dashboard.png`)

- [ ] 4 KPI cards across the top
- [ ] Monthly spend vs income (+ net savings line)
- [ ] Category share donut with `₹` center total
- [ ] Category trend lines (top 5)
- [ ] Top-10 merchants bar
- [ ] Subscriptions table with redundant rows highlighted
- [ ] Month + category slicers wired for cross-filtering
