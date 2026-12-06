"""Step 3: Derive discrete quarterly EPS, compute SUE, and assign SUER ranks.

Implements:
- Eq. (1): Discrete quarterly EPS from year-to-date interim statements.
- Section 3.5.1b: Reconciliation check that derived quarterly EPS sums to annual EPS.
- Section 3.3 Step 3c: 8 consecutive quarters requirement (Table 3.4 Step 3).
- Eq. (2): SUE_{i,t} = (EPS_{i,t} - EPS_{i,t-4}) / P_{i,t}.
- Section 3.2.3 / 3.5.1d: 1%/99% winsorization and quarterly quintile/tercile ranks.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from config import (
    N_QUINTILES,
    N_TERCILES,
    QUARTERLY_EPS_FILE,
    WINSOR_LOWER,
    WINSOR_UPPER,
)


def winsorize_series(
    s: pd.Series,
    lower: float = WINSOR_LOWER,
    upper: float = WINSOR_UPPER,
) -> pd.Series:
    valid = s.dropna()
    if valid.empty:
        return s.copy()
    lo = valid.quantile(lower)
    hi = valid.quantile(upper)
    return s.clip(lower=lo, upper=hi)


def load_quarterly_eps(path: Path = QUARTERLY_EPS_FILE) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(
            f"Missing quarterly EPS file: {path}. "
            "Populate it using quarterly_eps_template.csv."
        )
    df = pd.read_csv(path)
    required = {"ticker", "fiscal_year", "fiscal_quarter", "announcement_date"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Quarterly EPS file missing columns: {sorted(missing)}")

    df = df.copy()
    df["ticker"] = df["ticker"].astype(str).str.strip().str.upper().str.replace(".JK", "", regex=False)
    df["fiscal_year"] = df["fiscal_year"].astype(int)
    df["fiscal_quarter"] = df["fiscal_quarter"].astype(int)
    df["announcement_date"] = pd.to_datetime(df["announcement_date"])

    if "announcement_after_close" not in df.columns:
        df["announcement_after_close"] = False
    else:
        df["announcement_after_close"] = (
            df["announcement_after_close"]
            .astype(str)
            .str.strip()
            .str.lower()
            .isin({"1", "true", "yes", "y"})
        )

    if "adj_factor" not in df.columns:
        df["adj_factor"] = 1.0
    else:
        df["adj_factor"] = pd.to_numeric(df["adj_factor"], errors="coerce").fillna(1.0)

    if "eps_ytd" in df.columns:
        df["eps_ytd"] = pd.to_numeric(df["eps_ytd"], errors="coerce")
    else:
        df["eps_ytd"] = np.nan

    if "eps_discrete" in df.columns:
        df["eps_discrete"] = pd.to_numeric(df["eps_discrete"], errors="coerce")
    else:
        df["eps_discrete"] = np.nan

    return df


def derive_discrete_eps(eps_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Derive discrete quarterly EPS from YTD EPS (Eq. 1) where eps_discrete is NaN.

    Returns:
        eps_out: DataFrame with 'eps_q' column and 'period_index'.
        reconcile_issues: Rows where sum(Q1..Q4) != Q4 YTD (Section 3.5.1b).
    """
    df = eps_df.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).copy()
    df = df.drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="first")

    df["prev_ytd"] = df.groupby(["ticker", "fiscal_year"])["eps_ytd"].shift(1)
    derived = np.where(df["fiscal_quarter"] == 1, df["eps_ytd"], df["eps_ytd"] - df["prev_ytd"])
    df["eps_q"] = df["eps_discrete"].combine_first(pd.Series(derived, index=df.index))
    df["period_index"] = df["fiscal_year"] * 4 + (df["fiscal_quarter"] - 1)

    # Check Section 3.5.1b: sum of derived discrete EPS equals annual YTD EPS
    ytd_q4 = df[df["fiscal_quarter"] == 4][["ticker", "fiscal_year", "eps_ytd"]].dropna()
    sum_q = (
        df.groupby(["ticker", "fiscal_year"])["eps_q"]
        .agg(["count", "sum"])
        .reset_index()
    )
    chk = ytd_q4.merge(sum_q, on=["ticker", "fiscal_year"], how="inner")
    chk = chk[chk["count"] == 4].copy()
    chk["diff"] = (chk["sum"] - chk["eps_ytd"]).abs()
    reconcile_issues = chk[chk["diff"] > 1e-4].reset_index(drop=True)

    return df, reconcile_issues


def _has_eight_consecutive_quarters(eps_df: pd.DataFrame) -> pd.DataFrame:
    """Flag firm-quarters with 8 consecutive quarters of non-null eps_q (t-7..t)."""
    df = eps_df.sort_values(["ticker", "period_index"]).copy()
    flags = []
    for ticker, grp in df.groupby("ticker", sort=False):
        valid_periods = set(grp.loc[grp["eps_q"].notna(), "period_index"].tolist())
        for p in grp["period_index"]:
            ok = all((p - k) in valid_periods for k in range(8))
            flags.append(ok)
    df["has_8_consec_q"] = flags
    return df


def _attach_quarter_end_price(df: pd.DataFrame, prices_df: pd.DataFrame) -> pd.DataFrame:
    """Attach closing price on the last trading day of quarter t (P_{i,t})."""
    px = prices_df[["ticker", "date", "adj_close"]].copy()
    px["date"] = pd.to_datetime(px["date"])
    px = px.sort_values(["ticker", "date"])

    left = df.sort_values("quarter_end").copy()
    merged = pd.merge_asof(
        left,
        px.sort_values("date"),
        left_on="quarter_end",
        right_on="date",
        by="ticker",
        direction="backward",
        tolerance=pd.Timedelta(days=14),
    )
    merged = merged.rename(columns={"adj_close": "price_q_end"}).drop(columns=["date"])
    return merged


def _assign_ranks_within_quarter(series: pd.Series, n_bins: int) -> pd.Series:
    valid = series.dropna()
    if len(valid) < n_bins:
        return pd.Series(np.nan, index=series.index)
    # Deterministic tie-breaking via rank(method="first")
    ranked = valid.rank(method="first")
    bins = pd.qcut(ranked, q=n_bins, labels=range(1, n_bins + 1)).astype(float)
    out = pd.Series(np.nan, index=series.index)
    out.loc[valid.index] = bins
    return out


def build_sue_table(
    universe_df: pd.DataFrame,
    eps_df: pd.DataFrame,
    prices_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int], pd.DataFrame]:
    """Compute SUE, filter for 8 consecutive quarters, winsorize, and assign SUER.

    Returns:
        sue_df: Filtered firm-quarters with SUE, SUER (1..5), SUER_prime (0..1),
                SUER_tercile (1..3), SUER_tercile_prime (0..1).
        counts: Sample selection count for Table 3.4 Step 3.
        reconcile_issues: Annual EPS reconciliation discrepancies.
    """
    eps_clean, reconcile_issues = derive_discrete_eps(eps_df)
    eps_clean = _has_eight_consecutive_quarters(eps_clean)

    # Merge lag-4 EPS (same quarter one year earlier)
    lag4 = eps_clean[["ticker", "period_index", "eps_q"]].copy()
    lag4["period_index"] = lag4["period_index"] + 4
    lag4 = lag4.rename(columns={"eps_q": "eps_t4_raw"})
    eps_clean = eps_clean.merge(lag4, on=["ticker", "period_index"], how="left")
    eps_clean["eps_t4_adj"] = eps_clean["eps_t4_raw"] / eps_clean["adj_factor"].replace(0, np.nan)

    merged = universe_df.merge(
        eps_clean[
            [
                "ticker",
                "fiscal_year",
                "fiscal_quarter",
                "eps_q",
                "eps_t4_adj",
                "has_8_consec_q",
                "announcement_date",
                "announcement_after_close",
            ]
        ],
        on=["ticker", "fiscal_year", "fiscal_quarter"],
        how="left",
    )

    # Separate tickers with zero trading data (e.g., delisted/suspended tickers)
    # so they are properly attributed to Table 3.4 Step 4 (missing trading data)
    # rather than Step 3 (missing 8 consecutive quarters of statements).
    tickers_with_prices = set(prices_df["ticker"].astype(str).str.strip().str.upper().unique())
    has_price_ticker = merged["ticker"].isin(tickers_with_prices)
    n_no_price_ticker = int((~has_price_ticker).sum())

    active_merged = merged[has_price_ticker].copy()
    has_eps = (
        active_merged["has_8_consec_q"].fillna(False)
        & active_merged["eps_q"].notna()
        & active_merged["eps_t4_adj"].notna()
        & active_merged["announcement_date"].notna()
    )
    filtered = active_merged[has_eps].copy()
    n_dropped_step3 = len(active_merged) - len(filtered)

    n_before_px = len(filtered)
    filtered = _attach_quarter_end_price(filtered, prices_df)
    filtered = filtered[filtered["price_q_end"].notna() & (filtered["price_q_end"] > 0)].copy()
    n_dropped_px_qend = n_before_px - len(filtered)

    # Eq. (2): SUE_{i,t} = (EPS_{i,t} - EPS_{i,t-4}) / P_{i,t}
    filtered["sue_raw"] = (filtered["eps_q"] - filtered["eps_t4_adj"]) / filtered["price_q_end"]
    filtered["sue"] = winsorize_series(filtered["sue_raw"])
    filtered["surprise_sign"] = np.where(filtered["sue"] > 0, "positive", np.where(filtered["sue"] < 0, "negative", "zero"))

    # Quarterly ranking into quintiles (SUER 1..5) and terciles (1..3)
    filtered["suer"] = filtered.groupby("quarter_id")["sue"].transform(
        lambda s: _assign_ranks_within_quarter(s, N_QUINTILES)
    )
    filtered["suer_prime"] = (filtered["suer"] - 1.0) / (N_QUINTILES - 1.0)

    filtered["suer_tercile"] = filtered.groupby("quarter_id")["sue"].transform(
        lambda s: _assign_ranks_within_quarter(s, N_TERCILES)
    )
    filtered["suer_tercile_prime"] = (filtered["suer_tercile"] - 1.0) / (N_TERCILES - 1.0)

    counts = {
        "step3_less_no_8q_eps": int(n_dropped_step3),
        "step4_less_no_price_ticker": int(n_no_price_ticker + n_dropped_px_qend),
    }
    return filtered.reset_index(drop=True), counts, reconcile_issues
