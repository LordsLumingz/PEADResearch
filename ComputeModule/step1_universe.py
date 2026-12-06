"""Step 1: Define the non-financial LQ45 universe (Section 3.3, Table 3.4 Steps 1-2).

Supports loading historical LQ45 constituent lists (Feb & Aug reviews, 2016-2025),
filtering out financial-sector firms, and expanding each review period into
firm-quarter observations to prevent survivorship bias.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from config import (
    END_YEAR,
    FINANCIAL_SECTOR_KEYWORDS,
    LQ45_CONSTITUENTS_FILE,
    START_YEAR,
)


def _normalize_ticker(ticker: str) -> str:
    t = str(ticker).strip().upper()
    if t.endswith(".JK"):
        t = t[:-3]
    return t


def _infer_is_financial(df: pd.DataFrame) -> pd.Series:
    if "is_financial" in df.columns and df["is_financial"].notna().all():
        return df["is_financial"].astype(str).str.strip().str.lower().isin(
            {"1", "true", "yes", "y"}
        )
    if "sector" in df.columns:
        sec = df["sector"].fillna("").astype(str).str.lower()
        pattern = "|".join(FINANCIAL_SECTOR_KEYWORDS)
        return sec.str.contains(pattern, regex=True)
    raise ValueError(
        "Constituent file must contain either 'is_financial' or 'sector' column."
    )


def load_lq45_constituents(path: Path = LQ45_CONSTITUENTS_FILE) -> pd.DataFrame:
    """Load historical LQ45 constituent table in long format.

    Expected columns:
        ticker, review_period, effective_start, effective_end, sector, is_financial
    """
    if not path.exists():
        raise FileNotFoundError(
            f"Missing LQ45 constituents file: {path}. "
            "Populate it using lq45_constituents_template.csv."
        )
    df = pd.read_csv(path)
    required = {"ticker", "effective_start", "effective_end"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"LQ45 constituents file missing columns: {sorted(missing)}")

    df = df.copy()
    df["ticker"] = df["ticker"].map(_normalize_ticker)
    df["effective_start"] = pd.to_datetime(df["effective_start"])
    df["effective_end"] = pd.to_datetime(df["effective_end"])
    df["is_financial"] = _infer_is_financial(df)
    return df


def build_firm_quarter_universe(
    constituents: pd.DataFrame,
    start_year: int = START_YEAR,
    end_year: int = END_YEAR,
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Expand review periods into (ticker, fiscal_year, fiscal_quarter) rows.

    A firm is treated as an LQ45 constituent for a fiscal quarter if the quarter's
    end date falls within [effective_start, effective_end].

    Returns:
        non_financial_universe: DataFrame of non-financial LQ45 firm-quarters.
        counts: Sample selection counts for Table 3.4 Steps 1 & 2.
    """
    quarters = []
    for year in range(start_year, end_year + 1):
        for q in (1, 2, 3, 4):
            q_end = pd.Period(f"{year}Q{q}", freq="Q").end_time.normalize()
            quarters.append(
                {
                    "fiscal_year": year,
                    "fiscal_quarter": q,
                    "quarter_id": f"{year}Q{q}",
                    "quarter_end": q_end,
                }
            )
    q_df = pd.DataFrame(quarters)

    rows = []
    for _, qrow in q_df.iterrows():
        active = constituents[
            (constituents["effective_start"] <= qrow["quarter_end"])
            & (constituents["effective_end"] >= qrow["quarter_end"])
        ][["ticker", "is_financial"]].drop_duplicates(subset=["ticker"])
        if active.empty:
            continue
        active = active.copy()
        active["fiscal_year"] = qrow["fiscal_year"]
        active["fiscal_quarter"] = qrow["fiscal_quarter"]
        active["quarter_id"] = qrow["quarter_id"]
        active["quarter_end"] = qrow["quarter_end"]
        rows.append(active)

    if not rows:
        empty = pd.DataFrame(
            columns=[
                "ticker",
                "fiscal_year",
                "fiscal_quarter",
                "quarter_id",
                "quarter_end",
                "is_financial",
            ]
        )
        return empty, {"step1_all_lq45": 0, "step2_less_financials": 0}

    all_fq = pd.concat(rows, ignore_index=True)
    n_all = len(all_fq)
    non_fin = all_fq[~all_fq["is_financial"]].drop(columns=["is_financial"]).reset_index(drop=True)
    n_fin = n_all - len(non_fin)

    counts = {
        "step1_all_lq45": int(n_all),
        "step2_less_financials": int(n_fin),
    }
    return non_fin, counts
