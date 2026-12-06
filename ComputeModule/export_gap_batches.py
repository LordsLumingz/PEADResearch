"""Export Phase 3 gap batch CSVs (pre-populated with any known yfinance announcement dates)
and provide a deterministic merger into LQ45 Constituent Crosstable List/quarterly_eps.csv.

Usage:
  # Export 8 gap batch templates into LQ45 Constituent Crosstable List/batches/
  python export_gap_batches.py --export

  # Merge baseline + all completed batch_*_filled.csv into quarterly_eps.csv
  python export_gap_batches.py --merge
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd

from config import LQ45_DIR, QUARTERLY_EPS_FILE
from step2b_fetch_eps_yfinance import (
    BASELINE_OUT_FILE,
    GAPS_OUT_FILE,
    RAW_OUT_FILE,
    align_filings_to_quarters,
    deduplicate_filings,
)
from validate_eps_batch import REQUIRED_COLS, validate_eps_file

BATCH_DIR = LQ45_DIR / "batches"


def build_raw_date_lookup() -> pd.DataFrame:
    """Align all raw yfinance filings (including rows where Reported EPS was NaN) to recover dates."""
    if not RAW_OUT_FILE.exists():
        return pd.DataFrame(columns=["ticker", "fiscal_year", "fiscal_quarter", "announcement_date", "announcement_after_close"])

    raw = pd.read_csv(RAW_OUT_FILE)
    raw["ts_wib"] = pd.to_datetime(raw["ts_wib"])
    aligned_parts = []
    for ticker, grp in raw.groupby("ticker", sort=True):
        dedup = deduplicate_filings(grp)
        al = align_filings_to_quarters(dedup)
        if not al.empty:
            aligned_parts.append(al[["ticker", "fiscal_year", "fiscal_quarter", "announcement_date", "announcement_after_close"]])
    if not aligned_parts:
        return pd.DataFrame(columns=["ticker", "fiscal_year", "fiscal_quarter", "announcement_date", "announcement_after_close"])
    return pd.concat(aligned_parts, ignore_index=True).drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"])


def export_batches() -> None:
    gaps = pd.read_csv(GAPS_OUT_FILE)
    date_lookup = build_raw_date_lookup()

    merged = gaps.merge(
        date_lookup,
        on=["ticker", "fiscal_year", "fiscal_quarter"],
        how="left",
    )
    merged["eps_ytd"] = np.nan
    merged["eps_discrete"] = np.nan
    merged["adj_factor"] = 1.0
    merged["source"] = ""

    cols = [
        "batch_id",
        "in_universe",
        "ticker",
        "fiscal_year",
        "fiscal_quarter",
        "eps_ytd",
        "eps_discrete",
        "announcement_date",
        "announcement_after_close",
        "adj_factor",
        "source",
    ]
    merged = merged[cols].sort_values(["batch_id", "ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)

    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    n_prefilled_dates = int(merged["announcement_date"].notna().sum())
    print(f"Total gap rows: {len(merged)} | Pre-filled announcement_date from yfinance raw: {n_prefilled_dates}")

    for bid, grp in merged.groupby("batch_id", sort=True):
        out_path = BATCH_DIR / f"batch_{int(bid)}_gaps.csv"
        grp.to_csv(out_path, index=False)
        n_dt = int(grp["announcement_date"].notna().sum())
        print(f"  Batch {int(bid)}: {len(grp):3d} rows ({grp['ticker'].nunique()} tickers, {n_dt} pre-filled dates) -> {out_path.name}")


def merge_batches(output_path: Path = QUARTERLY_EPS_FILE) -> None:
    frames = []
    if BASELINE_OUT_FILE.exists():
        base = pd.read_csv(BASELINE_OUT_FILE)
        frames.append(base[REQUIRED_COLS])
        print(f"Loaded baseline: {len(base)} rows")

    if BATCH_DIR.exists():
        for p in sorted(BATCH_DIR.glob("batch_*_filled.csv")):
            bdf = pd.read_csv(p)
            # Keep all rows with verified EPS (even if announcement_date is null,
            # so verified EPS stays available for 8-quarter lag continuity while
            # step3_build_sue.py strictly requires non-null announcement_date for events)
            has_eps = bdf["eps_ytd"].notna() | bdf["eps_discrete"].notna()
            valid = bdf[has_eps].copy()
            frames.append(valid[REQUIRED_COLS])
            print(f"Loaded {p.name}: {len(valid)}/{len(bdf)} filled rows")

    if not frames:
        raise FileNotFoundError("No baseline or filled batch files found to merge.")

    combined = pd.concat(frames, ignore_index=True)
    # Filled batches take priority over baseline if a key overlaps
    combined = combined.drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="last")
    combined = combined.sort_values(["ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)
    combined.to_csv(output_path, index=False)
    print(f"\nMerged output written to: {output_path} ({len(combined)} rows)")

    ok, errors, stats = validate_eps_file(output_path)
    for k, v in stats.items():
        print(f"  {k}: {v}")
    if not ok:
        print("VALIDATION ERRORS:", errors)


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Phase 3 gap batches or merge filled batches.")
    parser.add_argument("--export", action="store_true", help="Export batch_1..8_gaps.csv.")
    parser.add_argument("--merge", action="store_true", help="Merge baseline + batch_*_filled.csv into quarterly_eps.csv.")
    args = parser.parse_args()

    if args.export:
        export_batches()
    if args.merge:
        merge_batches()
    if not args.export and not args.merge:
        export_batches()


if __name__ == "__main__":
    main()
