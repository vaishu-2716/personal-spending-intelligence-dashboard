"""
One-command pipeline runner.

    python src/run_pipeline.py

Runs the full flow end to end:
    1. generate_data   -> messy raw UPI + bank statements
    2. clean           -> standardized, de-duplicated dataset
    3. analysis        -> insights (printed headline)
    4. export_excel    -> multi-sheet Power BI-ready workbook
    5. build_dashboard -> reports/dashboard.png
"""

from __future__ import annotations

import time

import analysis
import build_dashboard
import clean_transactions
import config as cfg
import export_excel
import generate_data
import pandas as pd


def main() -> None:
    t0 = time.time()
    print("=" * 64)
    print("Personal Spending Intelligence — full pipeline")
    print("=" * 64)

    print("\n[1/5] Generating raw statements ...")
    generate_data.main()

    print("\n[2/5] Cleaning & standardizing ...")
    clean_transactions.main()

    df = pd.read_csv(cfg.CLEAN_CSV, parse_dates=["date"])
    insights = analysis.build_all(df)

    print("\n[3/5] Analysis ...")
    analysis._print_headline(insights)

    print("\n[4/5] Exporting Excel workbook ...")
    export_excel.export(df, insights)

    print("\n[5/5] Rendering dashboard PNG ...")
    build_dashboard.build(df, insights)

    print("\n" + "=" * 64)
    print(f"Done in {time.time() - t0:.1f}s. Artifacts:")
    print(f"  raw    : {cfg.RAW_UPI_CSV.relative_to(cfg.ROOT)} , "
          f"{cfg.RAW_BANK_CSV.relative_to(cfg.ROOT)}")
    print(f"  clean  : {cfg.CLEAN_CSV.relative_to(cfg.ROOT)}")
    print(f"  excel  : {cfg.EXCEL_REPORT.relative_to(cfg.ROOT)}")
    print(f"  report : {cfg.DASHBOARD_PNG.relative_to(cfg.ROOT)}")
    print("=" * 64)


if __name__ == "__main__":
    main()
