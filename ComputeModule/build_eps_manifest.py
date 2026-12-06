"""Build the exact target (ticker, fiscal_year, fiscal_quarter) manifest for EPS collection.

Generates:
- LQ45 Constituent Crosstable List/eps_target_manifest.csv
  All required (ticker, fiscal_year, fiscal_quarter) rows for the 78 active
  non-financial LQ45 tickers (2016-2025 in-universe rows plus the 7 lag
  quarters t-7..t-1 needed by step3_build_sue.py), with workload-balanced
  batch IDs (1..N_BATCHES).
"""

from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

from config import LQ45_DIR
from step1_universe import build_firm_quarter_universe, load_lq45_constituents

# Draft-only excluded tickers (no Yahoo Finance daily prices; see AGENTS.md)
DRAFT_EXCLUDED_TICKERS = {"MYRX", "SRIL", "TRAM", "WSKT"}

MANIFEST_FILE = LQ45_DIR / "eps_target_manifest.csv"


def assign_balanced_batches(ticker_counts: dict[str, int], n_batches: int = 8) -> dict[str, int]:
    """Longest-processing-time greedy bin packing so each batch has ~equal rows."""
    sorted_tickers = sorted(ticker_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    batch_loads = [0] * n_batches
    assignment: dict[str, int] = {}
    for ticker, count in sorted_tickers:
        min_idx = min(range(n_batches), key=lambda i: batch_loads[i])
        assignment[ticker] = min_idx + 1
        batch_loads[min_idx] += count
    return assignment


def build_manifest(n_batches: int = 8, include_excluded: bool = False) -> pd.DataFrame:
    constituents = load_lq45_constituents()
    universe, _ = build_firm_quarter_universe(constituents)

    if not include_excluded:
        universe = universe[~universe["ticker"].isin(DRAFT_EXCLUDED_TICKERS)].copy()

    universe["period_index"] = universe["fiscal_year"] * 4 + (universe["fiscal_quarter"] - 1)
    in_univ_set = set(zip(universe["ticker"], universe["period_index"]))

    rows = []
    ticker_counts: dict[str, int] = {}
    for ticker, grp in universe.groupby("ticker", sort=True):
        needed_periods = set()
        for p in grp["period_index"]:
            for k in range(p - 7, p + 1):
                needed_periods.add(k)
        ticker_counts[ticker] = len(needed_periods)
        for p in sorted(needed_periods):
            fy = p // 4
            fq = (p % 4) + 1
            rows.append(
                {
                    "ticker": ticker,
                    "fiscal_year": fy,
                    "fiscal_quarter": fq,
                    "quarter_id": f"{fy}Q{fq}",
                    "in_universe": (ticker, p) in in_univ_set,
                }
            )

    manifest = pd.DataFrame(rows)
    batch_map = assign_balanced_batches(ticker_counts, n_batches=n_batches)
    manifest["batch_id"] = manifest["ticker"].map(batch_map)
    manifest = manifest.sort_values(["batch_id", "ticker", "fiscal_year", "fiscal_quarter"]).reset_index(drop=True)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build EPS target manifest with balanced batches.")
    parser.add_argument("--batches", type=int, default=8, help="Number of workload-balanced batches.")
    parser.add_argument("--output", type=Path, default=MANIFEST_FILE, help="Output manifest CSV path.")
    args = parser.parse_args()

    manifest = build_manifest(n_batches=args.batches)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_csv(args.output, index=False)

    print(f"Saved manifest: {args.output}")
    print(f"Total rows: {len(manifest)} | Unique tickers: {manifest['ticker'].nunique()}")
    print(f"In-universe rows: {int(manifest['in_universe'].sum())} | Lag-only rows: {int((~manifest['in_universe']).sum())}")
    summary = (
        manifest.groupby("batch_id")
        .agg(
            tickers=("ticker", "nunique"),
            total_rows=("quarter_id", "count"),
            in_univ_rows=("in_universe", "sum"),
        )
        .reset_index()
    )
    print("\nBatch balance:")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
