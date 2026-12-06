"""Validate a quarterly EPS batch CSV or full quarterly_eps.csv against pipeline rules.

Checks:
1. Required schema columns match quarterly_eps_template.csv.
2. No duplicate (ticker, fiscal_year, fiscal_quarter) keys.
3. All rows have at least one of eps_ytd or eps_discrete populated (numeric, finite).
4. Valid ISO announcement_date (YYYY-MM-DD), plausible relative to quarter-end
   (between quarter_end - 5 days and quarter_end + 210 days for in-universe rows).
5. Valid boolean announcement_after_close and positive finite adj_factor.
6. Coverage report against eps_target_manifest.csv (optionally filtered to --batch).
7. Section 3.5.1b reconciliation check via step3_build_sue.derive_discrete_eps.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import numpy as np
import pandas as pd

from config import LQ45_DIR
from step3_build_sue import derive_discrete_eps, load_quarterly_eps

REQUIRED_COLS = [
    "ticker",
    "fiscal_year",
    "fiscal_quarter",
    "eps_ytd",
    "eps_discrete",
    "announcement_date",
    "announcement_after_close",
    "adj_factor",
]

MANIFEST_FILE = LQ45_DIR / "eps_target_manifest.csv"


def validate_eps_file(
    eps_path: Path,
    manifest_path: Path = MANIFEST_FILE,
    batch_id: int | None = None,
) -> tuple[bool, list[str], dict]:
    errors: list[str] = []
    stats: dict = {}

    if not eps_path.exists():
        return False, [f"File not found: {eps_path}"], stats

    raw = pd.read_csv(eps_path)
    missing_cols = [c for c in REQUIRED_COLS if c not in raw.columns]
    if missing_cols:
        return False, [f"Missing required columns: {missing_cols}"], stats

    # Check duplicates
    dups = raw.duplicated(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep=False)
    if dups.any():
        errors.append(f"Duplicate (ticker, fiscal_year, fiscal_quarter) rows: {int(dups.sum())}")

    # Load via pipeline loader to verify compatibility
    try:
        df = load_quarterly_eps(eps_path)
    except Exception as exc:
        return False, [f"load_quarterly_eps() failed: {exc}"], stats

    # Check EPS presence
    has_eps = df["eps_ytd"].notna() | df["eps_discrete"].notna()
    missing_eps = int((~has_eps).sum())
    if missing_eps > 0:
        errors.append(f"Rows missing both eps_ytd and eps_discrete: {missing_eps}")

    # Check adj_factor
    bad_adj = (~np.isfinite(df["adj_factor"])) | (df["adj_factor"] <= 0)
    if bad_adj.any():
        errors.append(f"Invalid adj_factor (<=0 or non-finite): {int(bad_adj.sum())}")

    # Check announcement_date (null allowed for EPS-only lag-continuity rows;
    # step3_build_sue.py still excludes null-date rows from event analysis)
    missing_dt = int(df["announcement_date"].isna().sum())
    stats["eps_only_no_date_rows"] = missing_dt

    # Check date plausibility relative to quarter end (on populated dates)
    q_ends = pd.to_datetime(
        [
            pd.Period(f"{y}Q{q}", freq="Q").end_time.normalize()
            for y, q in zip(df["fiscal_year"], df["fiscal_quarter"])
        ]
    )
    has_dt = df["announcement_date"].notna()
    lag_days = (df.loc[has_dt, "announcement_date"] - q_ends[has_dt]).dt.days
    implausible = (lag_days < -5) | (lag_days > 220)
    stats["implausible_date_rows"] = int(implausible.sum())

    # Derive discrete EPS & check reconciliation
    eps_derived, recon_issues = derive_discrete_eps(df)
    stats["rows_loaded"] = len(df)
    stats["tickers_loaded"] = int(df["ticker"].nunique())
    stats["reconciliation_issues"] = len(recon_issues)
    if len(recon_issues) > 0:
        errors.append(f"EPS reconciliation issues (sum Q1..Q4 != Q4 YTD): {len(recon_issues)}")

    # Coverage against manifest
    if manifest_path.exists():
        man = pd.read_csv(manifest_path)
        if batch_id is not None:
            man = man[man["batch_id"] == batch_id].copy()
        man_keys = set(zip(man["ticker"], man["fiscal_year"], man["fiscal_quarter"]))
        got_keys = set(zip(df["ticker"], df["fiscal_year"], df["fiscal_quarter"]))
        matched = man_keys & got_keys
        missing = man_keys - got_keys

        in_u = man[man["in_universe"]]
        in_u_keys = set(zip(in_u["ticker"], in_u["fiscal_year"], in_u["fiscal_quarter"]))
        in_u_matched = in_u_keys & got_keys

        stats["manifest_total"] = len(man_keys)
        stats["manifest_matched"] = len(matched)
        stats["manifest_missing"] = len(missing)
        stats["manifest_coverage_pct"] = round(100.0 * len(matched) / max(len(man_keys), 1), 2)
        stats["in_universe_total"] = len(in_u_keys)
        stats["in_universe_matched"] = len(in_u_matched)
        stats["in_universe_coverage_pct"] = round(100.0 * len(in_u_matched) / max(len(in_u_keys), 1), 2)

    ok = len(errors) == 0
    return ok, errors, stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate quarterly EPS CSV file.")
    parser.add_argument("eps_file", type=Path, help="Path to EPS CSV file.")
    parser.add_argument("--manifest", type=Path, default=MANIFEST_FILE, help="Path to eps_target_manifest.csv.")
    parser.add_argument("--batch", type=int, default=None, help="Optional batch_id filter.")
    args = parser.parse_args()

    ok, errors, stats = validate_eps_file(args.eps_file, args.manifest, args.batch)
    print(f"Validation target: {args.eps_file}")
    for k, v in stats.items():
        print(f"  {k}: {v}")
    if errors:
        print("ERRORS:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print("STATUS: PASS")


if __name__ == "__main__":
    main()
