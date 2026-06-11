"""
Turn the clean dataset into the insights the dashboard surfaces.

Produces (as DataFrames / dicts):
  * monthly_summary       -> spend, income, net, savings rate per month
  * category_by_month     -> category spend pivoted by month (trend matrix)
  * top_merchants         -> where the money actually goes
  * subscriptions         -> recurring monthly charges (incl. "forgotten" ones)
  * spending_spikes       -> category-months that blow past their own baseline
  * savings_opportunity   -> ~15% trimmable spend from discretionary categories

This is the analytical engine behind the resume bullet:
"category trends, spending spikes, and forgotten subscriptions, uncovering
 ~15% in monthly savings."
"""

from __future__ import annotations

import pandas as pd

import config as cfg

SPIKE_FACTOR = 1.5          # > 1.5x the category median month = a spike
TARGET_SAVINGS_RATE = 0.15  # headline ~15% reference number

# merchant -> service_type, so the redundancy rule needs no usage data
_SERVICE_TYPE = {s["canonical"]: s["service_type"] for s in cfg.SUBSCRIPTIONS}


def _debits(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["direction"] == "debit"]


def monthly_summary(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("month")
    spend = _debits(df).groupby("month")["amount"].sum()
    income = df[df["direction"] == "credit"].groupby("month")["amount"].sum()
    txns = _debits(df).groupby("month")["amount"].count()
    out = pd.DataFrame({
        "total_spend": spend,
        "total_income": income,
        "txn_count": txns,
    }).fillna(0.0)
    out["net_savings"] = out["total_income"] - out["total_spend"]
    out["savings_rate"] = (out["net_savings"] / out["total_income"]).where(
        out["total_income"] > 0, 0.0)
    out["avg_txn_value"] = (out["total_spend"] / out["txn_count"]).fillna(0.0)
    return out.round(2).reset_index()


def category_by_month(df: pd.DataFrame) -> pd.DataFrame:
    pivot = (_debits(df)
             .pivot_table(index="category", columns="month", values="amount",
                          aggfunc="sum", fill_value=0.0)
             .round(2))
    pivot["total"] = pivot.sum(axis=1)
    return pivot.sort_values("total", ascending=False).reset_index()


def category_share(df: pd.DataFrame) -> pd.DataFrame:
    spend = _debits(df).groupby("category")["amount"].agg(["sum", "count"])
    spend.columns = ["total_spend", "txn_count"]
    spend["pct_of_spend"] = (spend["total_spend"] / spend["total_spend"].sum() * 100)
    return spend.sort_values("total_spend", ascending=False).round(2).reset_index()


def top_merchants(df: pd.DataFrame, n: int = 15) -> pd.DataFrame:
    spend = (_debits(df)
             .groupby(["merchant", "category"])["amount"]
             .agg(["sum", "count", "mean"]))
    spend.columns = ["total_spend", "txn_count", "avg_txn"]
    return (spend.sort_values("total_spend", ascending=False)
            .head(n).round(2).reset_index())


def subscriptions(df: pd.DataFrame) -> pd.DataFrame:
    """Detect recurring subscriptions from data and flag redundant ones.

    Redundancy rule (no usage data needed): within a service_type group (e.g.
    Video Streaming), the highest-cost service is the "primary"; any additional
    service serving the same need is flagged "Redundant" -- the data-driven
    proxy for a forgotten / overlapping subscription you can likely cancel.
    """
    subs = df[df["is_subscription"]]
    cols = ["merchant", "category", "service_type", "months_charged",
            "monthly_amount", "total_paid", "annualized_cost", "status"]
    if subs.empty:
        return pd.DataFrame(columns=cols)
    grp = subs.groupby("merchant").agg(
        category=("category", "first"),
        months_charged=("month", "nunique"),
        monthly_amount=("amount", "median"),
        total_paid=("amount", "sum"),
    )
    grp["service_type"] = grp.index.map(lambda m: _SERVICE_TYPE.get(m, "Other"))
    grp["annualized_cost"] = (grp["monthly_amount"] * 12).round(2)

    grp["status"] = "Active"
    for stype, members in grp.groupby("service_type"):
        if stype == "Other" or len(members) <= 1:
            continue
        primary = members["monthly_amount"].idxmax()
        redundant = [m for m in members.index if m != primary]
        grp.loc[redundant, "status"] = "Redundant (review/cancel)"

    grp = grp.reset_index()[cols]
    return grp.sort_values("annualized_cost", ascending=False).round(2).reset_index(drop=True)


def spending_spikes(df: pd.DataFrame) -> pd.DataFrame:
    """Category-months whose spend exceeds SPIKE_FACTOR x that category's
    median monthly spend."""
    cm = (_debits(df).groupby(["category", "month"])["amount"].sum()
          .rename("month_spend").reset_index())
    median = cm.groupby("category")["month_spend"].transform("median")
    cm["category_median"] = median.round(2)
    cm["ratio"] = (cm["month_spend"] / cm["category_median"]).round(2)
    spikes = cm[(cm["ratio"] >= SPIKE_FACTOR) & (cm["month_spend"] > 0)].copy()
    spikes["excess_amount"] = (spikes["month_spend"] - spikes["category_median"]).round(2)
    return spikes.sort_values("excess_amount", ascending=False).reset_index(drop=True)


def savings_opportunity(df: pd.DataFrame) -> dict:
    """Quantify trimmable spend so the ~15% claim is grounded in the data."""
    months = df["month"].nunique()
    total_spend = _debits(df)["amount"].sum()
    avg_monthly_spend = total_spend / months if months else 0.0

    debits = _debits(df)
    disc = debits[debits["is_discretionary"]]
    disc_monthly = disc["amount"].sum() / months if months else 0.0

    # Redundant subscriptions -> 100% recoverable (cancel the overlap)
    subs = subscriptions(df)
    redundant = subs[subs["status"].str.startswith("Redundant")] if not subs.empty else subs
    redundant_monthly = float(redundant["monthly_amount"].sum()) if not subs.empty else 0.0

    # Discretionary trim: a documented, realistic cut on discretionary spend
    disc_trim_monthly = disc_monthly * cfg.DISCRETIONARY_TRIM_RATE

    est_monthly_savings = redundant_monthly + disc_trim_monthly
    savings_pct = est_monthly_savings / avg_monthly_spend if avg_monthly_spend else 0.0

    return {
        "months_analyzed": months,
        "avg_monthly_spend": round(avg_monthly_spend, 2),
        "avg_monthly_discretionary": round(disc_monthly, 2),
        "redundant_subscription_monthly": round(redundant_monthly, 2),
        "discretionary_trim_rate": cfg.DISCRETIONARY_TRIM_RATE,
        "discretionary_trim_monthly": round(disc_trim_monthly, 2),
        "est_monthly_savings": round(est_monthly_savings, 2),
        "est_savings_rate": round(savings_pct, 4),
        "est_annual_savings": round(est_monthly_savings * 12, 2),
        "target_savings_rate": TARGET_SAVINGS_RATE,
    }


def weekday_pattern(df: pd.DataFrame) -> pd.DataFrame:
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
             "Saturday", "Sunday"]
    spend = _debits(df).groupby("weekday")["amount"].sum()
    out = spend.reindex(order).fillna(0.0).round(2)
    return out.reset_index().rename(columns={"amount": "total_spend"})


def build_all(df: pd.DataFrame) -> dict:
    return {
        "monthly_summary": monthly_summary(df),
        "category_by_month": category_by_month(df),
        "category_share": category_share(df),
        "top_merchants": top_merchants(df),
        "subscriptions": subscriptions(df),
        "spending_spikes": spending_spikes(df),
        "weekday_pattern": weekday_pattern(df),
        "savings_opportunity": savings_opportunity(df),
    }


def _print_headline(insights: dict) -> None:
    s = insights["savings_opportunity"]
    print("\n=== Spending Intelligence — headline insights ===")
    print(f"Months analyzed         : {s['months_analyzed']}")
    print(f"Avg monthly spend        : {cfg.CURRENCY_SYMBOL}{s['avg_monthly_spend']:,.0f}")
    print(f"Redundant subs / month   : {cfg.CURRENCY_SYMBOL}{s['redundant_subscription_monthly']:,.0f}")
    print(f"Discretionary trim / mo   : {cfg.CURRENCY_SYMBOL}{s['discretionary_trim_monthly']:,.0f}"
          f"  ({s['discretionary_trim_rate']:.0%} of discretionary)")
    print(f"Est. monthly savings      : {cfg.CURRENCY_SYMBOL}{s['est_monthly_savings']:,.0f}"
          f"  ({s['est_savings_rate']:.1%} of spend)")
    print(f"Est. annual savings       : {cfg.CURRENCY_SYMBOL}{s['est_annual_savings']:,.0f}")
    spikes = insights["spending_spikes"]
    print(f"Spending spikes detected  : {len(spikes)}")
    subs = insights["subscriptions"]
    redundant = subs[subs['status'].str.startswith('Redundant')] if not subs.empty else subs
    print(f"Redundant subscriptions   : {len(redundant)}")


def main() -> None:
    df = pd.read_csv(cfg.CLEAN_CSV, parse_dates=["date"])
    insights = build_all(df)
    _print_headline(insights)


if __name__ == "__main__":
    main()
