"""
Central configuration for the Personal Spending Intelligence pipeline.

Everything that the data generator, the cleaner, and the analysis layer need to
agree on lives here: the merchant catalog, category rules, subscription
definitions, and the date window. Keeping it in one place means the messy raw
data and the standardized output stay in sync.
"""

from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Paths
# --------------------------------------------------------------------------- #
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = ROOT / "reports"

RAW_UPI_CSV = RAW_DIR / "upi_transactions_raw.csv"
RAW_BANK_CSV = RAW_DIR / "bank_statement_raw.csv"
CLEAN_CSV = PROCESSED_DIR / "transactions_clean.csv"
CLEAN_PARQUET = PROCESSED_DIR / "transactions_clean.parquet"
EXCEL_REPORT = PROCESSED_DIR / "spending_dashboard.xlsx"
DASHBOARD_PNG = REPORTS_DIR / "dashboard.png"

# --------------------------------------------------------------------------- #
# Analysis window: six months of statements (resume = "6 months of UPI + bank")
# --------------------------------------------------------------------------- #
START_DATE = "2025-12-01"
END_DATE = "2026-05-31"
RANDOM_SEED = 42  # deterministic => the repo reproduces byte-for-byte

# Scales only discretionary merchant spends (NOT subscriptions/income, which
# keep real-world prices) so total monthly spend stays realistic for a student.
SPEND_SCALE = 0.42

# Currency for an Indian student's UPI + bank statements
CURRENCY = "INR"
CURRENCY_SYMBOL = "₹"  # ₹

# --------------------------------------------------------------------------- #
# Categories
# --------------------------------------------------------------------------- #
CATEGORIES = [
    "Food & Dining",
    "Groceries",
    "Transport",
    "Shopping",
    "Subscriptions",
    "Entertainment",
    "Utilities & Bills",
    "Rent",
    "Health & Fitness",
    "Education",
    "Cash & Transfers",
    "Income",
    "Uncategorized",
]

# Discretionary buckets that the savings model treats as "trimmable".
DISCRETIONARY_CATEGORIES = {
    "Food & Dining",
    "Shopping",
    "Entertainment",
    "Subscriptions",
}

# --------------------------------------------------------------------------- #
# Merchant catalog
# --------------------------------------------------------------------------- #
# Each merchant defines:
#   canonical     -> the clean name we want in the final dataset
#   category      -> spending category
#   raw_variants  -> the inconsistent ways it shows up on real statements
#                    (the generator picks one at random per transaction)
#   amount        -> (low, high) rupee range for a single spend
#   weight        -> relative frequency of this merchant
# Subscriptions are defined separately below.
# --------------------------------------------------------------------------- #
MERCHANTS = [
    # ---- Food & Dining ----
    {"canonical": "Swiggy", "category": "Food & Dining",
     "raw_variants": ["UPI/swiggy/order/", "SWIGGY*ORDER", "Swiggy Bundl Tech",
                      "swiggy@upi", "SWIGGY  ", "Swiggy*Instamart"],
     "amount": (140, 540), "weight": 12},
    {"canonical": "Zomato", "category": "Food & Dining",
     "raw_variants": ["ZOMATO LTD", "zomato online order", "UPI-ZOMATO-",
                      "Zomato*Order", "zomato@hdfcbank", "ZOMATO  PVT"],
     "amount": (160, 600), "weight": 11},
    {"canonical": "Dominos Pizza", "category": "Food & Dining",
     "raw_variants": ["DOMINOS", "Jubilant Foodworks", "dominos pizza upi",
                      "DOMINO'S PIZZA  HYD"],
     "amount": (250, 780), "weight": 4},
    {"canonical": "Starbucks", "category": "Food & Dining",
     "raw_variants": ["STARBUCKS", "Tata Starbucks", "starbucks coffee"],
     "amount": (220, 560), "weight": 3},
    {"canonical": "Local Tiffin Center", "category": "Food & Dining",
     "raw_variants": ["SRI SAI TIFFINS", "tiffin center upi", "UPI/saitiffins/",
                      "Sri Sai Tiffin Cntr"],
     "amount": (40, 130), "weight": 9},

    # ---- Groceries ----
    {"canonical": "Blinkit", "category": "Groceries",
     "raw_variants": ["BLINKIT", "Grofers India", "blinkit@upi", "UPI-BLINKIT-",
                      "Blinkit  Grocery"],
     "amount": (180, 900), "weight": 8},
    {"canonical": "BigBasket", "category": "Groceries",
     "raw_variants": ["BIGBASKET", "Supermarket Grocery", "bigbasket online",
                      "BB Daily", "bigbasket@upi"],
     "amount": (300, 1600), "weight": 5},
    {"canonical": "Reliance Fresh", "category": "Groceries",
     "raw_variants": ["RELIANCE FRESH", "Reliance Retail", "RELIANCE SMART  HYD"],
     "amount": (250, 1900), "weight": 4},

    # ---- Transport ----
    {"canonical": "Uber", "category": "Transport",
     "raw_variants": ["UBER", "Uber India Systems", "uber*trip", "UBER  RIDES",
                      "uber@upi"],
     "amount": (70, 420), "weight": 9},
    {"canonical": "Ola", "category": "Transport",
     "raw_variants": ["OLA", "ANI Technologies", "Ola Cabs", "ola money",
                      "OLA  RIDE"],
     "amount": (80, 380), "weight": 5},
    {"canonical": "Rapido", "category": "Transport",
     "raw_variants": ["RAPIDO", "Roppen Transport", "rapido bike", "UPI/rapido/"],
     "amount": (30, 160), "weight": 6},
    {"canonical": "Indian Oil Petrol", "category": "Transport",
     "raw_variants": ["INDIAN OIL", "IOCL PETROL PUMP", "indianoil@upi",
                      "HP PETROL PUMP"],
     "amount": (200, 1200), "weight": 3},

    # ---- Shopping ----
    {"canonical": "Amazon", "category": "Shopping",
     "raw_variants": ["AMAZON", "Amazon Pay India", "amazon@upi", "AMZN  Mktp",
                      "Amazon*Order", "AMAZON SELLER SVCS"],
     "amount": (250, 3500), "weight": 9},
    {"canonical": "Flipkart", "category": "Shopping",
     "raw_variants": ["FLIPKART", "Flipkart Internet", "flipkart@upi",
                      "FKRT  ORDER", "Flipkart*Order"],
     "amount": (300, 4200), "weight": 6},
    {"canonical": "Myntra", "category": "Shopping",
     "raw_variants": ["MYNTRA", "Myntra Designs", "myntra@upi", "MYNTRA  FASHION"],
     "amount": (500, 3200), "weight": 4},
    {"canonical": "Nykaa", "category": "Shopping",
     "raw_variants": ["NYKAA", "FSN E Commerce", "nykaa@upi"],
     "amount": (300, 2200), "weight": 3},

    # ---- Entertainment ----
    {"canonical": "BookMyShow", "category": "Entertainment",
     "raw_variants": ["BOOKMYSHOW", "Bigtree Entertainment", "bookmyshow@upi",
                      "BMS  TICKETS"],
     "amount": (200, 900), "weight": 4},
    {"canonical": "PVR Cinemas", "category": "Entertainment",
     "raw_variants": ["PVR", "PVR INOX LTD", "pvr cinemas hyd"],
     "amount": (300, 1100), "weight": 2},

    # ---- Utilities & Bills ----
    {"canonical": "Airtel Recharge", "category": "Utilities & Bills",
     "raw_variants": ["AIRTEL", "Bharti Airtel", "airtel prepaid", "airtel@upi",
                      "AIRTEL  RECHARGE"],
     "amount": (199, 799), "weight": 4},
    {"canonical": "Jio Recharge", "category": "Utilities & Bills",
     "raw_variants": ["JIO", "Reliance Jio", "jio prepaid recharge", "myjio@upi"],
     "amount": (239, 899), "weight": 3},
    {"canonical": "Electricity Board", "category": "Utilities & Bills",
     "raw_variants": ["TSSPDCL", "ELECTRICITY BILL", "tsspdcl@upi", "POWER BILL PAYMENT"],
     "amount": (600, 2400), "weight": 2},

    # ---- Health & Fitness ----
    {"canonical": "Apollo Pharmacy", "category": "Health & Fitness",
     "raw_variants": ["APOLLO PHARMACY", "Apollo Hospitals", "apollo@upi",
                      "APOLLO  MEDS"],
     "amount": (120, 1400), "weight": 3},
    {"canonical": "1mg", "category": "Health & Fitness",
     "raw_variants": ["TATA 1MG", "1mg online", "1mg@upi"],
     "amount": (150, 1200), "weight": 2},

    # ---- Education ----
    {"canonical": "Udemy", "category": "Education",
     "raw_variants": ["UDEMY", "Udemy Online Courses", "udemy@upi"],
     "amount": (399, 599), "weight": 2},
    {"canonical": "College Canteen", "category": "Food & Dining",
     "raw_variants": ["SNIST CANTEEN", "college canteen upi", "UPI/canteen/"],
     "amount": (30, 120), "weight": 7},

    # ---- Cash & Transfers ----
    {"canonical": "Friend Transfer", "category": "Cash & Transfers",
     "raw_variants": ["UPI/p2p/", "PAY TO CONTACT", "Sent via UPI", "P2P TRANSFER",
                      "UPI-PERSONAL-"],
     "amount": (50, 1500), "weight": 7},
    {"canonical": "ATM Withdrawal", "category": "Cash & Transfers",
     "raw_variants": ["ATM WDL", "NWD CASH", "ATM CASH WITHDRAWAL", "ATM-HYD-"],
     "amount": (500, 3000), "weight": 2},
]

# --------------------------------------------------------------------------- #
# Subscriptions (recurring monthly). The generator charges these every month so
# the analysis layer can rediscover them -- including a couple of "forgotten"
# ones the user no longer actively uses.
# --------------------------------------------------------------------------- #
# service_type groups subscriptions that serve overlapping needs. The savings
# model keeps the highest-cost service in each group as "primary" and flags the
# rest as redundant ("you already pay for this") -- a purely data-driven signal
# that needs no usage data.
SUBSCRIPTIONS = [
    {"canonical": "Netflix", "category": "Subscriptions", "amount": 649,
     "day": 5, "service_type": "Video Streaming",
     "raw_variants": ["NETFLIX", "Netflix.com", "netflix@upi",
                      "NETFLIX  SUBSCRIPTION"]},
    {"canonical": "Spotify", "category": "Subscriptions", "amount": 119,
     "day": 8, "service_type": "Music Streaming",
     "raw_variants": ["SPOTIFY", "Spotify India", "spotify@upi"]},
    {"canonical": "Amazon Prime", "category": "Subscriptions", "amount": 179,
     "day": 14, "service_type": "Video Streaming",
     "raw_variants": ["AMAZON PRIME", "Prime Membership", "primevideo@upi"]},
    {"canonical": "Disney+ Hotstar", "category": "Subscriptions", "amount": 299,
     "day": 19, "service_type": "Video Streaming",
     "raw_variants": ["HOTSTAR", "Disney Hotstar", "hotstar@upi"]},
    {"canonical": "YouTube Premium", "category": "Subscriptions", "amount": 129,
     "day": 22, "service_type": "Video Streaming",
     "raw_variants": ["GOOGLE YOUTUBEPREMIUM", "YouTube Premium", "google@upi"]},
    {"canonical": "Cult.fit", "category": "Health & Fitness", "amount": 1299,
     "day": 2, "service_type": "Fitness",
     "raw_variants": ["CULTFIT", "Curefit Healthcare", "cultfit@upi"]},
]

# Fraction of discretionary spend a realistic budget could trim (documented
# assumption behind the headline savings number, tunable).
DISCRETIONARY_TRIM_RATE = 0.24

# Monthly income credit (stipend / pocket money) so the dataset has CR rows too.
INCOME = {
    "canonical": "Monthly Allowance",
    "category": "Income",
    "amount": 30000,
    "day": 1,
    "raw_variants": ["NEFT CR-ALLOWANCE", "IMPS/POCKETMONEY/", "FUND TRANSFER CR",
                     "UPI CR-FAMILY"],
}
