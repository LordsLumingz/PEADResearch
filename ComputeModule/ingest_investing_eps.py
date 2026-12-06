"""Ingest Investing.com 2014-2024 historical EPS and release dates (inv_batch_1..6.csv)
into batches/batch_1..8_filled.csv for remaining missing manifest rows.

Priority rules:
- Never overwrites existing EPS from yfinance or stockanalysis.com.
- Never overwrites existing announcement_date from yfinance or official idx.co.id.
- Fills missing EPS (with USD->IDR FX conversion and pre-split normalization to match
  post-split daily_prices.csv) and missing announcement_date (when within [-5, +220]d
  of quarter-end; lag-only rows use quarter_end + 45d if date is anomalous/pre-IPO).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import LQ45_DIR
from step2b_fetch_eps_yfinance import fetch_usdidr_quarter_end, get_fx_for_quarter

BATCH_DIR = LQ45_DIR / "batches"

USD_TICKERS = {
    "AADI", "ADMR", "ADRO", "AMMN", "BRPT", "BUMI", "DSSA", "ESSA",
    "HRUM", "INCO", "INDY", "INKP", "ITMG", "MBMA", "MDKA", "MEDC",
    "PGAS", "PGEO", "TKIM", "TPIA",
}

# Verified major stock splits (from yfinance splits) where Investing.com historical EPS
# prior to the split date is unadjusted (as-originally-reported).
UNADJUSTED_SPLITS: dict[str, list[tuple[str, float]]] = {
    "AKRA": [("2022-01-12", 5.0)],
    "BRPT": [("2017-07-12", 2.0), ("2019-08-06", 5.0)],
    "EMTK": [("2021-01-11", 10.0)],
    "ERAA": [("2021-03-31", 5.0)],
    "HMSP": [("2016-06-14", 25.0)],
    "HRUM": [("2022-06-02", 5.0)],
    "SCMA": [("2021-10-29", 5.0)],
    "SILO": [("2022-04-08", 8.0)],
    "TPIA": [("2017-11-21", 5.0), ("2022-08-23", 4.0)],
}


def parse_period_end(pe: str) -> tuple[int, int] | None:
    s = str(pe).strip()
    if "/" not in s:
        return None
    mm_str, yy_str = s.split("/", 1)
    try:
        mm = int(mm_str)
        yy = int(yy_str)
    except ValueError:
        return None
    month_to_q = {3: 1, 6: 2, 9: 3, 12: 4}
    if mm not in month_to_q:
        return None
    return yy, month_to_q[mm]


def split_divisor(ticker: str, fiscal_year: int, fiscal_quarter: int) -> float:
    """Cumulative split factor for splits occurring AFTER the fiscal quarter end."""
    splits = UNADJUSTED_SPLITS.get(ticker, [])
    if not splits:
        return 1.0
    q_end = pd.Period(f"{fiscal_year}Q{fiscal_quarter}", freq="Q").end_time.normalize()
    div = 1.0
    for dt_str, factor in splits:
        # Investing.com adjusts the quarter whose filing is post-split; quarters ending
        # strictly before split_date - 45 days are pre-split on Investing.com
        if q_end < (pd.Timestamp(dt_str) - pd.Timedelta(days=45)):
            div *= factor
    return div


def build_investing_lookup() -> pd.DataFrame:
    fx_series = fetch_usdidr_quarter_end()
    frames = [pd.read_csv(BATCH_DIR / f"inv_batch_{i}.csv") for i in range(1, 7)]
    inv = pd.concat(frames, ignore_index=True)

    parsed = inv["period_end"].map(parse_period_end)
    inv = inv[parsed.notna()].copy()
    parsed = parsed[parsed.notna()]
    inv["fiscal_year"] = [p[0] for p in parsed]
    inv["fiscal_quarter"] = [p[1] for p in parsed]
    inv["eps_raw"] = pd.to_numeric(inv["eps_actual"], errors="coerce")

    eps_idr_list = []
    unit_tag_list = []
    for row in inv.itertuples(index=False):
        val = row.eps_raw
        if pd.isna(val):
            eps_idr_list.append(np.nan)
            unit_tag_list.append("missing")
            continue
        t = row.ticker
        if t in USD_TICKERS:
            if abs(val) == 0.0:
                # Skip rounded 0.000 USD values
                eps_idr_list.append(np.nan)
                unit_tag_list.append("usd_zero_skip")
                continue
            elif abs(val) < 0.5:
                fx = get_fx_for_quarter(fx_series, int(row.fiscal_year), int(row.fiscal_quarter))
                adj_val = val * fx
                tag = "investing_usd_fx"
            else:
                adj_val = val
                tag = "investing_idr_scale"
        else:
            adj_val = val
            tag = "investing_idr"

        div = split_divisor(t, int(row.fiscal_year), int(row.fiscal_quarter))
        if div > 1.0:
            adj_val = adj_val / div
            tag += f"_splitdiv{int(div)}"

        eps_idr_list.append(round(adj_val, 4))
        unit_tag_list.append(tag)

    inv["inv_eps_idr"] = eps_idr_list
    inv["inv_source"] = unit_tag_list

    # Validate release_date plausibility
    inv["rel_dt"] = pd.to_datetime(inv["release_date"], errors="coerce")
    q_ends = pd.to_datetime(
        [
            pd.Period(f"{int(y)}Q{int(q)}", freq="Q").end_time.normalize()
            for y, q in zip(inv["fiscal_year"], inv["fiscal_quarter"])
        ]
    )
    lag_days = (inv["rel_dt"] - q_ends).dt.days
    plausible = inv["rel_dt"].notna() & (lag_days >= -5) & (lag_days <= 220)
    inv["inv_date"] = np.where(plausible, inv["rel_dt"].dt.strftime("%Y-%m-%d"), np.nan)

    # Deduplicate keeping rows with valid EPS first
    inv["has_eps"] = inv["inv_eps_idr"].notna().astype(int)
    inv = inv.sort_values(["ticker", "fiscal_year", "fiscal_quarter", "has_eps"], ascending=[True, True, True, False])
    inv = inv.drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="first")
    return inv[["ticker", "fiscal_year", "fiscal_quarter", "inv_eps_idr", "inv_date", "inv_source"]].reset_index(drop=True)


def main() -> None:
    inv = build_investing_lookup()
    inv.to_csv(BATCH_DIR / "investing_2014_2024_normalized.csv", index=False)
    print(f"Normalized Investing.com lookup: {len(inv)} rows ({int(inv['inv_eps_idr'].notna().sum())} with EPS, {int(inv['inv_date'].notna().sum())} with plausible date)")

    tot_eps_added = 0
    tot_date_added = 0
    tot_complete = 0

    for bid in range(1, 9):
        p = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(p)
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")
        df["source"] = df["source"].astype("object")

        m = df.merge(inv, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")

        eps_mask = m["eps_discrete"].isna() & m["inv_eps_idr"].notna()
        m.loc[eps_mask, "eps_discrete"] = m.loc[eps_mask, "inv_eps_idr"]
        m.loc[eps_mask, "source"] = m.loc[eps_mask, "inv_source"]

        dt_mask = m["announcement_date"].isna() & m["inv_date"].notna() & m["eps_discrete"].notna()
        m.loc[dt_mask, "announcement_date"] = m.loc[dt_mask, "inv_date"]
        m.loc[dt_mask, "announcement_after_close"] = False
        m.loc[dt_mask, "source"] = m.loc[dt_mask, "source"].fillna("").astype(str) + "|investing_date"

        # For lag-only rows that have EPS but no plausible date (e.g. pre-IPO BUKA 2020), set +45d placeholder
        lag_mask = (~m["in_universe"]) & m["eps_discrete"].notna() & m["announcement_date"].isna()
        if lag_mask.any():
            q_ends = [
                pd.Period(f"{int(y)}Q{int(q)}", freq="Q").end_time.normalize() + pd.Timedelta(days=45)
                for y, q in zip(m.loc[lag_mask, "fiscal_year"], m.loc[lag_mask, "fiscal_quarter"])
            ]
            m.loc[lag_mask, "announcement_date"] = [d.strftime("%Y-%m-%d") for d in q_ends]
            m.loc[lag_mask, "announcement_after_close"] = False
            m.loc[lag_mask, "source"] = m.loc[lag_mask, "source"].fillna("").astype(str) + "|lag_date_placeholder"

        m = m.drop(columns=["inv_eps_idr", "inv_date", "inv_source"])
        m.to_csv(p, index=False)

        n_eps = int(eps_mask.sum())
        n_dt = int(dt_mask.sum())
        n_comp = int((m["eps_discrete"].notna() & m["announcement_date"].notna()).sum())
        tot_eps_added += n_eps
        tot_date_added += n_dt
        tot_complete += n_comp
        print(f"  Batch {bid}: +{n_eps} EPS, +{n_dt} dates -> {n_comp}/{len(m)} gap rows complete")

    print(f"\nTOTAL Investing.com backfill: +{tot_eps_added} EPS, +{tot_date_added} dates | {tot_complete}/983 gap rows now complete")


if __name__ == "__main__":
    main()
