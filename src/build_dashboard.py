"""
Render a one-screen "Spending Intelligence" dashboard as a PNG.

This is a Python/matplotlib mock of the Power BI report so the GitHub repo
shows real visuals immediately (before anyone opens Power BI Desktop). The
layout intentionally mirrors the Power BI build guide in powerbi/:
  KPI cards | monthly spend vs income | category share donut
  category trend | top merchants | subscriptions table

Output: reports/dashboard.png
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")  # headless
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.gridspec import GridSpec

import analysis
import config as cfg

# ---- palette (intentional, not default matplotlib) ----
INK = "#1b1b2f"
BG = "#f4f4f8"
CARD = "#ffffff"
ACCENT = "#5b5bd6"
ACCENT2 = "#16c79a"
WARN = "#e63946"
MUTED = "#8a8aa3"
CAT_COLORS = ["#5b5bd6", "#16c79a", "#f4a261", "#e63946", "#2a9d8f",
              "#9b5de5", "#ffb703", "#00b4d8", "#ef476f", "#06d6a0",
              "#8d99ae", "#bc6c25", "#457b9d"]


def _rupee(x: float) -> str:
    return f"{cfg.CURRENCY_SYMBOL}{x:,.0f}"


def _style_axes(ax):
    ax.set_facecolor(CARD)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color(MUTED)
    ax.tick_params(colors=INK, labelsize=8)


def _kpi(ax, title: str, value: str, sub: str = "", color: str = ACCENT):
    ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes,
                               facecolor=CARD, edgecolor="#e3e3ee", lw=1))
    ax.text(0.5, 0.74, title, ha="center", va="center", fontsize=9,
            color=MUTED, transform=ax.transAxes, weight="bold")
    ax.text(0.5, 0.42, value, ha="center", va="center", fontsize=18,
            color=color, transform=ax.transAxes, weight="bold")
    if sub:
        ax.text(0.5, 0.16, sub, ha="center", va="center", fontsize=8,
                color=INK, transform=ax.transAxes)


def build(df: pd.DataFrame, insights: dict) -> None:
    cfg.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    monthly = insights["monthly_summary"]
    share = insights["category_share"]
    cat_month = insights["category_by_month"]
    merchants = insights["top_merchants"]
    subs = insights["subscriptions"]
    sav = insights["savings_opportunity"]

    total_spend = analysis._debits(df)["amount"].sum()

    fig = plt.figure(figsize=(16, 10), dpi=110)
    fig.patch.set_facecolor(BG)
    gs = GridSpec(4, 4, figure=fig, height_ratios=[0.7, 1.25, 1.25, 1.1],
                  hspace=0.55, wspace=0.28,
                  left=0.04, right=0.97, top=0.90, bottom=0.05)

    # ---- Title ----
    fig.text(0.04, 0.95, "Personal Spending Intelligence Dashboard",
             fontsize=22, weight="bold", color=INK)
    fig.text(0.04, 0.925,
             f"6 months  ·  {cfg.START_DATE} to {cfg.END_DATE}  ·  "
             f"{len(df)} transactions  ·  {df['merchant'].nunique()} merchants",
             fontsize=10, color=MUTED)

    # ---- KPI row ----
    _kpi(fig.add_subplot(gs[0, 0]), "TOTAL SPEND", _rupee(total_spend),
         f"{sav['months_analyzed']} months", ACCENT)
    _kpi(fig.add_subplot(gs[0, 1]), "AVG MONTHLY SPEND",
         _rupee(sav["avg_monthly_spend"]), "per month", INK)
    _kpi(fig.add_subplot(gs[0, 2]), "EST. MONTHLY SAVINGS",
         _rupee(sav["est_monthly_savings"]),
         f"{sav['est_savings_rate']:.0%} of spend", ACCENT2)
    redundant = subs[subs["status"].str.startswith("Redundant")] if not subs.empty else subs
    _kpi(fig.add_subplot(gs[0, 3]), "REDUNDANT SUBS",
         str(len(redundant)), _rupee(sav["redundant_subscription_monthly"]) + "/mo", WARN)

    # ---- Monthly spend vs income (bars + line) ----
    ax1 = fig.add_subplot(gs[1, :2])
    _style_axes(ax1)
    x = np.arange(len(monthly))
    labels = pd.to_datetime(monthly["month"] + "-01").dt.strftime("%b")
    ax1.bar(x - 0.2, monthly["total_spend"], width=0.4, label="Spend", color=ACCENT)
    ax1.bar(x + 0.2, monthly["total_income"], width=0.4, label="Income", color=ACCENT2)
    ax1.plot(x, monthly["net_savings"], color=WARN, marker="o", lw=2,
             label="Net savings")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_title("Monthly Spend vs Income", fontsize=11, weight="bold", color=INK)
    ax1.legend(fontsize=8, frameon=False, ncol=3, loc="upper center",
               bbox_to_anchor=(0.5, -0.12))
    ax1.yaxis.set_major_formatter(lambda v, _: f"{v/1000:.0f}k")

    # ---- Category share donut ----
    ax2 = fig.add_subplot(gs[1, 2:])
    top_share = share.head(8)
    other = share["total_spend"][8:].sum()
    vals = list(top_share["total_spend"]) + ([other] if other > 0 else [])
    names = list(top_share["category"]) + (["Other"] if other > 0 else [])
    wedges, _ = ax2.pie(vals, colors=CAT_COLORS[:len(vals)], startangle=90,
                        wedgeprops=dict(width=0.42, edgecolor=CARD))
    ax2.set_title("Spend by Category", fontsize=11, weight="bold", color=INK)
    ax2.legend(wedges, [f"{n}  {v/total_spend:.0%}" for n, v in zip(names, vals)],
               fontsize=7.5, frameon=False, loc="center left",
               bbox_to_anchor=(0.95, 0.5))
    ax2.text(0, 0, _rupee(total_spend), ha="center", va="center",
             fontsize=11, weight="bold", color=INK)

    # ---- Category trend (top 5 categories) ----
    ax3 = fig.add_subplot(gs[2, :2])
    _style_axes(ax3)
    month_cols = [c for c in cat_month.columns if c not in ("category", "total")]
    for i, (_, row) in enumerate(cat_month.head(5).iterrows()):
        ax3.plot(month_cols, [row[c] for c in month_cols], marker="o", lw=1.8,
                 color=CAT_COLORS[i], label=row["category"])
    ax3.set_xticks(range(len(month_cols)))
    ax3.set_xticklabels(pd.to_datetime([m + "-01" for m in month_cols]).strftime("%b"))
    ax3.set_title("Category Trend (Top 5)", fontsize=11, weight="bold", color=INK)
    ax3.legend(fontsize=7.5, frameon=False, ncol=2)
    ax3.yaxis.set_major_formatter(lambda v, _: f"{v/1000:.0f}k")

    # ---- Top merchants ----
    ax4 = fig.add_subplot(gs[2, 2:])
    _style_axes(ax4)
    top10 = merchants.head(10).iloc[::-1]
    ax4.barh(top10["merchant"], top10["total_spend"], color=ACCENT)
    ax4.set_title("Top Merchants by Spend", fontsize=11, weight="bold", color=INK)
    ax4.xaxis.set_major_formatter(lambda v, _: f"{v/1000:.0f}k")
    for y, v in enumerate(top10["total_spend"]):
        ax4.text(v, y, f" {_rupee(v)}", va="center", fontsize=7, color=INK)

    # ---- Subscriptions table ----
    ax5 = fig.add_subplot(gs[3, :])
    ax5.axis("off")
    ax5.set_title("Recurring Subscriptions  (redundant = overlapping service, review/cancel)",
                  fontsize=11, weight="bold", color=INK, loc="left", x=0.0)
    table_df = subs.copy()
    table_df["monthly_amount"] = table_df["monthly_amount"].map(_rupee)
    table_df["annualized_cost"] = table_df["annualized_cost"].map(_rupee)
    table_df["total_paid"] = table_df["total_paid"].map(_rupee)
    show = table_df[["merchant", "category", "months_charged", "monthly_amount",
                     "annualized_cost", "status"]]
    tbl = ax5.table(
        cellText=show.values,
        colLabels=["Merchant", "Category", "Months", "Monthly", "Annualized", "Status"],
        cellLoc="left", loc="center")
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8.5)
    tbl.scale(1, 1.5)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#e3e3ee")
        if r == 0:
            cell.set_facecolor(ACCENT)
            cell.set_text_props(color="white", weight="bold")
        else:
            status = show.iloc[r - 1]["status"]
            if str(status).startswith("Redundant"):
                cell.set_facecolor("#fde8ea")

    fig.savefig(cfg.DASHBOARD_PNG, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print(f"[dashboard] -> {cfg.DASHBOARD_PNG.relative_to(cfg.ROOT)}")


def main() -> None:
    df = pd.read_csv(cfg.CLEAN_CSV, parse_dates=["date"])
    insights = analysis.build_all(df)
    build(df, insights)


if __name__ == "__main__":
    main()
