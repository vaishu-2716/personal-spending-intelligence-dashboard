"""
Unit + integration tests for the spending-intelligence pipeline.

Run:
    pytest -q
    pytest --cov=src --cov-report=term-missing
"""

import math

import pandas as pd
import pytest

import analysis
import clean_transactions as ct
import config as cfg
import generate_data


# --------------------------------------------------------------------------- #
# Field parsers (unit)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("raw,expected", [
    ("Rs. 208.16", 208.16),     # the period in "Rs." must not leak
    ("₹1,234.56", 1234.56),
    ("INR 649", 649.0),
    (" 3148.22 ", 3148.22),
    ("66.04", 66.04),
    ("Rs. 3,914.47", 3914.47),
])
def test_parse_amount_valid(raw, expected):
    assert ct.parse_amount(raw) == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["", "   ", "abc", None])
def test_parse_amount_invalid(raw):
    assert math.isnan(ct.parse_amount(raw))


@pytest.mark.parametrize("raw,iso", [
    ("2025-12-03", "2025-12-03"),
    ("03/12/2025", "2025-12-03"),
    ("03-12-2025", "2025-12-03"),
    ("03-Dec-2025", "2025-12-03"),
    ("03 Dec 2025", "2025-12-03"),
    ("03.12.2025", "2025-12-03"),
])
def test_parse_date_formats(raw, iso):
    assert ct.parse_date(raw).date().isoformat() == iso


@pytest.mark.parametrize("desc,merchant,category", [
    ("UPI/swiggy/order/8347", "Swiggy", "Food & Dining"),
    ("ZOMATO LTD", "Zomato", "Food & Dining"),
    ("AMZN  Mktp", "Amazon", "Shopping"),
    ("NETFLIX  SUBSCRIPTION", "Netflix", "Subscriptions"),
    ("uber*trip", "Uber", "Transport"),
])
def test_standardize_merchant(desc, merchant, category):
    m, c = ct.standardize_merchant(desc)
    assert (m, c) == (merchant, category)


def test_standardize_merchant_unknown():
    m, c = ct.standardize_merchant("SOME RANDOM BIZ XYZ")
    assert m == "Unknown Merchant"
    assert c == "Uncategorized"


# --------------------------------------------------------------------------- #
# End-to-end pipeline (integration) — generated once, asserted many ways
# --------------------------------------------------------------------------- #
@pytest.fixture(scope="module")
def clean_df():
    generate_data.main()
    return ct.clean()


def test_resume_claim_500_plus_transactions(clean_df):
    assert len(clean_df) >= 500, "resume claims 500+ clean transactions"


def test_six_month_window(clean_df):
    assert clean_df["month"].nunique() == 6
    assert clean_df["date"].min().date().isoformat() >= cfg.START_DATE
    assert clean_df["date"].max().date().isoformat() <= cfg.END_DATE


def test_amounts_are_positive(clean_df):
    assert (clean_df["amount"] > 0).all()


def test_standardization_coverage(clean_df):
    unknown = (clean_df["merchant"] == "Unknown Merchant").mean()
    assert unknown < 0.15, "merchant standardization should cover >85%"


def test_no_duplicate_refs_same_txn(clean_df):
    dupes = clean_df.duplicated(
        subset=["date", "merchant", "amount", "ref_no"]).sum()
    assert dupes == 0


def test_savings_opportunity_near_15_percent(clean_df):
    sav = analysis.savings_opportunity(clean_df)
    assert 0.12 <= sav["est_savings_rate"] <= 0.18, sav["est_savings_rate"]
    assert sav["est_monthly_savings"] > 0


def test_redundant_subscriptions_detected(clean_df):
    subs = analysis.subscriptions(clean_df)
    redundant = subs[subs["status"].str.startswith("Redundant")]
    # Netflix stays primary; Prime, Hotstar, YouTube flagged in Video Streaming
    assert len(redundant) == 3


def test_monthly_summary_balanced(clean_df):
    monthly = analysis.monthly_summary(clean_df)
    assert len(monthly) == 6
    # income should exceed spend on average (positive net savings story)
    assert monthly["net_savings"].mean() > 0
