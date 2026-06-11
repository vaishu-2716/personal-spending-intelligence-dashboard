"""
Generate six months of realistically *messy* raw statements.

Output (data/raw/):
  - upi_transactions_raw.csv   -> mimics a UPI app export
  - bank_statement_raw.csv     -> mimics a bank account statement (different schema)

The mess is intentional and mirrors real Indian statements:
  * inconsistent merchant names (SWIGGY / swiggy@upi / UPI/swiggy/order/...)
  * mixed date formats across and within files
  * amounts as strings with ₹ symbols, commas, and stray spaces
  * DR/CR encoded differently in each source
  * a handful of duplicate rows (double-posted UPI refs)
  * two different schemas that must be unified downstream

Deterministic via RANDOM_SEED so the repo reproduces exactly.
"""

from __future__ import annotations

import csv
import random
from calendar import monthrange
from datetime import date, timedelta

import config as cfg


def _month_starts(start: str, end: str) -> list[date]:
    s = date.fromisoformat(start)
    e = date.fromisoformat(end)
    months, cur = [], date(s.year, s.month, 1)
    while cur <= e:
        months.append(cur)
        cur = date(cur.year + 1, 1, 1) if cur.month == 12 else date(cur.year, cur.month + 1, 1)
    return months


def _rand_date_in_month(rng: random.Random, month_start: date) -> date:
    last_day = monthrange(month_start.year, month_start.month)[1]
    return month_start.replace(day=rng.randint(1, last_day))


def _messy_date(rng: random.Random, d: date) -> str:
    """Return the date in one of several inconsistent string formats."""
    # All formats are day-first (Indian statements) so they parse back
    # unambiguously -- the mess is in the *layout*, not the meaning.
    fmts = [
        d.isoformat(),                       # 2025-12-03
        d.strftime("%d/%m/%Y"),              # 03/12/2025
        d.strftime("%d-%m-%Y"),              # 03-12-2025
        d.strftime("%d-%b-%Y"),              # 03-Dec-2025
        d.strftime("%d %b %Y"),              # 03 Dec 2025
        d.strftime("%d.%m.%Y"),              # 03.12.2025
    ]
    return rng.choices(fmts, weights=[30, 24, 16, 14, 10, 6])[0]


def _messy_amount(rng: random.Random, value: float) -> str:
    """Format an amount as a noisy string (₹, commas, padding)."""
    style = rng.random()
    if style < 0.25:
        return f"₹{value:,.2f}"
    if style < 0.45:
        return f"Rs. {value:,.2f}"
    if style < 0.65:
        return f"{value:,.2f}"
    if style < 0.80:
        return f" {value:.2f} "
    return f"INR {value:,.0f}"


def _pick_merchant(rng: random.Random):
    weights = [m["weight"] for m in cfg.MERCHANTS]
    return rng.choices(cfg.MERCHANTS, weights=weights)[0]


def _spend_amount(rng: random.Random, low: int, high: int) -> float:
    # Skew toward the lower end (most spends are small), round to .xx
    raw = low + (high - low) * (rng.random() ** 1.6)
    return round(raw * cfg.SPEND_SCALE, 2)


def build_rows() -> tuple[list[dict], list[dict]]:
    rng = random.Random(cfg.RANDOM_SEED)
    months = _month_starts(cfg.START_DATE, cfg.END_DATE)

    upi_rows: list[dict] = []
    bank_rows: list[dict] = []
    ref_counter = 100000

    def next_ref() -> int:
        nonlocal ref_counter
        ref_counter += rng.randint(1, 9)
        return ref_counter

    # ---- 1. Everyday discretionary spends (the bulk, ~80/month -> UPI app) ----
    for month_start in months:
        n_txns = rng.randint(70, 95)
        for _ in range(n_txns):
            m = _pick_merchant(rng)
            d = _rand_date_in_month(rng, month_start)
            amount = _spend_amount(rng, *m["amount"])
            raw_variant = rng.choice(m["raw_variants"])
            # append noise to some variants (order ids, ref tails)
            desc = raw_variant
            if raw_variant.endswith("/") or raw_variant.endswith("-"):
                desc = f"{raw_variant}{rng.randint(1000, 99999)}"
            ref = next_ref()
            # ~85% land in UPI export, ~15% post through the bank statement
            if rng.random() < 0.85:
                upi_rows.append({
                    "txn_date": _messy_date(rng, d),
                    "description": desc,
                    "amount": _messy_amount(rng, amount),
                    "txn_type": rng.choice(["DR", "DEBIT", "Dr", "debit"]),
                    "ref_no": f"UPI{ref}",
                })
            else:
                bank_rows.append({
                    "Date": _messy_date(rng, d),
                    "Narration": desc.upper(),
                    "Withdrawal Amt": _messy_amount(rng, amount),
                    "Deposit Amt": "",
                    "Ref No": f"BNK{ref}",
                })

    # ---- 2. Recurring subscriptions (one charge per month each) ----
    for month_start in months:
        for sub in cfg.SUBSCRIPTIONS:
            last_day = monthrange(month_start.year, month_start.month)[1]
            d = month_start.replace(day=min(sub["day"], last_day))
            # tiny date jitter so it isn't suspiciously perfect
            d = d + timedelta(days=rng.randint(-1, 1))
            desc = rng.choice(sub["raw_variants"])
            ref = next_ref()
            upi_rows.append({
                "txn_date": _messy_date(rng, d),
                "description": desc,
                "amount": _messy_amount(rng, float(sub["amount"])),
                "txn_type": rng.choice(["DR", "DEBIT", "Dr"]),
                "ref_no": f"UPI{ref}",
            })

    # ---- 3. Monthly income credit (bank statement, CR side) ----
    inc = cfg.INCOME
    for month_start in months:
        d = month_start.replace(day=inc["day"])
        bank_rows.append({
            "Date": _messy_date(rng, d),
            "Narration": rng.choice(inc["raw_variants"]).upper(),
            "Withdrawal Amt": "",
            "Deposit Amt": _messy_amount(rng, float(inc["amount"])),
            "Ref No": f"BNK{next_ref()}",
        })

    # ---- 4. Inject duplicates (double-posted UPI refs) ----
    for _ in range(max(4, len(upi_rows) // 80)):
        dup = dict(rng.choice(upi_rows))
        upi_rows.append(dup)

    # shuffle so files aren't perfectly time-ordered
    rng.shuffle(upi_rows)
    rng.shuffle(bank_rows)
    return upi_rows, bank_rows


def _write_csv(path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    upi_rows, bank_rows = build_rows()
    _write_csv(cfg.RAW_UPI_CSV, upi_rows,
               ["txn_date", "description", "amount", "txn_type", "ref_no"])
    _write_csv(cfg.RAW_BANK_CSV, bank_rows,
               ["Date", "Narration", "Withdrawal Amt", "Deposit Amt", "Ref No"])
    total = len(upi_rows) + len(bank_rows)
    print(f"[generate] UPI rows : {len(upi_rows)}")
    print(f"[generate] Bank rows: {len(bank_rows)}")
    print(f"[generate] TOTAL    : {total} raw transactions across 6 months")
    print(f"[generate] -> {cfg.RAW_UPI_CSV.relative_to(cfg.ROOT)}")
    print(f"[generate] -> {cfg.RAW_BANK_CSV.relative_to(cfg.ROOT)}")


if __name__ == "__main__":
    main()
