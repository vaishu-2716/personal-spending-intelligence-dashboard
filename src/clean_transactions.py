"""
Clean and unify the two messy raw sources into one analysis-ready dataset.

Steps:
  1. Load both raw files (different schemas).
  2. Normalize each into a common shape: date, raw_description, amount, direction.
  3. Parse the inconsistent date strings and noisy amount strings.
  4. Standardize merchant names via a keyword map (the headline transform).
  5. Assign a spending category per standardized merchant.
  6. De-duplicate double-posted transactions.
  7. Add analytical helper columns (month, weekday, is_subscription, etc.).
  8. Write tidy CSV + Parquet to data/processed/.

This is the Python (Pandas) half of the resume bullet:
"Turned 6 months of messy UPI and bank statements into a clean, structured
 dataset of 500+ transactions ... standardizing inconsistent merchant names."
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

import config as cfg

# --------------------------------------------------------------------------- #
# Merchant standardization map: keyword (lowercased, regex) -> (canonical, category)
# Built once from the catalog + subscriptions so the rules never drift from the
# data generator.
# --------------------------------------------------------------------------- #
def _build_keyword_map() -> list[tuple[re.Pattern, str, str]]:
    rules: list[tuple[re.Pattern, str, str]] = []

    def keyword_from(canonical: str, variants: list[str]) -> set[str]:
        kws = {canonical.lower().split()[0]}
        for v in variants:
            token = re.sub(r"[^a-z0-9]", " ", v.lower()).split()
            # drop generic UPI/transfer noise words
            token = [t for t in token if t not in {
                "upi", "order", "online", "ltd", "pvt", "india", "systems",
                "hyd", "recharge", "subscription", "membership", "prepaid",
                "cash", "withdrawal", "wdl", "nwd", "payment", "bill", "to",
                "contact", "via", "sent", "fund", "transfer", "cr", "neft",
                "imps", "p2p", "personal", "designs", "internet", "retail",
                "technologies", "foodworks", "jubilant", "tata", "bharti",
                "reliance", "healthcare", "hospitals", "entertainment",
                "bigtree", "roppen", "ani", "fsn", "commerce", "designs",
                "svcs", "seller", "mktp", "instamart", "daily", "grocery",
                "cntr", "center", "rides", "ride", "trip", "cabs", "money",
                "fashion", "tickets", "meds", "courses", "designs", "google",
                "designs", "internet", "smart", "fresh", "pump", "board",
                "credit", "salary", "stipend", "designs",
            }]
            kws.update(t for t in token if len(t) >= 3)
        return kws

    for m in cfg.MERCHANTS:
        for kw in keyword_from(m["canonical"], m["raw_variants"]):
            rules.append((re.compile(re.escape(kw)), m["canonical"], m["category"]))
    for s in cfg.SUBSCRIPTIONS:
        for kw in keyword_from(s["canonical"], s["raw_variants"]):
            rules.append((re.compile(re.escape(kw)), s["canonical"], s["category"]))
    for kw in keyword_from(cfg.INCOME["canonical"], cfg.INCOME["raw_variants"]):
        rules.append((re.compile(re.escape(kw)), cfg.INCOME["canonical"], cfg.INCOME["category"]))

    # Longer keywords first so "amazon prime" beats "amazon"
    rules.sort(key=lambda r: len(r[0].pattern), reverse=True)
    return rules


_KEYWORD_MAP = _build_keyword_map()
_SUBSCRIPTION_NAMES = {s["canonical"] for s in cfg.SUBSCRIPTIONS}


# --------------------------------------------------------------------------- #
# Field-level parsers
# --------------------------------------------------------------------------- #
_DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y", "%d.%m.%Y",
]


def parse_date(value: str) -> pd.Timestamp:
    s = str(value).strip()
    for fmt in _DATE_FORMATS:
        try:
            return pd.Timestamp(pd.to_datetime(s, format=fmt))
        except (ValueError, TypeError):
            continue
    # last resort: let pandas guess (dayfirst, since these are Indian statements)
    return pd.to_datetime(s, dayfirst=True, errors="coerce")


# Match the first numeric token, tolerating thousands separators and decimals,
# while ignoring currency words/symbols like "Rs.", "INR", "₹" (the period in
# "Rs." must NOT leak into the number).
_AMOUNT_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def parse_amount(value) -> float:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    s = str(value).strip()
    if not s:
        return np.nan
    match = _AMOUNT_RE.search(s)
    if not match:
        return np.nan
    try:
        return round(float(match.group().replace(",", "")), 2)
    except ValueError:
        return np.nan


def standardize_merchant(raw_description: str) -> tuple[str, str]:
    """Map a messy description to (canonical_merchant, category)."""
    text = re.sub(r"[^a-z0-9]", " ", str(raw_description).lower())
    for pattern, canonical, category in _KEYWORD_MAP:
        if pattern.search(text):
            return canonical, category
    return "Unknown Merchant", "Uncategorized"


# --------------------------------------------------------------------------- #
# Source loaders -> common schema
# --------------------------------------------------------------------------- #
def _load_upi() -> pd.DataFrame:
    df = pd.read_csv(cfg.RAW_UPI_CSV, dtype=str)
    out = pd.DataFrame({
        "date": df["txn_date"].map(parse_date),
        "raw_description": df["description"].astype(str).str.strip(),
        "amount": df["amount"].map(parse_amount),
        "direction": df["txn_type"].str.upper().str.strip().map(
            lambda t: "credit" if t.startswith("CR") else "debit"),
        "ref_no": df["ref_no"].astype(str).str.strip(),
        "source": "UPI",
    })
    return out


def _load_bank() -> pd.DataFrame:
    df = pd.read_csv(cfg.RAW_BANK_CSV, dtype=str)
    withdrawal = df["Withdrawal Amt"].map(parse_amount)
    deposit = df["Deposit Amt"].map(parse_amount)
    out = pd.DataFrame({
        "date": df["Date"].map(parse_date),
        "raw_description": df["Narration"].astype(str).str.strip(),
        "amount": withdrawal.fillna(deposit),
        "direction": np.where(deposit.notna(), "credit", "debit"),
        "ref_no": df["Ref No"].astype(str).str.strip(),
        "source": "Bank",
    })
    return out


# --------------------------------------------------------------------------- #
# Pipeline
# --------------------------------------------------------------------------- #
def clean() -> pd.DataFrame:
    raw = pd.concat([_load_upi(), _load_bank()], ignore_index=True)
    before = len(raw)

    # drop rows we could not parse
    raw = raw.dropna(subset=["date", "amount"])
    raw = raw[raw["amount"] > 0]

    # standardize merchant + category
    std = raw["raw_description"].map(standardize_merchant)
    raw["merchant"] = std.map(lambda t: t[0])
    raw["category"] = std.map(lambda t: t[1])

    # de-duplicate: same date + merchant + amount + ref => double post
    raw = raw.sort_values("date").drop_duplicates(
        subset=["date", "merchant", "amount", "ref_no"], keep="first")

    # signed amount: debits negative, credits positive (handy for running totals)
    raw["signed_amount"] = np.where(raw["direction"] == "credit",
                                    raw["amount"], -raw["amount"])

    # analytical helper columns
    raw["month"] = raw["date"].dt.to_period("M").astype(str)
    raw["month_name"] = raw["date"].dt.strftime("%b %Y")
    raw["weekday"] = raw["date"].dt.day_name()
    raw["day"] = raw["date"].dt.day
    raw["is_weekend"] = raw["date"].dt.weekday >= 5
    raw["is_subscription"] = raw["merchant"].isin(_SUBSCRIPTION_NAMES)
    raw["is_discretionary"] = raw["category"].isin(cfg.DISCRETIONARY_CATEGORIES)

    cols = ["date", "month", "month_name", "weekday", "day", "is_weekend",
            "merchant", "category", "direction", "amount", "signed_amount",
            "is_subscription", "is_discretionary", "source", "raw_description",
            "ref_no"]
    clean_df = raw[cols].sort_values("date").reset_index(drop=True)

    after = len(clean_df)
    unknown = int((clean_df["merchant"] == "Unknown Merchant").sum())
    print(f"[clean] raw rows in        : {before}")
    print(f"[clean] dropped/duplicates : {before - after}")
    print(f"[clean] clean rows out     : {after}")
    print(f"[clean] distinct merchants : {clean_df['merchant'].nunique()}")
    print(f"[clean] unmatched merchants: {unknown} "
          f"({unknown / after:.1%} -> standardization coverage "
          f"{1 - unknown / after:.1%})")
    return clean_df


def main() -> None:
    df = clean()
    cfg.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(cfg.CLEAN_CSV, index=False)
    try:
        df.to_parquet(cfg.CLEAN_PARQUET, index=False)
        print(f"[clean] -> {cfg.CLEAN_PARQUET.relative_to(cfg.ROOT)}")
    except Exception as exc:  # pyarrow optional
        print(f"[clean] parquet skipped ({exc.__class__.__name__}: install pyarrow)")
    print(f"[clean] -> {cfg.CLEAN_CSV.relative_to(cfg.ROOT)}")


if __name__ == "__main__":
    main()
