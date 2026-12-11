"""Export supplementary Chapter IV tables from existing pipeline outputs.

Read-only with respect to the pipeline: uses outputs/analysis_dataset.csv
(produced by run_pipeline.py) and writes outputs/ch4_*.csv. No estimation
logic is changed; quintile means use the same quarterly-portfolio approach
as Test A in step5_analysis.py.

Usage: python export_ch4_tables.py
"""

import numpy as np
import pandas as pd
from scipy import stats

from config import OUTPUT_DIR
from step5_analysis import _one_sample_portfolio_stats

WINDOWS = {
    "CAR(-1,+1)": "car_m1_p1_ihsg",
    "CAR(+2,+31)": "car_p2_p31_ihsg",
    "CAR(+2,+61)": "car_p2_p61_ihsg",
}


def quintile_portfolio_table(df: pd.DataFrame) -> pd.DataFrame:
    """Time-series mean of quarterly equal-weighted quintile CARs (two-tailed t)."""
    rows = []
    for wname, col in WINDOWS.items():
        piv = df.groupby(["quarter_id", "suer"])[col].mean().unstack().sort_index()
        piv["D5-D1"] = piv[5.0] - piv[1.0]
        for c in [1.0, 2.0, 3.0, 4.0, 5.0, "D5-D1"]:
            s = piv[c].dropna()
            t, p = stats.ttest_1samp(s, 0.0)
            rows.append({
                "window": wname,
                "portfolio": c if isinstance(c, str) else f"D{int(c)}",
                "n_quarters": len(s),
                "mean": s.mean(),
                "median": s.median(),
                "t_stat": t,
                "p_two_tailed": p,
                "n_positive_quarters": int((s > 0).sum()),
            })
    return pd.DataFrame(rows)


def spread_by_year(df: pd.DataFrame) -> pd.DataFrame:
    """Mean quarterly D5-D1 spreads per calendar year (descriptive)."""
    out = []
    for wname, col in [("CAR(-1,+1)", "car_m1_p1_ihsg"), ("CAR(+2,+61)", "car_p2_p61_ihsg")]:
        piv = df.groupby(["quarter_id", "suer"])[col].mean().unstack()
        sp = (piv[5.0] - piv[1.0]).rename("spread").reset_index()
        sp["year"] = sp["quarter_id"].str[:4].astype(int)
        g = sp.groupby("year")["spread"].agg(["mean", "count", lambda x: (x > 0).sum()])
        g.columns = ["mean_spread", "n_quarters", "n_positive"]
        g["window"] = wname
        out.append(g.reset_index())
    return pd.concat(out, ignore_index=True)


def tercile_sides(df: pd.DataFrame) -> pd.DataFrame:
    """T3 and T1 side tests for the tercile robustness check (descriptive support)."""
    piv = df.groupby(["quarter_id", "suer_tercile"])["car_p2_p61_ihsg"].mean().unstack()
    return pd.DataFrame([
        _one_sample_portfolio_stats(piv[3.0], "greater", "T3_CAR_p2_p61"),
        _one_sample_portfolio_stats(piv[1.0], "less", "T1_CAR_p2_p61"),
        _one_sample_portfolio_stats(piv[3.0] - piv[1.0], "greater", "T3_minus_T1"),
    ])


def sample_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Sample composition facts used in Section 4.1-4.2."""
    q_per_firm = df.groupby("ticker").size()
    fq_per_q = df.groupby("quarter_id").size()
    raw_vs_w = {
        c: int((df[c + "_raw"] != df[c]).sum()) if c + "_raw" in df else np.nan
        for c in WINDOWS.values()
    }
    raw_vs_w["sue"] = int((df["sue_raw"] != df["sue"]).sum())
    facts = {
        "n_firm_quarters": len(df),
        "n_firms": df["ticker"].nunique(),
        "n_quarters": df["quarter_id"].nunique(),
        "firm_quarters_per_quarter_min": int(fq_per_q.min()),
        "firm_quarters_per_quarter_max": int(fq_per_q.max()),
        "firm_quarters_per_quarter_mean": float(fq_per_q.mean()),
        "quarters_per_firm_min": int(q_per_firm.min()),
        "quarters_per_firm_max": int(q_per_firm.max()),
        "quarters_per_firm_median": float(q_per_firm.median()),
        "n_positive_surprise": int((df["surprise_sign"] == "positive").sum()),
        "n_negative_surprise": int((df["surprise_sign"] == "negative").sum()),
        "n_after_close_announcements": int(df["announcement_after_close"].astype(str).str.lower().eq("true").sum()),
        **{f"n_winsorized_{k}": v for k, v in raw_vs_w.items()},
    }
    return pd.DataFrame(list(facts.items()), columns=["fact", "value"])


def main() -> None:
    df = pd.read_csv(OUTPUT_DIR / "analysis_dataset.csv")
    quintile_portfolio_table(df).to_csv(OUTPUT_DIR / "ch4_quintile_portfolio_means.csv", index=False)
    spread_by_year(df).to_csv(OUTPUT_DIR / "ch4_spread_by_year.csv", index=False)
    tercile_sides(df).to_csv(OUTPUT_DIR / "ch4_tercile_sides.csv", index=False)
    sample_profile(df).to_csv(OUTPUT_DIR / "ch4_sample_profile.csv", index=False)
    print("Wrote ch4_quintile_portfolio_means.csv, ch4_spread_by_year.csv, "
          "ch4_tercile_sides.csv, ch4_sample_profile.csv")


if __name__ == "__main__":
    main()
