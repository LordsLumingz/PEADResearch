"""Ingest StockAnalysis Wave 1 (IDR Basic EPS) + Wave 2 (USD Net Income / Shares)
into LQ45 Constituent Crosstable List/batches/batch_1..8_filled.csv.

For USD-reporting tickers, computes exact unrounded Basic EPS in USD as:
    eps_usd = net_income_usd_m / shares_basic_m
and converts to IDR using the quarter-end USD/IDR close rate (IDR=X via yfinance).
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from config import LQ45_DIR
from step2b_fetch_eps_yfinance import fetch_usdidr_quarter_end, get_fx_for_quarter

BATCH_DIR = LQ45_DIR / "batches"


def parse_quarter_label(qlabel: str) -> tuple[int, int]:
    # e.g. 'Q4 2025' -> (2025, 4)
    parts = str(qlabel).strip().split()
    fq = int(parts[0].replace("Q", ""))
    fy = int(parts[1])
    return fy, fq


def build_stockanalysis_lookup() -> pd.DataFrame:
    fx_series = fetch_usdidr_quarter_end()

    # 1. Load Wave 1 IDR & USD Basic EPS
    w1_frames = [pd.read_csv(BATCH_DIR / f"sa_wave_1{c}.csv") for c in ("a", "b", "c", "d", "e")]
    w1 = pd.concat(w1_frames, ignore_index=True)
    parsed = w1["quarter_label"].map(parse_quarter_label)
    w1["fiscal_year"] = [p[0] for p in parsed]
    w1["fiscal_quarter"] = [p[1] for p in parsed]
    w1["eps_num"] = pd.to_numeric(w1["eps_basic"], errors="coerce")

    # Keep IDR rows directly; for USD rows, only keep ITMG from w1 (high EPS, no 0.00 rounding)
    idr_rows = w1[w1["currency"] == "IDR"].copy()
    idr_rows["eps_discrete_idr"] = idr_rows["eps_num"]
    idr_rows["sa_source"] = "stockanalysis_eps_basic_idr"

    itmg_rows = w1[(w1["ticker"] == "ITMG") & (w1["currency"] == "USD")].copy()
    itmg_rows["fx_usdidr"] = [
        get_fx_for_quarter(fx_series, int(y), int(q))
        for y, q in zip(itmg_rows["fiscal_year"], itmg_rows["fiscal_quarter"])
    ]
    itmg_rows["eps_discrete_idr"] = itmg_rows["eps_num"] * itmg_rows["fx_usdidr"]
    itmg_rows["sa_source"] = "stockanalysis_eps_basic_usd_fx"

    # 2. Load Wave 2 USD precision (Net Income / Basic Shares)
    w2_frames = [pd.read_csv(BATCH_DIR / f"sa_usd_2{c}.csv") for c in ("a", "b")]
    w2 = pd.concat(w2_frames, ignore_index=True)
    parsed2 = w2["quarter_label"].map(parse_quarter_label)
    w2["fiscal_year"] = [p[0] for p in parsed2]
    w2["fiscal_quarter"] = [p[1] for p in parsed2]
    w2["ni"] = pd.to_numeric(w2["net_income_usd_m"], errors="coerce")
    w2["sh"] = pd.to_numeric(w2["shares_basic_m"], errors="coerce")
    w2["eps_usd"] = np.where((w2["sh"] > 0) & w2["ni"].notna(), w2["ni"] / w2["sh"], np.nan)
    w2["fx_usdidr"] = [
        get_fx_for_quarter(fx_series, int(y), int(q))
        for y, q in zip(w2["fiscal_year"], w2["fiscal_quarter"])
    ]
    w2["eps_discrete_idr"] = w2["eps_usd"] * w2["fx_usdidr"]
    w2["sa_source"] = "stockanalysis_ni_div_shares_usd_fx"

    cols = ["ticker", "fiscal_year", "fiscal_quarter", "eps_discrete_idr", "sa_source"]
    combined = pd.concat([idr_rows[cols], itmg_rows[cols], w2[cols]], ignore_index=True)
    combined = combined[combined["eps_discrete_idr"].notna()].copy()
    combined["eps_discrete_idr"] = combined["eps_discrete_idr"].round(4)
    combined = combined.drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="last")
    return combined


def main() -> None:
    sa = build_stockanalysis_lookup()
    sa.to_csv(BATCH_DIR / "stockanalysis_2021q4_2025q4_idr.csv", index=False)
    print(f"Built consolidated StockAnalysis lookup: {len(sa)} rows across {sa['ticker'].nunique()} tickers")

    total_filled_eps = 0
    total_complete_both = 0
    total_need_idx_date = 0

    for bid in range(1, 9):
        gap_path = BATCH_DIR / f"batch_{bid}_gaps.csv"
        out_path = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(gap_path)
        df["source"] = df["source"].astype("object")
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")

        m = df.merge(sa, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")
        fill_mask = m["eps_discrete"].isna() & m["eps_discrete_idr"].notna()
        m.loc[fill_mask, "eps_discrete"] = m.loc[fill_mask, "eps_discrete_idr"]
        m.loc[fill_mask, "source"] = m.loc[fill_mask, "sa_source"]
        m = m.drop(columns=["eps_discrete_idr", "sa_source"])

        # For lag-only rows that now have EPS but no announcement_date, assign quarter-end + 45d placeholder
        # ONLY for lag_only rows (never used for CAR, required non-null by load_quarterly_eps)
        lag_fill = (~m["in_universe"]) & m["eps_discrete"].notna() & m["announcement_date"].isna()
        if lag_fill.any():
            q_ends = [
                pd.Period(f"{int(y)}Q{int(q)}", freq="Q").end_time.normalize() + pd.Timedelta(days=45)
                for y, q in zip(m.loc[lag_fill, "fiscal_year"], m.loc[lag_fill, "fiscal_quarter"])
            ]
            m.loc[lag_fill, "announcement_date"] = [d.strftime("%Y-%m-%d") for d in q_ends]
            m.loc[lag_fill, "announcement_after_close"] = False
            m.loc[lag_fill, "source"] = m.loc[lag_fill, "source"].astype(str) + "|lag_date_placeholder"

        m.to_csv(out_path, index=False)

        n_eps = int(m["eps_discrete"].notna().sum())
        n_both = int((m["eps_discrete"].notna() & m["announcement_date"].notna()).sum())
        n_need_dt = int((m["in_universe"] & m["eps_discrete"].notna() & m["announcement_date"].isna()).sum())
        total_filled_eps += n_eps
        total_complete_both += n_both
        total_need_idx_date += n_need_dt
        print(f"  Batch {bid}: {n_eps}/{len(m)} have EPS | {n_both} complete (EPS+date) | {n_need_dt} in-univ still need IDX date")

    print(f"\nTOTAL across 8 batches:")
    print(f"  Gap rows with EPS filled from StockAnalysis: {total_filled_eps}/983")
    print(f"  Gap rows completely ready (EPS + date):      {total_complete_both}/983")
    print(f"  In-universe rows with EPS needing IDX date:  {total_need_idx_date}")


if __name__ == "__main__":
    main()
