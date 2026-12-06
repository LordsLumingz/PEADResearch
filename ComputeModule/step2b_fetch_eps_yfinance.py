"""Phase 2: Automated bulk pull of quarterly EPS and announcement dates from Yahoo Finance.

Uses yfinance (sanctioned public source per PIPELINE_GUIDE.md Section 4) to fetch:
1. Historical earnings announcement timestamps and discrete Reported EPS via
   Ticker.get_earnings_dates(limit=100) for all active non-financial LQ45 tickers.
2. USD/IDR exchange rates (IDR=X) to convert USD-denominated EPS to IDR so
   SUE = (EPS_t - EPS_{t-4}) / P_t has consistent currency units with IDR prices.

Outputs (non-destructive; never overwrites templates):
- LQ45 Constituent Crosstable List/eps_yfinance_raw.csv
- LQ45 Constituent Crosstable List/eps_baseline_yfinance.csv
- LQ45 Constituent Crosstable List/eps_gaps_report.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path
import time
import numpy as np
import pandas as pd
import yfinance as yf

from config import DAILY_PRICES_FILE, LQ45_DIR

MANIFEST_FILE = LQ45_DIR / "eps_target_manifest.csv"
RAW_OUT_FILE = LQ45_DIR / "eps_yfinance_raw.csv"
BASELINE_OUT_FILE = LQ45_DIR / "eps_baseline_yfinance.csv"
GAPS_OUT_FILE = LQ45_DIR / "eps_gaps_report.csv"


def is_after_idx_close(ts_wib: pd.Timestamp) -> bool:
    """Determine if a WIB timestamp is after IDX regular market close.

    IDX regular session close:
    - 2020-03-30 to 2023-03-31 (COVID-19 trading hours): 15:00 WIB
    - All other dates: 16:00 WIB
    """
    d = ts_wib.date()
    covid_start = pd.Timestamp("2020-03-30").date()
    covid_end = pd.Timestamp("2023-03-31").date()
    close_hour = 15 if (covid_start <= d <= covid_end) else 16
    return (ts_wib.hour > close_hour) or (ts_wib.hour == close_hour and ts_wib.minute > 0)


def build_candidate_quarters(start_year: int = 2012, end_year: int = 2026) -> list[dict]:
    """Build ordered candidate fiscal quarters with expected IDX filing windows."""
    candidates = []
    for y in range(start_year, end_year + 1):
        candidates.append(
            {
                "fiscal_year": y,
                "fiscal_quarter": 1,
                "expected": pd.Timestamp(f"{y}-04-30"),
                "win_start": pd.Timestamp(f"{y}-04-05"),
                "win_end": pd.Timestamp(f"{y}-07-15"),
            }
        )
        candidates.append(
            {
                "fiscal_year": y,
                "fiscal_quarter": 2,
                "expected": pd.Timestamp(f"{y}-07-31"),
                "win_start": pd.Timestamp(f"{y}-07-05"),
                "win_end": pd.Timestamp(f"{y}-10-15"),
            }
        )
        candidates.append(
            {
                "fiscal_year": y,
                "fiscal_quarter": 3,
                "expected": pd.Timestamp(f"{y}-10-31"),
                "win_start": pd.Timestamp(f"{y}-10-05"),
                "win_end": pd.Timestamp(f"{y + 1}-01-15"),
            }
        )
        candidates.append(
            {
                "fiscal_year": y,
                "fiscal_quarter": 4,
                "expected": pd.Timestamp(f"{y + 1}-03-25"),
                "win_start": pd.Timestamp(f"{y + 1}-01-10"),
                "win_end": pd.Timestamp(f"{y + 1}-06-20"),
            }
        )
    return candidates


def deduplicate_filings(df: pd.DataFrame, min_gap_days: int = 10) -> pd.DataFrame:
    """Collapse duplicate yfinance earnings_dates within min_gap_days, keeping non-null EPS."""
    if df.empty:
        return df
    df = df.sort_values("ts_wib").reset_index(drop=True)
    kept = []
    i = 0
    while i < len(df):
        cluster = [df.iloc[i]]
        j = i + 1
        while j < len(df) and (df.iloc[j]["ts_wib"] - cluster[0]["ts_wib"]).days <= min_gap_days:
            cluster.append(df.iloc[j])
            j += 1
        cdf = pd.DataFrame(cluster)
        with_eps = cdf[cdf["reported_eps"].notna()]
        chosen = with_eps.iloc[0] if not with_eps.empty else cdf.iloc[0]
        kept.append(chosen)
        i = j
    return pd.DataFrame(kept).reset_index(drop=True)


def align_filings_to_quarters(filings_df: pd.DataFrame) -> pd.DataFrame:
    """Monotonic minimum-cost DP matching chronological filings to (fiscal_year, fiscal_quarter).

    Enforces strict chronological order so an April/May Q4(Y-1) filing followed by
    an April/May Q1(Y) filing always map to Q4(Y-1) and Q1(Y) respectively.
    """
    if filings_df.empty:
        return pd.DataFrame()

    cands = build_candidate_quarters(2012, 2026)
    f_rows = filings_df.sort_values("ts_wib").reset_index(drop=True)
    n = len(f_rows)
    m = len(cands)

    # DP[i][j] = (max_matched, min_cost) using first i filings and first j candidate quarters
    INF = 1e12
    # Use maximize (matched * 10000 - abs_day_diff)
    dp = np.full((n + 1, m + 1), -INF, dtype=float)
    choice = np.zeros((n + 1, m + 1), dtype=np.int8)  # 0=skip filing, 1=skip cand, 2=match
    dp[0, :] = 0.0
    dp[:, 0] = 0.0

    f_dates = [pd.Timestamp(d.date()) for d in f_rows["ts_wib"]]

    for i in range(1, n + 1):
        fd = f_dates[i - 1]
        for j in range(1, m + 1):
            # Option 0: skip filing i-1
            best_val = dp[i - 1, j]
            best_ch = 0
            # Option 1: skip candidate j-1
            if dp[i, j - 1] > best_val:
                best_val = dp[i, j - 1]
                best_ch = 1
            # Option 2: match filing i-1 to candidate j-1 if within valid window
            c = cands[j - 1]
            if c["win_start"] <= fd <= c["win_end"]:
                day_diff = abs((fd - c["expected"]).days)
                # Prefer matching rows that actually have Reported EPS
                eps_bonus = 500.0 if pd.notna(f_rows.iloc[i - 1]["reported_eps"]) else 0.0
                val = dp[i - 1, j - 1] + 10000.0 + eps_bonus - float(day_diff)
                if val > best_val:
                    best_val = val
                    best_ch = 2
            dp[i, j] = best_val
            choice[i, j] = best_ch

    # Backtrack
    matched_rows = []
    i, j = n, m
    while i > 0 and j > 0:
        ch = choice[i, j]
        if ch == 2:
            row = f_rows.iloc[i - 1].to_dict()
            c = cands[j - 1]
            row["fiscal_year"] = c["fiscal_year"]
            row["fiscal_quarter"] = c["fiscal_quarter"]
            row["day_diff_from_expected"] = (f_dates[i - 1] - c["expected"]).days
            matched_rows.append(row)
            i -= 1
            j -= 1
        elif ch == 0:
            i -= 1
        else:
            j -= 1

    if not matched_rows:
        return pd.DataFrame()
    out = pd.DataFrame(matched_rows).sort_values(["fiscal_year", "fiscal_quarter"]).reset_index(drop=True)
    return out


def fetch_usdidr_quarter_end(start: str = "2013-01-01", end: str = "2026-12-06") -> pd.Series:
    """Download daily USD/IDR close rates via yfinance (IDR=X) and return Series indexed by date."""
    fx = yf.download("IDR=X", start=start, end=end, auto_adjust=True, progress=False)
    if fx is None or fx.empty:
        return pd.Series(dtype=float)
    if isinstance(fx.columns, pd.MultiIndex):
        close = fx["Close"].iloc[:, 0]
    else:
        close = fx["Close"]
    close = close.dropna()
    close.index = pd.to_datetime(close.index).tz_localize(None)
    return close.sort_index()


def get_fx_for_quarter(fx_series: pd.Series, year: int, quarter: int) -> float:
    """Lookup last available USD/IDR rate on or before quarter-end."""
    if fx_series.empty:
        return np.nan
    q_end = pd.Period(f"{year}Q{quarter}", freq="Q").end_time.normalize()
    sub = fx_series[fx_series.index <= q_end]
    if sub.empty:
        return float(fx_series.iloc[0])
    return float(sub.iloc[-1])


def fetch_all_tickers(manifest: pd.DataFrame, limit: int = 100, sleep_sec: float = 0.2) -> tuple[pd.DataFrame, pd.DataFrame]:
    tickers = sorted(manifest["ticker"].unique())
    print(f"Fetching USD/IDR FX rates (IDR=X)...")
    fx_series = fetch_usdidr_quarter_end()
    print(f"  USD/IDR rows: {len(fx_series)}")

    # Load median price per ticker for USD-EPS sanity check
    median_prices: dict[str, float] = {}
    if DAILY_PRICES_FILE.exists():
        px = pd.read_csv(DAILY_PRICES_FILE)
        median_prices = px.groupby("ticker")["adj_close"].median().to_dict()

    raw_records = []
    aligned_records = []

    for idx, ticker in enumerate(tickers, 1):
        sym = f"{ticker}.JK"
        fin_ccy = "UNKNOWN"
        ed = None
        try:
            tk = yf.Ticker(sym)
            try:
                info = tk.fast_info
                fin_ccy = (tk.info or {}).get("financialCurrency", "IDR") or "IDR"
            except Exception:
                fin_ccy = "IDR"
            ed = tk.get_earnings_dates(limit=limit)
        except Exception as exc:
            print(f"[{idx:02d}/{len(tickers)}] {ticker}: ERROR {exc}")
            time.sleep(sleep_sec)
            continue

        if ed is None or ed.empty:
            print(f"[{idx:02d}/{len(tickers)}] {ticker}: EMPTY earnings_dates (ccy={fin_ccy})")
            time.sleep(sleep_sec)
            continue

        ed = ed.copy()
        ed_wib = ed.index.tz_convert("Asia/Jakarta")
        tmp = pd.DataFrame(
            {
                "ticker": ticker,
                "ts_wib": ed_wib,
                "announcement_date": ed_wib.strftime("%Y-%m-%d"),
                "announcement_time_wib": ed_wib.strftime("%H:%M:%S"),
                "announcement_after_close": [is_after_idx_close(t) for t in ed_wib],
                "eps_estimate": pd.to_numeric(ed.get("EPS Estimate"), errors="coerce").values,
                "reported_eps": pd.to_numeric(ed.get("Reported EPS"), errors="coerce").values,
                "financial_currency": fin_ccy,
            }
        )
        # Keep only historical/study-relevant dates up to 2026-06-30
        tmp = tmp[tmp["ts_wib"] <= pd.Timestamp("2026-06-30", tz="Asia/Jakarta")].copy()
        raw_records.append(tmp)

        dedup = deduplicate_filings(tmp)
        aligned = align_filings_to_quarters(dedup)
        if aligned.empty:
            print(f"[{idx:02d}/{len(tickers)}] {ticker}: 0 aligned rows (ccy={fin_ccy})")
            time.sleep(sleep_sec)
            continue

        # Detect if Reported EPS is in USD (when financialCurrency == USD and raw EPS scale << IDR price)
        valid_eps = aligned["reported_eps"].dropna()
        med_eps = float(valid_eps.abs().median()) if not valid_eps.empty else np.nan
        med_px = median_prices.get(ticker, np.nan)
        convert_usd = False
        if fin_ccy.upper() == "USD" and pd.notna(med_eps) and med_eps < 2.0:
            convert_usd = True

        aligned["usd_converted"] = convert_usd
        if convert_usd:
            fx_vals = [
                get_fx_for_quarter(fx_series, int(y), int(q))
                for y, q in zip(aligned["fiscal_year"], aligned["fiscal_quarter"])
            ]
            aligned["fx_usdidr"] = fx_vals
            aligned["eps_discrete_idr"] = aligned["reported_eps"] * aligned["fx_usdidr"]
        else:
            aligned["fx_usdidr"] = 1.0
            aligned["eps_discrete_idr"] = aligned["reported_eps"]

        n_valid = int(aligned["eps_discrete_idr"].notna().sum())
        print(
            f"[{idx:02d}/{len(tickers)}] {ticker}: raw={len(tmp)}, aligned={len(aligned)}, "
            f"with_eps={n_valid}, ccy={fin_ccy}, usd_conv={convert_usd}, med_eps={med_eps:.4g}"
            if pd.notna(med_eps)
            else f"[{idx:02d}/{len(tickers)}] {ticker}: raw={len(tmp)}, aligned={len(aligned)}, with_eps=0, ccy={fin_ccy}"
        )
        aligned_records.append(aligned)
        time.sleep(sleep_sec)

    raw_df = pd.concat(raw_records, ignore_index=True) if raw_records else pd.DataFrame()
    aligned_df = pd.concat(aligned_records, ignore_index=True) if aligned_records else pd.DataFrame()
    return raw_df, aligned_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch baseline quarterly EPS from Yahoo Finance.")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_FILE)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--sleep", type=float, default=0.15)
    args = parser.parse_args()

    manifest = pd.read_csv(args.manifest)
    raw_df, aligned_df = fetch_all_tickers(manifest, limit=args.limit, sleep_sec=args.sleep)

    if not raw_df.empty:
        raw_df.to_csv(RAW_OUT_FILE, index=False)
        print(f"\nSaved raw audit: {RAW_OUT_FILE} ({len(raw_df)} rows)")

    # Keep only rows with non-null eps_discrete_idr and valid announcement_date
    valid_aligned = aligned_df[aligned_df["eps_discrete_idr"].notna()].copy()

    baseline = pd.DataFrame(
        {
            "ticker": valid_aligned["ticker"],
            "fiscal_year": valid_aligned["fiscal_year"].astype(int),
            "fiscal_quarter": valid_aligned["fiscal_quarter"].astype(int),
            "eps_ytd": np.nan,
            "eps_discrete": valid_aligned["eps_discrete_idr"].round(4),
            "announcement_date": valid_aligned["announcement_date"],
            "announcement_after_close": valid_aligned["announcement_after_close"].astype(bool),
            "adj_factor": 1.0,
            "financial_currency": valid_aligned["financial_currency"],
            "usd_converted": valid_aligned["usd_converted"],
            "fx_usdidr": valid_aligned["fx_usdidr"].round(2),
            "raw_reported_eps": valid_aligned["reported_eps"],
            "source": "yfinance_earnings_dates",
        }
    ).sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    baseline.to_csv(BASELINE_OUT_FILE, index=False)
    print(f"Saved baseline: {BASELINE_OUT_FILE} ({len(baseline)} rows)")

    # Compute exact gaps against target manifest
    got_keys = set(zip(baseline["ticker"], baseline["fiscal_year"], baseline["fiscal_quarter"]))
    manifest["has_yfinance_eps"] = [
        (t, y, q) in got_keys
        for t, y, q in zip(manifest["ticker"], manifest["fiscal_year"], manifest["fiscal_quarter"])
    ]
    gaps = manifest[~manifest["has_yfinance_eps"]].copy()
    gaps.to_csv(GAPS_OUT_FILE, index=False)

    total = len(manifest)
    filled = int(manifest["has_yfinance_eps"].sum())
    in_u = manifest[manifest["in_universe"]]
    in_u_filled = int(in_u["has_yfinance_eps"].sum())

    print("\n=== PHASE 2 COVERAGE SUMMARY ===")
    print(f"All manifest rows (2014-2025): {filled}/{total} ({100.0 * filled / total:.2f}%)")
    print(f"In-universe rows (2016-2025):  {in_u_filled}/{len(in_u)} ({100.0 * in_u_filled / len(in_u):.2f}%)")
    print(f"Remaining gaps:                {len(gaps)} rows across {gaps['ticker'].nunique()} tickers")
    print(f"Saved gaps report: {GAPS_OUT_FILE}")

    gap_by_ticker = (
        gaps.groupby(["batch_id", "ticker"])
        .agg(
            missing_total=("quarter_id", "count"),
            missing_in_univ=("in_universe", "sum"),
            min_q=("quarter_id", "min"),
            max_q=("quarter_id", "max"),
        )
        .reset_index()
        .sort_values(["missing_total", "ticker"], ascending=[False, True])
    )
    print("\nTop 25 tickers with gaps:")
    print(gap_by_ticker.head(25).to_string(index=False))


if __name__ == "__main__":
    main()
