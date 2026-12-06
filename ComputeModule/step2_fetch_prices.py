"""Step 2: Download daily adjusted prices, IHSG, and LQ45 index via yfinance.

Saves standardized CSV files into `JKSE DATA/`:
- daily_prices.csv (date, ticker, adj_close)
- ihsg_daily.csv (date, adj_close)
- lq45_index_daily.csv (date, adj_close)
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

from config import (
    DAILY_PRICES_FILE,
    IDX_SUFFIX,
    IHSG_DAILY_FILE,
    IHSG_TICKER,
    LQ45_CONSTITUENTS_FILE,
    LQ45_INDEX_DAILY_FILE,
    LQ45_INDEX_TICKER,
)
from step1_universe import load_lq45_constituents


def _download_single_series(yf_ticker: str, start: str, end: str) -> pd.DataFrame:
    import yfinance as yf

    hist = yf.download(
        yf_ticker,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
    )
    if hist.empty:
        return pd.DataFrame(columns=["date", "adj_close"])

    if isinstance(hist.columns, pd.MultiIndex):
        close = hist["Close"].iloc[:, 0]
    else:
        close = hist["Close"]

    out = pd.DataFrame(
        {
            "date": pd.to_datetime(close.index).tz_localize(None),
            "adj_close": close.values,
        }
    ).dropna()
    return out


def fetch_all_market_data(
    tickers: list[str],
    start: str = "2015-01-01",
    end: str = "2026-09-01",
    prices_out: Path = DAILY_PRICES_FILE,
    ihsg_out: Path = IHSG_DAILY_FILE,
    lq45_out: Path = LQ45_INDEX_DAILY_FILE,
) -> dict[str, int]:
    """Download daily adjusted close for all tickers + IHSG + LQ45 index."""
    prices_out.parent.mkdir(parents=True, exist_ok=True)

    stock_frames = []
    failed = []
    for t in sorted(set(tickers)):
        yf_sym = t if t.endswith(IDX_SUFFIX) else f"{t}{IDX_SUFFIX}"
        df = _download_single_series(yf_sym, start=start, end=end)
        if df.empty:
            failed.append(t)
            continue
        df["ticker"] = t.replace(IDX_SUFFIX, "")
        stock_frames.append(df[["date", "ticker", "adj_close"]])

    if tickers:
        if stock_frames:
            all_prices = pd.concat(stock_frames, ignore_index=True)
            all_prices.sort_values(["ticker", "date"], inplace=True)
            all_prices.to_csv(prices_out, index=False)
        else:
            all_prices = pd.DataFrame(columns=["date", "ticker", "adj_close"])
            all_prices.to_csv(prices_out, index=False)

    ihsg = _download_single_series(IHSG_TICKER, start=start, end=end)
    ihsg.to_csv(ihsg_out, index=False)

    lq45_idx = _download_single_series(LQ45_INDEX_TICKER, start=start, end=end)
    lq45_idx.to_csv(lq45_out, index=False)

    return {
        "tickers_requested": len(set(tickers)),
        "tickers_downloaded": len(stock_frames),
        "tickers_failed": len(failed),
        "ihsg_rows": len(ihsg),
        "lq45_index_rows": len(lq45_idx),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Download IDX daily prices & indices.")
    parser.add_argument("--start", default="2015-01-01", help="Start date YYYY-MM-DD")
    parser.add_argument("--end", default="2026-09-01", help="End date YYYY-MM-DD")
    parser.add_argument(
        "--indices-only",
        action="store_true",
        help="Download only IHSG (^JKSE) and LQ45 (^JKLQ45) indices without needing lq45_constituents.csv.",
    )
    args = parser.parse_args()

    if args.indices_only:
        non_fin_tickers: list[str] = []
    else:
        const_df = load_lq45_constituents(LQ45_CONSTITUENTS_FILE)
        non_fin_tickers = const_df.loc[~const_df["is_financial"], "ticker"].unique().tolist()

    summary = fetch_all_market_data(non_fin_tickers, start=args.start, end=args.end)
    print("Download summary:", summary)


if __name__ == "__main__":
    main()
