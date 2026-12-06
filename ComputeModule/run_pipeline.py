"""End-to-end orchestrator for the LQ45 PEAD empirical pipeline.

Usage:
    python run_pipeline.py                # Run on real CSV files in parent folders
    python run_pipeline.py --smoke-test   # Verify pipeline logic on synthetic dummy data
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd

from config import (
    DAILY_PRICES_FILE,
    IHSG_DAILY_FILE,
    LQ45_CONSTITUENTS_FILE,
    LQ45_INDEX_DAILY_FILE,
    OUTPUT_DIR,
    QUARTERLY_EPS_FILE,
)
from step1_universe import build_firm_quarter_universe, load_lq45_constituents
from step3_build_sue import build_sue_table, load_quarterly_eps
from step4_build_car import build_car_dataset, load_daily_prices, load_index_daily
from step5_analysis import run_all_tests


def _build_synthetic_data(seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate small synthetic datasets (2015-2025) strictly for pipeline smoke-testing."""
    rng = np.random.default_rng(seed)
    non_fin = [f"NF{i:02d}" for i in range(1, 36)]
    fin = [f"BK{i:02d}" for i in range(1, 11)]
    all_tickers = non_fin + fin

    # 1. Constituents (2016-2025)
    const_rows = []
    for t in all_tickers:
        is_f = t.startswith("BK")
        const_rows.append(
            {
                "ticker": t,
                "review_period": "2016-2025",
                "effective_start": pd.Timestamp("2016-01-01"),
                "effective_end": pd.Timestamp("2025-12-31"),
                "sector": "Financials" if is_f else "Non-Financials",
                "is_financial": is_f,
            }
        )
    constituents = pd.DataFrame(const_rows)

    # 2. Trading calendar (business days 2015-01-02 .. 2026-06-30)
    dates = pd.bdate_range("2015-01-02", "2026-06-30")
    ihsg_ret = rng.normal(0.0002, 0.009, size=len(dates))
    ihsg_px = 5000.0 * np.cumprod(1.0 + ihsg_ret)
    ihsg_df = pd.DataFrame({"date": dates, "adj_close": ihsg_px})

    lq45_ret = ihsg_ret + rng.normal(0.0, 0.002, size=len(dates))
    lq45_px = 900.0 * np.cumprod(1.0 + lq45_ret)
    lq45_idx_df = pd.DataFrame({"date": dates, "adj_close": lq45_px})

    # 3. Quarterly EPS (2014-2025 so 2016Q1 has 8 consecutive quarters)
    eps_rows = []
    for t in non_fin:
        base_eps = rng.uniform(50.0, 200.0)
        for yr in range(2014, 2026):
            ytd = 0.0
            for q in (1, 2, 3, 4):
                q_eps = max(5.0, base_eps + rng.normal(0.0, 20.0))
                ytd += q_eps
                q_end = pd.Period(f"{yr}Q{q}", freq="Q").end_time.normalize()
                ann_date = q_end + pd.Timedelta(days=30)
                eps_rows.append(
                    {
                        "ticker": t,
                        "fiscal_year": yr,
                        "fiscal_quarter": q,
                        "eps_ytd": ytd,
                        "eps_discrete": np.nan,
                        "announcement_date": ann_date,
                        "announcement_after_close": False,
                        "adj_factor": 1.0,
                    }
                )
    eps_df = pd.DataFrame(eps_rows)

    # 4. Daily stock prices
    px_frames = []
    for t in non_fin:
        r = ihsg_ret + rng.normal(0.0, 0.015, size=len(dates))
        p = rng.uniform(1000.0, 5000.0) * np.cumprod(1.0 + r)
        px_frames.append(pd.DataFrame({"date": dates, "ticker": t, "adj_close": p}))
    prices_df = pd.concat(px_frames, ignore_index=True)

    return constituents, eps_df, prices_df, ihsg_df, lq45_idx_df


def run_full_pipeline(
    constituents: pd.DataFrame,
    eps_df: pd.DataFrame,
    prices_df: pd.DataFrame,
    ihsg_df: pd.DataFrame,
    lq45_idx_df: pd.DataFrame | None,
    output_dir: Path,
) -> dict[str, pd.DataFrame]:
    output_dir.mkdir(parents=True, exist_ok=True)

    universe_df, counts_12 = build_firm_quarter_universe(constituents)
    sue_df, counts_3, reconcile_issues = build_sue_table(universe_df, eps_df, prices_df)
    analysis_df, event_path_df, counts_4 = build_car_dataset(
        sue_df, prices_df, ihsg_df, lq45_idx_df
    )

    step4_total_drops = counts_3.get("step4_less_no_price_ticker", 0) + counts_4["step4_less_no_car_data"]
    sample_table = pd.DataFrame(
        [
            {"Step": 1, "Criterion": "LQ45 constituent firm-quarters (Q1 2016 - Q4 2025)", "Firm_quarters": counts_12["step1_all_lq45"]},
            {"Step": 2, "Criterion": "Less: financial-sector firm-quarters", "Firm_quarters": -counts_12["step2_less_financials"]},
            {"Step": 3, "Criterion": "Less: firm-quarters without 8 consecutive quarters of statements", "Firm_quarters": -counts_3["step3_less_no_8q_eps"]},
            {"Step": 4, "Criterion": "Less: firm-quarters without trading data for CAR(-1,+61)", "Firm_quarters": -step4_total_drops},
            {"Step": 5, "Criterion": "Final sample", "Firm_quarters": counts_4["final_sample"]},
        ]
    )
    sample_table.to_csv(output_dir / "table_3_4_sample_selection.csv", index=False)
    analysis_df.to_csv(output_dir / "analysis_dataset.csv", index=False)
    if not reconcile_issues.empty:
        reconcile_issues.to_csv(output_dir / "eps_reconciliation_issues.csv", index=False)

    results = run_all_tests(analysis_df, event_path_df, output_dir)
    results["sample_selection"] = sample_table
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LQ45 PEAD research pipeline.")
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Run pipeline on synthetic dummy data into ComputeModule/outputs/_smoke_test.",
    )
    args = parser.parse_args()

    if args.smoke_test:
        const_df, eps_df, prices_df, ihsg_df, lq45_idx_df = _build_synthetic_data()
        out_dir = OUTPUT_DIR / "_smoke_test"
    else:
        const_df = load_lq45_constituents(LQ45_CONSTITUENTS_FILE)
        eps_df = load_quarterly_eps(QUARTERLY_EPS_FILE)
        prices_df = load_daily_prices(DAILY_PRICES_FILE)
        ihsg_df = load_index_daily(IHSG_DAILY_FILE)
        lq45_idx_df = (
            load_index_daily(LQ45_INDEX_DAILY_FILE)
            if LQ45_INDEX_DAILY_FILE.exists()
            else None
        )
        out_dir = OUTPUT_DIR

    results = run_full_pipeline(const_df, eps_df, prices_df, ihsg_df, lq45_idx_df, out_dir)
    print("\n=== Table 3.4: Sample Selection ===")
    print(results["sample_selection"].to_string(index=False))
    print("\n=== Test A: Portfolio Spreads ===")
    print(results["test_a"][["test", "n_quarters", "mean", "t_stat", "p_one_tailed", "nw_p_one_tailed", "wilcoxon_p_one_tailed", "supported_5pct"]].to_string(index=False))
    print("\n=== Test B: Pooled OLS (Quarter FE, Firm-Clustered SE) ===")
    print(results["test_b"][["model", "n_obs", "n_firms", "alpha1", "se_firm_cluster", "t_stat", "p_one_tailed", "supported_5pct"]].to_string(index=False))
    print(f"\nOutputs written to: {out_dir}")


if __name__ == "__main__":
    main()
