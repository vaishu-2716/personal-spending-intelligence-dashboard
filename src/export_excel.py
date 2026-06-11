"""
Export the clean data + every insight table into one multi-sheet Excel workbook.

This is both the "Excel" item in the resume tech stack and the file you load
into Power BI (Get Data -> Excel). Sheets:
  Summary          -> KPIs + savings model (one-glance)
  Transactions     -> the full clean dataset
  Monthly          -> monthly_summary
  Category x Month -> trend matrix
  Category Share   -> category totals + % of spend
  Top Merchants    -> ranked spend
  Subscriptions    -> recurring + forgotten flags
  Spikes           -> detected spending spikes
  Weekday          -> spend by day of week
"""

from __future__ import annotations

import pandas as pd

import analysis
import config as cfg


def _summary_frame(insights: dict, df: pd.DataFrame) -> pd.DataFrame:
    s = insights["savings_opportunity"]
    sym = cfg.CURRENCY_SYMBOL
    rows = [
        ("Analysis window", f"{cfg.START_DATE} to {cfg.END_DATE}"),
        ("Months analyzed", s["months_analyzed"]),
        ("Total transactions (clean)", len(df)),
        ("Distinct merchants", df["merchant"].nunique()),
        ("Total spend", f"{sym}{analysis._debits(df)['amount'].sum():,.0f}"),
        ("Avg monthly spend", f"{sym}{s['avg_monthly_spend']:,.0f}"),
        ("Avg monthly discretionary", f"{sym}{s['avg_monthly_discretionary']:,.0f}"),
        ("Redundant subscriptions / mo", f"{sym}{s['redundant_subscription_monthly']:,.0f}"),
        (f"Discretionary trim ({s['discretionary_trim_rate']:.0%}) / mo",
         f"{sym}{s['discretionary_trim_monthly']:,.0f}"),
        ("Estimated monthly savings", f"{sym}{s['est_monthly_savings']:,.0f}"),
        ("Estimated savings rate", f"{s['est_savings_rate']:.1%}"),
        ("Estimated annual savings", f"{sym}{s['est_annual_savings']:,.0f}"),
        ("Spending spikes detected", len(insights["spending_spikes"])),
    ]
    return pd.DataFrame(rows, columns=["Metric", "Value"])


def export(df: pd.DataFrame, insights: dict) -> None:
    cfg.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    sheets = {
        "Summary": _summary_frame(insights, df),
        "Transactions": df,
        "Monthly": insights["monthly_summary"],
        "Category x Month": insights["category_by_month"],
        "Category Share": insights["category_share"],
        "Top Merchants": insights["top_merchants"],
        "Subscriptions": insights["subscriptions"],
        "Spikes": insights["spending_spikes"],
        "Weekday": insights["weekday_pattern"],
    }
    with pd.ExcelWriter(cfg.EXCEL_REPORT, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
            _autofit(writer.sheets[name], frame)
    print(f"[excel] wrote {len(sheets)} sheets -> "
          f"{cfg.EXCEL_REPORT.relative_to(cfg.ROOT)}")


def _autofit(worksheet, frame: pd.DataFrame, cap: int = 48) -> None:
    from openpyxl.utils import get_column_letter
    for i, col in enumerate(frame.columns, start=1):
        series = frame[col].astype(str)
        width = min(max(len(str(col)), series.map(len).max() if len(series) else 0) + 2, cap)
        worksheet.column_dimensions[get_column_letter(i)].width = width
    worksheet.freeze_panes = "A2"


def main() -> None:
    df = pd.read_csv(cfg.CLEAN_CSV, parse_dates=["date"])
    insights = analysis.build_all(df)
    export(df, insights)


if __name__ == "__main__":
    main()
