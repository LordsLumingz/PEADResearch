"""Step 4: Align Day 0 and compute daily AR and event-window CARs.

Implements:
- Table 3.5 / 3.6: Day 0 = first IDX publication trading day (after-hours -> next trading day).
- Eq. (3): R_{i,d} = (P_{i,d} - P_{i,d-1}) / P_{i,d-1}; AR_{i,d} = R_{i,d} - R_{benchmark,d}.
- Eq. (4): CAR_i(a,b) = sum_{d=a..b} AR_{i,d} for (-1,+1), (+2,+31), (+2,+61).
- Table 3.4 Step 4: Drop firm-quarters without complete trading data for CAR(-1,+61).
- Section 3.2.3 / 3.5.1d: Winsorize CARs at 1st and 99th percentiles.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from config import (
    DAILY_PRICES_FILE,
    IHSG_DAILY_FILE,
    LQ45_INDEX_DAILY_FILE,
    WINDOWS,
)
from step3_build_sue import winsorize_series


def load_daily_prices(path: Path = DAILY_PRICES_FILE) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing daily prices file: {path}")
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df["ticker"] = df["ticker"].astype(str).str.strip().str.upper().str.replace(".JK", "", regex=False)
    df["adj_close"] = pd.to_numeric(df["adj_close"], errors="coerce")
    return df.dropna(subset=["date", "ticker", "adj_close"]).sort_values(["ticker", "date"])


def load_index_daily(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing index daily file: {path}")
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df["adj_close"] = pd.to_numeric(df["adj_close"], errors="coerce")
    return df.dropna(subset=["date", "adj_close"]).sort_values("date").drop_duplicates(subset=["date"])


def _compute_returns(prices_df: pd.DataFrame, bench_df: pd.DataFrame, bench_col: str) -> pd.DataFrame:
    px = prices_df.sort_values(["ticker", "date"]).copy()
    px["ret"] = px.groupby("ticker")["adj_close"].pct_change()

    b = bench_df.sort_values("date").copy()
    b[bench_col] = b["adj_close"].pct_change()

    merged = px.merge(b[["date", bench_col]], on="date", how="inner")
    merged[f"ar_{bench_col}"] = merged["ret"] - merged[bench_col]
    return merged


def _resolve_day0_position(
    trading_dates: np.ndarray,
    ann_date: pd.Timestamp,
    after_close: bool,
) -> int | None:
    """Find index of Day 0 in a sorted numpy datetime64 array of trading dates."""
    target = np.datetime64(ann_date.normalize())
    idx = int(np.searchsorted(trading_dates, target, side="left"))
    if idx >= len(trading_dates):
        return None
    if after_close and trading_dates[idx] == target:
        idx += 1
        if idx >= len(trading_dates):
            return None
    return idx


def build_car_dataset(
    sue_df: pd.DataFrame,
    prices_df: pd.DataFrame,
    ihsg_df: pd.DataFrame,
    lq45_idx_df: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Compute CAR(-1,+1), CAR(+2,+31), CAR(+2,+61) and event-time AR paths.

    Returns:
        analysis_df: Final firm-quarter dataset with winsorized CAR columns.
        event_path_df: Event-time (-1..+61) average CAR path per quintile for plotting.
        counts: Sample selection count for Table 3.4 Step 4.
    """
    ar_ihsg = _compute_returns(prices_df, ihsg_df, "ihsg")
    if lq45_idx_df is not None and not lq45_idx_df.empty:
        ar_lq45 = _compute_returns(prices_df, lq45_idx_df, "lq45")
        ar_all = ar_ihsg.merge(
            ar_lq45[["ticker", "date", "ar_lq45"]],
            on=["ticker", "date"],
            how="left",
        )
    else:
        ar_all = ar_ihsg.copy()
        ar_all["ar_lq45"] = np.nan

    # Pre-index per ticker for fast window slicing
    ticker_panels: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    for ticker, grp in ar_all.groupby("ticker", sort=False):
        g = grp.sort_values("date")
        ticker_panels[ticker] = (
            g["date"].values,
            g["ar_ihsg"].values,
            g["ar_lq45"].values,
        )

    records = []
    path_records = []
    n_before_step4 = len(sue_df)

    for row_idx, row in sue_df.iterrows():
        ticker = row["ticker"]
        if ticker not in ticker_panels:
            continue
        dates, ar_i, ar_l = ticker_panels[ticker]
        day0_pos = _resolve_day0_position(
            dates, row["announcement_date"], bool(row["announcement_after_close"])
        )
        if day0_pos is None:
            continue

        start_pos = day0_pos - 1
        end_pos = day0_pos + 61
        if start_pos < 0 or end_pos >= len(dates):
            continue

        window_ihsg = ar_i[start_pos : end_pos + 1]
        if np.isnan(window_ihsg).any():
            continue

        window_lq45 = ar_l[start_pos : end_pos + 1]
        has_lq45 = not np.isnan(window_lq45).any()

        rec = row.to_dict()
        rec["day0_date"] = pd.Timestamp(dates[day0_pos])
        for name, (a, b) in WINDOWS.items():
            # Index 0 corresponds to day -1, so day d is at index d + 1
            sl = slice(a + 1, b + 2)
            rec[f"{name}_ihsg_raw"] = float(np.sum(window_ihsg[sl]))
            rec[f"{name}_lq45_raw"] = float(np.sum(window_lq45[sl])) if has_lq45 else np.nan
        records.append(rec)

        if pd.notna(row["suer"]):
            cum_path = np.cumsum(window_ihsg)
            for rel_day, cum_val in zip(range(-1, 62), cum_path):
                path_records.append(
                    {
                        "suer": int(row["suer"]),
                        "rel_day": rel_day,
                        "cum_ar": float(cum_val),
                    }
                )

    analysis_df = pd.DataFrame(records)
    n_dropped_step4 = n_before_step4 - len(analysis_df)

    if not analysis_df.empty:
        for name in WINDOWS:
            analysis_df[f"{name}_ihsg"] = winsorize_series(analysis_df[f"{name}_ihsg_raw"])
            if analysis_df[f"{name}_lq45_raw"].notna().any():
                analysis_df[f"{name}_lq45"] = winsorize_series(analysis_df[f"{name}_lq45_raw"])
            else:
                analysis_df[f"{name}_lq45"] = np.nan

    if path_records:
        path_df = (
            pd.DataFrame(path_records)
            .groupby(["suer", "rel_day"], as_index=False)["cum_ar"]
            .mean()
        )
    else:
        path_df = pd.DataFrame(columns=["suer", "rel_day", "cum_ar"])

    counts = {
        "step4_less_no_car_data": int(n_dropped_step4),
        "final_sample": int(len(analysis_df)),
    }
    return analysis_df, path_df, counts
