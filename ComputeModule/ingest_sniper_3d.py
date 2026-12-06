"""Ingest Phase 3D IR Sniper recoveries (sniper_3d_1..6.csv) into batches/batch_1..8_filled.csv.

Applies Eq. (1) YTD-to-discrete subtraction (Q1=3M, Q2=6M-3M, Q3=9M-6M, Q4=FY-9M),
post-split share normalization matching daily_prices.csv (auto_adjust=True), and
quarter-end USD/IDR FX conversion (IDR=X) for USD-reporting issuers.

Announcement date priority (strict: NEVER uses placeholder dates for in-universe rows):
1. Explicit verified release_date from IR Sniper 3D disclosures
2. Existing plausible release_date in investing_2014_2024_normalized.csv
3. Existing aligned timestamp in eps_yfinance_raw.csv
4. Placeholder (quarter_end + 45d) ONLY for lag_only rows (in_universe == False)
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import LQ45_DIR, QUARTERLY_EPS_FILE
from step2b_fetch_eps_yfinance import (
    RAW_OUT_FILE,
    align_filings_to_quarters,
    deduplicate_filings,
    fetch_usdidr_quarter_end,
    get_fx_for_quarter,
)

BATCH_DIR = LQ45_DIR / "batches"


def build_date_lookup() -> dict[tuple[str, int, int], tuple[str, bool]]:
    """Combine Investing.com plausible dates + yfinance raw aligned dates."""
    dmap: dict[tuple[str, int, int], tuple[str, bool]] = {}

    inv_path = BATCH_DIR / "investing_2014_2024_normalized.csv"
    if inv_path.exists():
        inv = pd.read_csv(inv_path)
        for r in inv.itertuples(index=False):
            if pd.notna(r.inv_date):
                dmap[(r.ticker, int(r.fiscal_year), int(r.fiscal_quarter))] = (str(r.inv_date), False)

    if RAW_OUT_FILE.exists():
        raw = pd.read_csv(RAW_OUT_FILE)
        raw["ts_wib"] = pd.to_datetime(raw["ts_wib"])
        for t, grp in raw.groupby("ticker", sort=True):
            al = align_filings_to_quarters(deduplicate_filings(grp))
            if not al.empty:
                for r in al.itertuples(index=False):
                    key = (t, int(r.fiscal_year), int(r.fiscal_quarter))
                    # yfinance has exact WIB time, prefer it when present
                    dmap[key] = (str(r.announcement_date), bool(r.announcement_after_close))

    return dmap


def main() -> None:
    fx = fetch_usdidr_quarter_end()
    qeps = pd.read_csv(QUARTERLY_EPS_FILE)
    eps_map = {
        (r.ticker, int(r.fiscal_year), int(r.fiscal_quarter)): float(r.eps_discrete)
        for r in qeps.itertuples(index=False)
        if pd.notna(r.eps_discrete)
    }
    date_lookup = build_date_lookup()

    def fx_q(y: int, q: int) -> float:
        return get_fx_for_quarter(fx, y, q)

    # list of (ticker, fy, fq, eps_idr, override_date_or_None, source_tag)
    recs: list[tuple[str, int, int, float, str | None, str]] = []

    def add_ytd_ni_idr(ticker: str, year: int, ytd_b: dict[int, float], shares_m: float, src: str, split_div: float = 1.0, dates: dict[int, str] | None = None):
        """ytd_b maps quarter (1,2,3,4) -> cumulative NI in IDR billions."""
        dates = dates or {}
        denom = shares_m * split_div
        if 1 in ytd_b:
            recs.append((ticker, year, 1, (ytd_b[1] * 1000.0) / denom, dates.get(1), src))
        for q in (2, 3, 4):
            if q in ytd_b and (q - 1) in ytd_b:
                disc_b = ytd_b[q] - ytd_b[q - 1]
                recs.append((ticker, year, q, (disc_b * 1000.0) / denom, dates.get(q), src))

    def add_ytd_ni_usd(ticker: str, year: int, ytd_m: dict[int, float], shares_m: float, src: str, split_div: float = 1.0, dates: dict[int, str] | None = None):
        """ytd_m maps quarter (1,2,3,4) -> cumulative NI in USD millions."""
        dates = dates or {}
        denom = shares_m * split_div
        if 1 in ytd_m:
            eps_idr = (ytd_m[1] / denom) * fx_q(year, 1)
            recs.append((ticker, year, 1, eps_idr, dates.get(1), src))
        for q in (2, 3, 4):
            if q in ytd_m and (q - 1) in ytd_m:
                disc_m = ytd_m[q] - ytd_m[q - 1]
                eps_idr = (disc_m / denom) * fx_q(year, q)
                recs.append((ticker, year, q, eps_idr, dates.get(q), src))

    # ==================== 3D-1: QUICK-WIN 9 TICKERS ====================
    # SCMA: 6M16=837B, 9M16=101.55 pre-split (/5 = 20.310 post-split) -> Q3 2016!
    scma_6m16 = (837.0 * 1000.0) / (14621.37 * 5.0)
    scma_9m16 = 101.55 / 5.0
    recs.append(("SCMA", 2016, 3, scma_9m16 - scma_6m16, None, "sniper3d1_scma_9m16_minus_6m16"))

    # AKRA: 2016Q1 release date 2016-04-26 + 2014 Q1-Q3 (5:1 split Jan 2022)
    recs.append(("AKRA", 2016, 1, (255.0 * 1000.0) / (3947.0 * 5.0), "2016-04-26", "sniper3d1_akra_1q16_date"))
    akra_q1_14 = (180.3 * 1000.0) / (3913.64 * 5.0)
    akra_6m_14 = 96.45 / 5.0
    akra_9m_14 = (579.0 * 1000.0) / (3913.64 * 5.0)
    recs.append(("AKRA", 2014, 2, akra_6m_14 - akra_q1_14, None, "sniper3d1_akra_2q14"))
    recs.append(("AKRA", 2014, 3, akra_9m_14 - akra_6m_14, None, "sniper3d1_akra_3q14"))

    # WIKA: 2014 Q1-Q4 & 2015 Q1-Q4 (6149.23M shares)
    add_ytd_ni_idr("WIKA", 2014, {1: 167.51, 2: 282.65, 3: 400.71, 4: 615.18}, 6149.23, "sniper3d1_wika_2014")
    add_ytd_ni_idr("WIKA", 2015, {1: 61.51, 2: 200.49, 3: 420.90, 4: 625.04}, 6149.23, "sniper3d1_wika_2015")

    # PTPP: 2014 Q1-Q4 & 2016 Q3 (4842.44M shares)
    add_ytd_ni_idr("PTPP", 2014, {1: 61.43, 2: 146.70, 3: 290.17, 4: 532.00}, 4842.44, "sniper3d1_ptpp_2014")
    recs.append(("PTPP", 2016, 3, ((567.0 - 355.34) * 1000.0) / 4842.44, None, "sniper3d1_ptpp_3q16"))

    # BMTR: 2016 Q2-Q4 (3M=15.1, 6M=42.6, 9M=51.89, FY=14.7)
    recs.append(("BMTR", 2016, 2, 42.6 - 15.1, None, "sniper3d1_bmtr_2q16"))
    recs.append(("BMTR", 2016, 3, 51.89 - 42.6, None, "sniper3d1_bmtr_3q16"))
    recs.append(("BMTR", 2016, 4, 14.7 - 51.89, None, "sniper3d1_bmtr_4q16"))

    # BKSL: 2016Q4 = FY16(16.34) - 9M16(117B/34536.6M = 3.3877)
    recs.append(("BKSL", 2016, 4, 16.34 - (117.0 * 1000.0 / 34536.60), None, "sniper3d1_bksl_4q16"))

    # ITMG: 2016Q4 = (130.709M - 70.0M) / 1107.99M * FX(2016Q4)
    recs.append(("ITMG", 2016, 4, ((130.709 - 70.0) / 1107.99) * fx_q(2016, 4), None, "sniper3d1_itmg_4q16"))

    # ESSA: 2021 Q2 & Q3 (lag-only, USD, 14300M shares)
    add_ytd_ni_usd("ESSA", 2021, {1: 6.40, 2: -10.72, 3: 7.70}, 14300.0, "sniper3d1_essa_2021")

    # HRUM: 2020 Q2, Q3, Q4 (USD, 2534.68M pre-split * 5 = 12673.4M post-split)
    hrum_3m20 = 0.0079 * 2534.68  # 20.024M USD
    add_ytd_ni_usd("HRUM", 2020, {1: hrum_3m20, 2: 21.90, 3: 25.73, 4: 59.004}, 2534.68, "sniper3d1_hrum_2020", split_div=5.0)

    # ==================== 3D-2: BLUE-CHIP 2014-2016 LAGS ====================
    # INDF: 2015 Q1-Q4 (8780.43M shares)
    add_ytd_ni_idr("INDF", 2015, {1: 870.1, 2: 1730.0, 3: 1680.0, 4: 2967.951}, 8780.43, "sniper3d2_indf_2015")

    # LSIP: 2015 Q1-Q4 & 2016 Q1-Q2 (6822.86M shares)
    add_ytd_ni_idr("LSIP", 2015, {1: 153.03, 2: 308.8, 3: 469.699, 4: 623.3}, 6822.86, "sniper3d2_lsip_2015")
    add_ytd_ni_idr("LSIP", 2016, {1: 50.5, 2: 112.5}, 6822.86, "sniper3d2_lsip_2016", dates={2: "2016-08-12"})

    # HMSP: 2014 Q1-Q4, 2015 Q1-Q3, 2016 Q1-Q2 (post 25:1 split basis!)
    add_ytd_ni_idr("HMSP", 2014, {1: 2755.0, 2: 5030.0, 3: 7656.0, 4: 10180.0}, 4383.0, "sniper3d2_hmsp_2014", split_div=25.0)
    add_ytd_ni_idr("HMSP", 2015, {1: 2899.0, 2: 5010.0, 3: 7596.0}, 4383.0, "sniper3d2_hmsp_2015", split_div=25.0)
    hmsp_1q16 = (3110.0 * 1000.0) / (4652.7 * 25.0)
    hmsp_6m16 = 53.0
    recs.append(("HMSP", 2016, 1, hmsp_1q16, "2016-04-27", "sniper3d2_hmsp_1q16"))
    recs.append(("HMSP", 2016, 2, hmsp_6m16 - hmsp_1q16, None, "sniper3d2_hmsp_2q16"))

    # ADRO: 2014 Q3-Q4 & 2015 Q1-Q3 (USD, 31985.96M shares)
    add_ytd_ni_usd("ADRO", 2014, {1: 131.0, 2: 172.0, 3: 225.0, 4: 177.84}, 31985.96, "sniper3d2_adro_2014")
    add_ytd_ni_usd("ADRO", 2015, {1: 59.0, 2: 119.0, 3: 180.017}, 31985.96, "sniper3d2_adro_2015", dates={1: "2015-04-30", 3: "2015-10-30"})

    # ANTM: 2014Q4 (FY14=-78 - sum Q1..Q3), 2015 Q1-Q4, 2016 Q1-Q4
    if all(("ANTM", 2014, q) in eps_map for q in (1, 2, 3)):
        recs.append(("ANTM", 2014, 4, -78.0 - sum(eps_map[("ANTM", 2014, q)] for q in (1, 2, 3)), None, "sniper3d2_antm_4q14"))
    add_ytd_ni_idr("ANTM", 2015, {1: -240.2, 2: -396.0, 3: -1040.0, 4: -1440.0}, 9538.46, "sniper3d2_antm_2015")
    add_ytd_ni_idr("ANTM", 2016, {1: 5.29, 2: 11.03, 3: 38.30, 4: 64.81}, 24030.76, "sniper3d2_antm_2016", dates={4: "2017-03-02"})

    # ==================== 3D-3: MID-CAP 2014-2016 BLOCKS ====================
    add_ytd_ni_idr("ADHI", 2014, {1: 16.23, 2: 60.54, 3: 101.0, 4: 329.075}, 1801.32, "sniper3d3_adhi_2014")
    add_ytd_ni_idr("ADHI", 2015, {1: 10.62, 2: 70.43, 3: 137.3, 4: 463.685}, 1801.32, "sniper3d3_adhi_2015")
    add_ytd_ni_idr("ADHI", 2016, {1: 10.45, 2: 55.50, 3: 115.0, 4: 313.451}, 3560.85, "sniper3d3_adhi_2016")

    # SSMS: 2014 Q3-Q4, 2015 Q3-Q4 (no 3M found)
    add_ytd_ni_idr("SSMS", 2014, {2: 390.0, 3: 477.6, 4: 737.82}, 9525.0, "sniper3d3_ssms_2014")
    add_ytd_ni_idr("SSMS", 2015, {2: 246.96, 3: 416.04, 4: 560.90}, 9525.0, "sniper3d3_ssms_2015")

    # ELSA: 2014Q4 (no Q1-Q3, skip Q4 unless needed; 2015-2016 complete!)
    add_ytd_ni_idr("ELSA", 2015, {1: 65.0, 2: 133.0, 3: 226.0, 4: 375.36}, 7298.50, "sniper3d3_elsa_2015")
    add_ytd_ni_idr("ELSA", 2016, {1: 93.0, 2: 144.89, 3: 178.0, 4: 310.91}, 7298.50, "sniper3d3_elsa_2016")

    # PPRO: 2015-2016 (4:1 split Feb 2017 -> split_div=4.0)
    add_ytd_ni_idr("PPRO", 2015, {1: 80.32, 2: 141.65, 3: 200.60, 4: 300.32}, 14044.0, "sniper3d3_ppro_2015", split_div=4.0)
    add_ytd_ni_idr("PPRO", 2016, {1: 90.0, 2: 157.21, 3: 260.46, 4: 365.40}, 14044.0, "sniper3d3_ppro_2016", split_div=4.0)

    # MPPA: 2014-2016 (5377.96M shares)
    add_ytd_ni_idr("MPPA", 2014, {1: 50.97, 2: 199.73, 3: 289.70, 4: 554.0}, 5377.96, "sniper3d3_mppa_2014")
    add_ytd_ni_idr("MPPA", 2015, {1: 81.58, 2: 175.49, 3: 261.09, 4: 183.0}, 5377.96, "sniper3d3_mppa_2015")
    add_ytd_ni_idr("MPPA", 2016, {1: -123.07, 2: -20.74, 3: 32.58, 4: 38.5}, 5377.96, "sniper3d3_mppa_2016")

    # SILO: 2014 Q3-Q4, 2015 Q1-Q4, 2016 Q1-Q2 (8:1 split Apr 2022)
    add_ytd_ni_idr("SILO", 2014, {2: 46.13, 3: 51.31, 4: 68.985}, 1274.7, "sniper3d3_silo_2014", split_div=8.0)
    add_ytd_ni_idr("SILO", 2015, {1: 34.53, 2: 50.50, 3: 68.0, 4: 61.706}, 1032.0, "sniper3d3_silo_2015", split_div=8.0)
    add_ytd_ni_idr("SILO", 2016, {1: 40.51, 2: 78.50}, 1361.2, "sniper3d3_silo_2016", split_div=8.0)

    # WSBP: 2016 Q2-Q4
    recs.append(("WSBP", 2016, 2, ((341.03 - 101.39) * 1000.0) / 15816.69, None, "sniper3d3_wsbp_2q16"))
    recs.append(("WSBP", 2016, 3, ((391.0 - 341.03) * 1000.0) / 26361.16, None, "sniper3d3_wsbp_3q16"))
    recs.append(("WSBP", 2016, 4, ((634.82 - 391.0) * 1000.0) / 26361.16, None, "sniper3d3_wsbp_4q16"))

    # ==================== 3D-4: BARITO GROUP USD (BRPT, TPIA) ====================
    # BRPT: post all splits (2:1 Jul 2017 & 5:1 Aug 2019 -> 10x for 2016-2017H1, 5x for 2017H2, 1x for 2018-2020)
    add_ytd_ni_usd("BRPT", 2016, {2: 49.30, 3: 93.38, 4: 131.704}, 6979.89, "sniper3d4_brpt_2016", split_div=10.0)
    add_ytd_ni_usd("BRPT", 2017, {2: 66.81, 3: 95.60, 4: 154.196}, 13881.11, "sniper3d4_brpt_2017", split_div=5.0)
    add_ytd_ni_usd("BRPT", 2018, {1: 29.59, 2: 41.65, 3: 57.13, 4: 72.226}, 79093.32, "sniper3d4_brpt_2018")
    add_ytd_ni_usd("BRPT", 2019, {1: 5.81, 2: 10.91, 3: 12.47, 4: 44.130}, 89016.0, "sniper3d4_brpt_2019")
    add_ytd_ni_usd("BRPT", 2020, {1: -2.09, 2: -8.88, 3: 11.29, 4: 36.274}, 93561.77, "sniper3d4_brpt_2020")

    # TPIA: post all splits (5:1 Nov 2017 & 4:1 Aug 2022 -> 20x for 2016-2017Q2, 4x for 2018-2021)
    add_ytd_ni_usd("TPIA", 2016, {1: 38.40, 2: 131.75, 3: 216.66, 4: 300.10}, 3286.96, "sniper3d4_tpia_2016", split_div=20.0)
    add_ytd_ni_usd("TPIA", 2017, {1: 107.80, 2: 174.20, 3: 250.60, 4: 318.62}, 3566.70, "sniper3d4_tpia_2017", split_div=20.0)
    add_ytd_ni_usd("TPIA", 2018, {1: 73.40, 2: 115.21, 3: 169.84, 4: 181.65}, 17833.52, "sniper3d4_tpia_2018", split_div=4.0)
    add_ytd_ni_usd("TPIA", 2019, {1: 17.27, 2: 32.92, 3: 31.45, 4: 22.88}, 17833.52, "sniper3d4_tpia_2019", split_div=4.0)
    add_ytd_ni_usd("TPIA", 2020, {1: -17.83, 2: -29.85, 3: -19.73, 4: 51.352}, 17833.52, "sniper3d4_tpia_2020", split_div=4.0)
    # TPIA 2021Q1 (85M USD) & 2021Q3 (9M 165.7M - 6M; we already have 2021Q2 = 16.2675 IDR post-split in quarterly_eps!)
    tpia_1q21_idr = (85.0 / (17833.52 * 4.0)) * fx_q(2021, 1)
    recs.append(("TPIA", 2021, 1, tpia_1q21_idr, None, "sniper3d4_tpia_1q21"))
    if ("TPIA", 2021, 2) in eps_map:
        tpia_9m21_idr = (165.7 / (21627.89 * 4.0)) * fx_q(2021, 3)
        recs.append(("TPIA", 2021, 3, tpia_9m21_idr - tpia_1q21_idr - eps_map[("TPIA", 2021, 2)], None, "sniper3d4_tpia_3q21"))

    # ==================== 3D-5: APP SINARMAS USD (INKP, TKIM) ====================
    # INKP (5470.98M shares, no split)
    if ("INKP", 2018, 1) in eps_map:
        inkp_6m18_idr = (340.5 / 5470.98) * fx_q(2018, 2)
        recs.append(("INKP", 2018, 2, inkp_6m18_idr - eps_map[("INKP", 2018, 1)], None, "sniper3d5_inkp_2q18"))
    add_ytd_ni_usd("INKP", 2018, {2: 340.5, 3: 516.17, 4: 588.21}, 5470.98, "sniper3d5_inkp_2018")
    add_ytd_ni_usd("INKP", 2019, {1: 73.09, 2: 146.81}, 5470.98, "sniper3d5_inkp_2019")
    add_ytd_ni_usd("INKP", 2020, {1: 179.31, 2: 203.22}, 5470.98, "sniper3d5_inkp_2020")

    # TKIM (3113.22M shares, no split)
    if ("TKIM", 2017, 1) in eps_map:
        tkim_6m17_idr = (4.22 / 3113.22) * fx_q(2017, 2)
        recs.append(("TKIM", 2017, 2, tkim_6m17_idr - eps_map[("TKIM", 2017, 1)], None, "sniper3d5_tkim_2q17"))
        if ("TKIM", 2017, 3) in eps_map:
            tkim_fy17_idr = (27.3 / 3113.22) * fx_q(2017, 4)
            recs.append(("TKIM", 2017, 4, tkim_fy17_idr - tkim_6m17_idr - eps_map[("TKIM", 2017, 3)], None, "sniper3d5_tkim_4q17"))
    if ("TKIM", 2018, 1) in eps_map:
        tkim_6m18_idr = (147.6 / 3113.22) * fx_q(2018, 2)
        recs.append(("TKIM", 2018, 2, tkim_6m18_idr - eps_map[("TKIM", 2018, 1)], None, "sniper3d5_tkim_2q18"))
    add_ytd_ni_usd("TKIM", 2018, {2: 147.6, 3: 247.89, 4: 245.7}, 3113.22, "sniper3d5_tkim_2018")
    add_ytd_ni_usd("TKIM", 2019, {1: 47.92, 2: 104.72, 3: 152.48, 4: 166.52}, 3113.22, "sniper3d5_tkim_2019")
    add_ytd_ni_usd("TKIM", 2020, {1: 156.24, 2: 89.60, 3: 168.26}, 3113.22, "sniper3d5_tkim_2020")

    # ==================== 3D-6: ENERGY/MINING USD (MEDC, MDKA, INDY, BUMI) ====================
    # MEDC (post 4:1 split Sep 2017)
    add_ytd_ni_usd("MEDC", 2017, {1: 43.05, 2: 80.70}, 14318.0, "sniper3d6_medc_2017")
    if ("MEDC", 2017, 3) in eps_map:
        medc_fy17_idr = 0.00887 * fx_q(2017, 4)
        medc_6m17_idr = (80.70 / 14318.0) * fx_q(2017, 2)
        recs.append(("MEDC", 2017, 4, medc_fy17_idr - medc_6m17_idr - eps_map[("MEDC", 2017, 3)], None, "sniper3d6_medc_4q17"))
    add_ytd_ni_usd("MEDC", 2018, {1: 21.63, 2: 41.44, 3: -11.10, 4: -51.30}, 17690.0, "sniper3d6_medc_2018")
    add_ytd_ni_usd("MEDC", 2019, {1: 28.05, 2: 25.48, 3: 19.27, 4: -27.35}, 17916.082, "sniper3d6_medc_2019")
    add_ytd_ni_usd("MEDC", 2020, {1: -19.96, 2: -97.30, 3: -130.00, 4: -188.97}, 22858.0, "sniper3d6_medc_2020")

    # MDKA (post 5:1 split Oct 2019)
    add_ytd_ni_usd("MDKA", 2019, {1: 20.30, 2: 42.25, 3: 66.18, 4: 70.827}, 21401.045, "sniper3d6_mdka_2019")
    add_ytd_ni_usd("MDKA", 2020, {1: 14.974, 2: 38.26, 3: 57.19, 4: 36.196}, 21897.592, "sniper3d6_mdka_2020")

    # INDY (5210M shares, no split)
    add_ytd_ni_usd("INDY", 2016, {1: -4.85, 2: -19.50, 3: -16.31, 4: -67.59}, 5210.0, "sniper3d6_indy_2016")
    recs.append(("INDY", 2017, 1, (22.07 / 5210.0) * fx_q(2017, 1), None, "sniper3d6_indy_1q17"))
    if ("INDY", 2018, 1) in eps_map:
        indy_6m18_idr = (76.30 / 5210.0) * fx_q(2018, 2)
        recs.append(("INDY", 2018, 2, indy_6m18_idr - eps_map[("INDY", 2018, 1)], None, "sniper3d6_indy_2q18"))
    add_ytd_ni_usd("INDY", 2018, {2: 76.30, 3: 112.20, 4: 80.068}, 5210.0, "sniper3d6_indy_2018")
    add_ytd_ni_usd("INDY", 2019, {1: 11.70, 2: 12.70, 3: -8.61}, 5210.0, "sniper3d6_indy_2019")
    if all(("INDY", 2020, q) in eps_map for q in (1, 2, 3)):
        indy_fy20_idr = (-117.542 / 5210.0) * fx_q(2020, 4)
        recs.append(("INDY", 2020, 4, indy_fy20_idr - sum(eps_map[("INDY", 2020, q)] for q in (1, 2, 3)), None, "sniper3d6_indy_4q20"))

    # BUMI
    recs.append(("BUMI", 2016, 1, (40.38 / 36153.808) * fx_q(2016, 1), None, "sniper3d6_bumi_1q16"))
    recs.append(("BUMI", 2016, 4, ((120.3 - 73.0) / 36153.808) * fx_q(2016, 4), None, "sniper3d6_bumi_4q16"))
    add_ytd_ni_usd("BUMI", 2017, {1: 88.04, 2: 162.25, 3: 263.80, 4: 242.746}, 65376.557, "sniper3d6_bumi_2017")
    add_ytd_ni_usd("BUMI", 2018, {1: 90.15, 2: 151.60}, 65376.557, "sniper3d6_bumi_2018")

    # Build deduplicated lookup DataFrame
    rec_rows = []
    for t, y, q, val, ov_dt, src in recs:
        if ov_dt is not None:
            dt, ac = ov_dt, False
        elif (t, y, q) in date_lookup:
            dt, ac = date_lookup[(t, y, q)]
        else:
            dt, ac = np.nan, False
        rec_rows.append(
            {
                "ticker": t,
                "fiscal_year": int(y),
                "fiscal_quarter": int(q),
                "rec_eps": round(float(val), 4),
                "rec_date": dt,
                "rec_ac": ac,
                "rec_source": src,
            }
        )
    rec_df = pd.DataFrame(rec_rows).drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="last")
    rec_df.to_csv(BATCH_DIR / "sniper_3d_consolidated.csv", index=False)
    print(f"Consolidated {len(rec_df)} discrete quarterly EPS rows from Sniper 3D ({int(rec_df['rec_date'].notna().sum())} with verified dates)")

    tot_eps = 0
    tot_dt = 0
    for bid in range(1, 9):
        p = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(p)
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")
        df["source"] = df["source"].astype("object")

        m = df.merge(rec_df, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")
        eps_mask = m["eps_discrete"].isna() & m["rec_eps"].notna()
        m.loc[eps_mask, "eps_discrete"] = m.loc[eps_mask, "rec_eps"]
        m.loc[eps_mask, "source"] = m.loc[eps_mask, "rec_source"]

        dt_mask = m["announcement_date"].isna() & m["rec_date"].notna() & m["eps_discrete"].notna()
        m.loc[dt_mask, "announcement_date"] = m.loc[dt_mask, "rec_date"]
        m.loc[dt_mask, "announcement_after_close"] = m.loc[dt_mask, "rec_ac"]

        # Lag-only placeholder ONLY when in_universe == False
        lag_mask = (~m["in_universe"]) & m["eps_discrete"].notna() & m["announcement_date"].isna()
        if lag_mask.any():
            q_ends = [
                pd.Period(f"{int(y)}Q{int(q)}", freq="Q").end_time.normalize() + pd.Timedelta(days=45)
                for y, q in zip(m.loc[lag_mask, "fiscal_year"], m.loc[lag_mask, "fiscal_quarter"])
            ]
            m.loc[lag_mask, "announcement_date"] = [d.strftime("%Y-%m-%d") for d in q_ends]
            m.loc[lag_mask, "announcement_after_close"] = False
            m.loc[lag_mask, "source"] = m.loc[lag_mask, "source"].fillna("").astype(str) + "|lag_date_placeholder"

        m = m.drop(columns=["rec_eps", "rec_date", "rec_ac", "rec_source"])
        m.to_csv(p, index=False)
        ne = int(eps_mask.sum())
        nd = int(dt_mask.sum())
        tot_eps += ne
        tot_dt += nd
        print(f"  Batch {bid}: +{ne} EPS, +{nd} verified dates")

    print(f"\nTOTAL Sniper 3D ingested: +{tot_eps} EPS, +{tot_dt} verified dates")


if __name__ == "__main__":
    main()
