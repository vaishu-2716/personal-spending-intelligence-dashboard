# DAX Measures

Create a **measures table** in Power BI (Home → Enter Data → name it `_Measures`,
add one dummy column, then hide the column) and paste these measures into it.
They assume a single table named `Transactions` loaded from
`data/processed/spending_dashboard.xlsx` (sheet **Transactions**) or from the
CSV.

> Column reference: `amount`, `signed_amount`, `direction`, `category`,
> `merchant`, `month`, `month_name`, `is_discretionary`, `is_subscription`,
> `date`.

## Core money measures

```dax
Total Spend =
CALCULATE ( SUM ( Transactions[amount] ), Transactions[direction] = "debit" )

Total Income =
CALCULATE ( SUM ( Transactions[amount] ), Transactions[direction] = "credit" )

Net Savings = [Total Income] - [Total Spend]

Transaction Count =
CALCULATE ( COUNTROWS ( Transactions ), Transactions[direction] = "debit" )

Months Analyzed = DISTINCTCOUNT ( Transactions[month] )

Avg Monthly Spend = DIVIDE ( [Total Spend], [Months Analyzed] )

Avg Transaction Value = DIVIDE ( [Total Spend], [Transaction Count] )
```

## Savings rate (income-based)

```dax
Savings Rate = DIVIDE ( [Net Savings], [Total Income] )
```

## Discretionary + savings opportunity

```dax
Discretionary Spend =
CALCULATE (
    [Total Spend],
    Transactions[is_discretionary] = TRUE ()
)

Avg Monthly Discretionary = DIVIDE ( [Discretionary Spend], [Months Analyzed] )

-- Documented assumption: a realistic 24% trim on discretionary spend.
Discretionary Trim (Monthly) = [Avg Monthly Discretionary] * 0.24

-- Redundant overlapping subscriptions recovered per month (see guide §6).
-- Hard-coded from the analysis output; update if the data changes.
Redundant Subs (Monthly) = 607

Est. Monthly Savings =
[Discretionary Trim (Monthly)] + [Redundant Subs (Monthly)]

Est. Savings Rate =
DIVIDE ( [Est. Monthly Savings], [Avg Monthly Spend] )

Est. Annual Savings = [Est. Monthly Savings] * 12
```

## Subscriptions

```dax
Subscription Spend =
CALCULATE ( [Total Spend], Transactions[is_subscription] = TRUE () )

Subscription Count =
CALCULATE (
    DISTINCTCOUNT ( Transactions[merchant] ),
    Transactions[is_subscription] = TRUE ()
)
```

## Spending-spike helper (category vs its own baseline)

```dax
Category Monthly Spend = [Total Spend]   -- used inside a category x month matrix

Category Median Monthly =
MEDIANX (
    VALUES ( Transactions[month] ),
    [Total Spend]
)

Spike Ratio = DIVIDE ( [Total Spend], [Category Median Monthly] )

Is Spike = IF ( [Spike Ratio] >= 1.5, 1, 0 )
```

## Formatting tips

- Format all money measures as **Whole Number** with `₹` custom format:
  `₹#,0`
- Format rate measures as **Percentage** (`0.0%`).
- Use a measure-driven conditional format on `Spike Ratio` (red when ≥ 1.5).
