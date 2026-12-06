"""Central configuration for the LQ45 PEAD research pipeline.

Matches Chapters I-III of:
'The Effect of Earnings Surprise on Post-Earnings Announcement Drift:
Evidence from LQ45 Stocks on the Indonesia Stock Exchange'
"""

from pathlib import Path

# Directory layout (relative to ComputeModule/)
COMPUTE_DIR = Path(__file__).resolve().parent
ROOT_DIR = COMPUTE_DIR.parent
LQ45_DIR = ROOT_DIR / "LQ45 Constituent Crosstable List"
JKSE_DIR = ROOT_DIR / "JKSE DATA"
OUTPUT_DIR = COMPUTE_DIR / "outputs"

# Default input file paths (fill in real data or copy from *_template.csv)
LQ45_CONSTITUENTS_FILE = LQ45_DIR / "lq45_constituents.csv"
QUARTERLY_EPS_FILE = LQ45_DIR / "quarterly_eps.csv"
DAILY_PRICES_FILE = JKSE_DIR / "daily_prices.csv"
IHSG_DAILY_FILE = JKSE_DIR / "ihsg_daily.csv"
LQ45_INDEX_DAILY_FILE = JKSE_DIR / "lq45_index_daily.csv"

# Study period (Section 1.4.1b, Table 3.1)
START_YEAR = 2016
END_YEAR = 2025
EPS_BASELINE_YEAR = 2015  # Used only to compute 2016 SUE (t-4)

# Market index tickers for Yahoo Finance
IHSG_TICKER = "^JKSE"
LQ45_INDEX_TICKER = "^JKLQ45"
IDX_SUFFIX = ".JK"

# Event windows relative to Day 0 (Section 3.2.3, Eq. 4)
WINDOWS = {
    "car_m1_p1": (-1, 1),    # Immediate announcement reaction (H2)
    "car_p2_p31": (2, 31),   # 30-day supplementary drift (Table 3.8)
    "car_p2_p61": (2, 61),   # 60-day main drift (H1, H3a, H3b)
}

# Winsorization limits (Section 3.2.3, Section 3.5.1d)
WINSOR_LOWER = 0.01
WINSOR_UPPER = 0.99

# Portfolio sorting
N_QUINTILES = 5
N_TERCILES = 3

# Significance levels (Section 3.5.3, Table 3.7)
ALPHA_PRIMARY = 0.05
ALPHA_LEVELS = (0.01, 0.05, 0.10)

# Financial-sector keywords excluded per Section 1.4.1a & Section 3.3 Step 3b
FINANCIAL_SECTOR_KEYWORDS = (
    "financial",
    "finance",
    "bank",
    "keuangan",
    "insurance",
    "asuransi",
    "multifinance",
    "securities",
)
