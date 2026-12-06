"""Ingest official IDX 2022-2025 submission timestamps into batches/batch_1..8_filled.csv.

Applies official IDX regular market close regimes (15:00 WIB during 2020-03-30..2023-03-31,
16:00 WIB otherwise) to set announcement_after_close, and skips any restated filing whose
upload date is > 220 days after quarter-end (e.g., MDKA 2022 Q1 restated in Jan 2025).
"""

from __future__ import annotations

import pandas as pd

from config import LQ45_DIR
from step2b_fetch_eps_yfinance import is_after_idx_close

BATCH_DIR = LQ45_DIR / "batches"


def main() -> None:
    frames = [pd.read_csv(BATCH_DIR / f"idx_dates_{y}.csv") for y in (2022, 2023, 2024, 2025)]
    idx = pd.concat(frames, ignore_index=True)
    idx = idx[idx["announcement_date"].notna() & (idx["announcement_date"] != "MISSING")].copy()
    idx["fiscal_year"] = idx["fiscal_year"].astype(int)
    idx["fiscal_quarter"] = idx["fiscal_quarter"].astype(str).str.replace("Q", "", regex=False).astype(int)

    # Compute WIB timestamp & after-close flag
    ts_list = [
        pd.Timestamp(f"{d} {t}:00", tz="Asia/Jakarta")
        for d, t in zip(idx["announcement_date"], idx["announcement_time_wib"])
    ]
    idx["idx_after_close"] = [is_after_idx_close(ts) for ts in ts_list]

    # Filter out restated filings (>220 days after quarter-end) so Day 0 is not contaminated
    q_ends = [
        pd.Period(f"{y}Q{q}", freq="Q").end_time.normalize()
        for y, q in zip(idx["fiscal_year"], idx["fiscal_quarter"])
    ]
    lag_days = [(pd.Timestamp(d) - qe).days for d, qe in zip(idx["announcement_date"], q_ends)]
    idx["lag_days"] = lag_days
    restated = idx[idx["lag_days"] > 220]
    if not restated.empty:
        print("Skipping restated IDX filings (>220 days after quarter-end):")
        print(restated[["ticker", "fiscal_year", "fiscal_quarter", "announcement_date", "lag_days"]].to_string(index=False))
    idx = idx[idx["lag_days"] <= 220].copy()
    idx = idx.rename(columns={"announcement_date": "idx_date"})
    idx_lookup = idx[["ticker", "fiscal_year", "fiscal_quarter", "idx_date", "idx_after_close"]].drop_duplicates(
        subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="first"
    )

    total_added = 0
    total_complete = 0
    for bid in range(1, 9):
        p = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(p)
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")
        df["source"] = df["source"].astype("object")

        m = df.merge(idx_lookup, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")
        fill_mask = m["announcement_date"].isna() & m["idx_date"].notna()
        m.loc[fill_mask, "announcement_date"] = m.loc[fill_mask, "idx_date"]
        m.loc[fill_mask, "announcement_after_close"] = m.loc[fill_mask, "idx_after_close"]
        m.loc[fill_mask, "source"] = m.loc[fill_mask, "source"].fillna("").astype(str) + "|idx_official_date"
        m = m.drop(columns=["idx_date", "idx_after_close"])
        m.to_csv(p, index=False)

        n_add = int(fill_mask.sum())
        n_comp = int((m["eps_discrete"].notna() & m["announcement_date"].notna()).sum())
        total_added += n_add
        total_complete += n_comp
        print(f"  Batch {bid}: +{n_add} official IDX dates -> {n_comp}/{len(m)} gap rows complete")

    print(f"\nTOTAL: +{total_added} official IDX dates ingested | {total_complete}/983 gap rows now complete (EPS + date)")


if __name__ == "__main__":
    main()
