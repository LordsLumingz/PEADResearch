"""Step 5: Descriptive statistics, Hypothesis Tests (Test A & Test B), and Robustness Checks.

Implements:
- Section 3.5.2: Descriptive stats (overall & by quintile) and CAR(-1,+61) path plot.
- Section 3.5.3 Test A: Quarterly D5-D1 spread one-sample one-tailed t-test,
  Newey-West HAC SEs, and Wilcoxon signed-rank test (H1, H2, H3a, H3b).
- Section 3.5.3 Test B (Eq. 6): Pooled OLS CAR ~ SUER' + Quarter FE with
  firm-clustered standard errors (Petersen, 2009).
- Table 3.8: Robustness checks (LQ45 benchmark, terciles, 30-day window, excl. 2020, Wilcoxon).
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

from config import ALPHA_PRIMARY


def _one_tailed_p_from_t(t_stat: float, df: int, alternative: str) -> float:
    if np.isnan(t_stat) or df <= 0:
        return np.nan
    if alternative == "greater":
        return float(stats.t.sf(t_stat, df))
    if alternative == "less":
        return float(stats.t.cdf(t_stat, df))
    raise ValueError(f"Unsupported alternative: {alternative}")


def _newey_west_mean_se(values: np.ndarray, maxlags: int | None = None) -> float:
    """Compute Newey-West HAC standard error of the sample mean."""
    y = np.asarray(values, dtype=float)
    y = y[~np.isnan(y)]
    n = len(y)
    if n < 2:
        return np.nan

    if maxlags is None:
        maxlags = max(1, int(np.floor(4 * (n / 100.0) ** (2.0 / 9.0))))
    maxlags = min(maxlags, n - 1)

    try:
        import statsmodels.api as sm

        res = sm.OLS(y, np.ones((n, 1))).fit(
            cov_type="HAC",
            cov_kwds={"maxlags": maxlags, "use_correction": True},
            use_t=True,
        )
        return float(res.bse[0])
    except ImportError:
        e = y - np.mean(y)
        gamma0 = np.dot(e, e) / n
        long_run_var = gamma0
        for lag in range(1, maxlags + 1):
            weight = 1.0 - lag / (maxlags + 1.0)
            gamma_l = np.dot(e[lag:], e[:-lag]) / n
            long_run_var += 2.0 * weight * gamma_l
        # Small-sample df adjustment n / (n - 1)
        var_mean = max(long_run_var, 0.0) / (n - 1)
        return float(np.sqrt(var_mean))


def _one_sample_portfolio_stats(
    series: pd.Series,
    alternative: str,
    label: str,
) -> dict[str, float | int | str | bool]:
    vals = series.dropna().to_numpy(dtype=float)
    n = len(vals)
    if n < 2:
        return {
            "test": label,
            "alternative": alternative,
            "n_quarters": n,
            "mean": np.nan,
            "median": np.nan,
            "std": np.nan,
            "t_stat": np.nan,
            "p_one_tailed": np.nan,
            "nw_se": np.nan,
            "nw_t_stat": np.nan,
            "nw_p_one_tailed": np.nan,
            "wilcoxon_p_one_tailed": np.nan,
            "supported_5pct": False,
        }

    mean_val = float(np.mean(vals))
    median_val = float(np.median(vals))
    std_val = float(np.std(vals, ddof=1))
    se_val = std_val / np.sqrt(n)
    t_stat = mean_val / se_val if se_val > 0 else np.nan
    p_val = _one_tailed_p_from_t(t_stat, n - 1, alternative)

    nw_se = _newey_west_mean_se(vals)
    nw_t = mean_val / nw_se if (nw_se and nw_se > 0) else np.nan
    nw_p = _one_tailed_p_from_t(nw_t, n - 1, alternative)

    try:
        _, wilc_p = stats.wilcoxon(vals, alternative=alternative, zero_method="wilcox")
        wilc_p = float(wilc_p)
    except ValueError:
        wilc_p = np.nan

    direction_ok = (mean_val > 0) if alternative == "greater" else (mean_val < 0)
    supported = bool(direction_ok and pd.notna(p_val) and p_val < ALPHA_PRIMARY)

    return {
        "test": label,
        "alternative": alternative,
        "n_quarters": n,
        "mean": mean_val,
        "median": median_val,
        "std": std_val,
        "t_stat": float(t_stat),
        "p_one_tailed": p_val,
        "nw_se": nw_se,
        "nw_t_stat": float(nw_t),
        "nw_p_one_tailed": nw_p,
        "wilcoxon_p_one_tailed": wilc_p,
        "supported_5pct": supported,
    }


def compute_descriptives(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute overall and by-quintile descriptive statistics (Section 3.5.2)."""
    cols = [c for c in ["sue", "car_m1_p1_ihsg", "car_p2_p31_ihsg", "car_p2_p61_ihsg"] if c in df.columns]

    def _agg_block(sub: pd.DataFrame, group_label: str) -> list[dict]:
        rows = []
        for col in cols:
            s = sub[col].dropna()
            rows.append(
                {
                    "group": group_label,
                    "variable": col,
                    "n": int(len(s)),
                    "mean": float(s.mean()) if len(s) else np.nan,
                    "median": float(s.median()) if len(s) else np.nan,
                    "std": float(s.std(ddof=1)) if len(s) > 1 else np.nan,
                    "min": float(s.min()) if len(s) else np.nan,
                    "max": float(s.max()) if len(s) else np.nan,
                }
            )
        return rows

    overall_rows = _agg_block(df, "All")
    by_q_rows = []
    for q in sorted(df["suer"].dropna().unique()):
        by_q_rows.extend(_agg_block(df[df["suer"] == q], f"D{int(q)}"))

    desc_df = pd.DataFrame(overall_rows + by_q_rows)
    counts_per_q = (
        df.dropna(subset=["suer"])
        .groupby(["quarter_id", "suer"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    return desc_df, counts_per_q


def run_portfolio_test(
    df: pd.DataFrame,
    car_col: str,
    rank_col: str = "suer",
    top_rank: int = 5,
    bottom_rank: int = 1,
    prefix: str = "H1",
    include_sides: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run Test A: quarterly top-bottom portfolio spread one-sample t-test."""
    sub = df.dropna(subset=[car_col, rank_col, "quarter_id"])
    piv = (
        sub.groupby(["quarter_id", rank_col])[car_col]
        .mean()
        .unstack()
        .sort_index()
    )
    if top_rank not in piv.columns or bottom_rank not in piv.columns:
        return pd.DataFrame(), piv

    piv["spread"] = piv[top_rank] - piv[bottom_rank]
    results = [_one_sample_portfolio_stats(piv["spread"], "greater", f"{prefix}_spread")]
    if include_sides:
        results.append(_one_sample_portfolio_stats(piv[top_rank], "greater", "H3a_D5"))
        results.append(_one_sample_portfolio_stats(piv[bottom_rank], "less", "H3b_D1"))
    return pd.DataFrame(results), piv.reset_index()


def run_regression_test(
    df: pd.DataFrame,
    car_col: str,
    suer_prime_col: str = "suer_prime",
    label: str = "H1_OLS",
) -> dict[str, float | int | str | bool]:
    """Run Test B (Eq. 6): CAR ~ SUER' + Quarter FE with firm-clustered SEs."""
    sub = df.dropna(subset=[car_col, suer_prime_col, "quarter_id", "ticker"]).copy()
    n = len(sub)
    n_firms = int(sub["ticker"].nunique())
    if n < 10 or n_firms < 2:
        return {
            "model": label,
            "n_obs": n,
            "n_firms": n_firms,
            "alpha1": np.nan,
            "se_firm_cluster": np.nan,
            "t_stat": np.nan,
            "p_one_tailed": np.nan,
            "r_squared": np.nan,
            "supported_5pct": False,
        }

    q_dummies = pd.get_dummies(sub["quarter_id"], prefix="q", drop_first=True, dtype=float)
    X_df = pd.concat(
        [
            pd.Series(1.0, index=sub.index, name="const"),
            sub[[suer_prime_col]].astype(float),
            q_dummies,
        ],
        axis=1,
    )
    y = sub[car_col].to_numpy(dtype=float)
    X = X_df.to_numpy(dtype=float)
    groups = sub["ticker"].to_numpy()

    try:
        import statsmodels.api as sm

        res = sm.OLS(y, X).fit(
            cov_type="cluster",
            cov_kwds={"groups": groups, "use_correction": True},
            use_t=True,
        )
        alpha1 = float(res.params[1])
        se = float(res.bse[1])
        t_stat = float(res.tvalues[1])
        r2 = float(res.rsquared)
    except ImportError:
        # Exact OLS + small-sample-adjusted firm-clustered CRVE (Petersen, 2009)
        beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        k = X.shape[1]
        xtx_inv = np.linalg.pinv(X.T @ X)

        meat = np.zeros((k, k), dtype=float)
        unique_g = np.unique(groups)
        g_count = len(unique_g)
        for g in unique_g:
            mask = groups == g
            xg = X[mask]
            eg = resid[mask]
            score = xg.T @ eg
            meat += np.outer(score, score)

        dfc = (g_count / (g_count - 1.0)) * ((n - 1.0) / max(n - k, 1.0))
        vcov = dfc * (xtx_inv @ meat @ xtx_inv)
        alpha1 = float(beta[1])
        se = float(np.sqrt(max(vcov[1, 1], 0.0)))
        t_stat = alpha1 / se if se > 0 else np.nan
        ss_res = float(np.sum(resid ** 2))
        ss_tot = float(np.sum((y - np.mean(y)) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else np.nan

    p_one = _one_tailed_p_from_t(t_stat, n_firms - 1, "greater")
    supported = bool(alpha1 > 0 and pd.notna(p_one) and p_one < ALPHA_PRIMARY)
    return {
        "model": label,
        "n_obs": n,
        "n_firms": n_firms,
        "alpha1": alpha1,
        "se_firm_cluster": se,
        "t_stat": float(t_stat),
        "p_one_tailed": p_one,
        "r_squared": r2,
        "supported_5pct": supported,
    }


def run_all_tests(
    analysis_df: pd.DataFrame,
    event_path_df: pd.DataFrame,
    output_dir: Path,
) -> dict[str, pd.DataFrame]:
    """Run main hypothesis tests (H1-H3) and Table 3.8 robustness checks."""
    output_dir.mkdir(parents=True, exist_ok=True)

    desc_df, counts_per_q = compute_descriptives(analysis_df)
    desc_df.to_csv(output_dir / "descriptives.csv", index=False)
    counts_per_q.to_csv(output_dir / "quintile_counts_per_quarter.csv", index=False)

    # Main Test A: H1, H3a, H3b on CAR(+2,+61), H2 on CAR(-1,+1)
    h1_h3_port, spread_60_df = run_portfolio_test(
        analysis_df, "car_p2_p61_ihsg", "suer", 5, 1, prefix="H1", include_sides=True
    )
    h2_port, spread_3_df = run_portfolio_test(
        analysis_df, "car_m1_p1_ihsg", "suer", 5, 1, prefix="H2", include_sides=False
    )
    test_a_df = pd.concat([h1_h3_port, h2_port], ignore_index=True)
    test_a_df.to_csv(output_dir / "test_a_portfolio.csv", index=False)
    spread_60_df.to_csv(output_dir / "quarterly_spreads_60d.csv", index=False)
    spread_3_df.to_csv(output_dir / "quarterly_spreads_3d.csv", index=False)

    # Main Test B: Eq. (6) OLS with Quarter FE + firm-clustered SE
    test_b_df = pd.DataFrame(
        [
            run_regression_test(analysis_df, "car_p2_p61_ihsg", "suer_prime", "H1_OLS_60d"),
            run_regression_test(analysis_df, "car_m1_p1_ihsg", "suer_prime", "H2_OLS_3d"),
        ]
    )
    test_b_df.to_csv(output_dir / "test_b_regression.csv", index=False)

    # Table 3.8 Robustness checks
    rob_port_frames = []
    rob_reg_rows = []

    # 1. LQ45 benchmark instead of IHSG
    if "car_p2_p61_lq45" in analysis_df.columns and analysis_df["car_p2_p61_lq45"].notna().any():
        rp, _ = run_portfolio_test(
            analysis_df, "car_p2_p61_lq45", "suer", 5, 1, prefix="ROB_LQ45_benchmark"
        )
        rob_port_frames.append(rp)
        rob_reg_rows.append(
            run_regression_test(analysis_df, "car_p2_p61_lq45", "suer_prime", "ROB_LQ45_benchmark")
        )

    # 2. Terciles instead of quintiles
    rp, _ = run_portfolio_test(
        analysis_df, "car_p2_p61_ihsg", "suer_tercile", 3, 1, prefix="ROB_terciles"
    )
    rob_port_frames.append(rp)
    rob_reg_rows.append(
        run_regression_test(analysis_df, "car_p2_p61_ihsg", "suer_tercile_prime", "ROB_terciles")
    )

    # 3. 30-day window CAR(+2,+31)
    rp, _ = run_portfolio_test(
        analysis_df, "car_p2_p31_ihsg", "suer", 5, 1, prefix="ROB_30d_window"
    )
    rob_port_frames.append(rp)
    rob_reg_rows.append(
        run_regression_test(analysis_df, "car_p2_p31_ihsg", "suer_prime", "ROB_30d_window")
    )

    # 4. Excluding 2020 quarters (COVID-19)
    no_2020 = analysis_df[analysis_df["fiscal_year"] != 2020]
    rp, _ = run_portfolio_test(
        no_2020, "car_p2_p61_ihsg", "suer", 5, 1, prefix="ROB_excl_2020"
    )
    rob_port_frames.append(rp)
    rob_reg_rows.append(
        run_regression_test(no_2020, "car_p2_p61_ihsg", "suer_prime", "ROB_excl_2020")
    )

    rob_port_df = pd.concat(rob_port_frames, ignore_index=True) if rob_port_frames else pd.DataFrame()
    rob_reg_df = pd.DataFrame(rob_reg_rows)
    rob_port_df.to_csv(output_dir / "robustness_portfolio.csv", index=False)
    rob_reg_df.to_csv(output_dir / "robustness_regression.csv", index=False)

    # Optional event-time CAR path plot (Section 3.5.2)
    plot_car_paths(event_path_df, output_dir / "car_quintile_paths.png")

    return {
        "descriptives": desc_df,
        "test_a": test_a_df,
        "test_b": test_b_df,
        "robustness_portfolio": rob_port_df,
        "robustness_regression": rob_reg_df,
    }


def plot_car_paths(event_path_df: pd.DataFrame, out_path: Path) -> bool:
    """Plot average CAR(-1,+61) path per quintile (D1..D5). Returns True if saved."""
    if event_path_df.empty:
        return False
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        return False

    fig, ax = plt.subplots(figsize=(9, 5))
    for q in sorted(event_path_df["suer"].unique()):
        sub = event_path_df[event_path_df["suer"] == q].sort_values("rel_day")
        ax.plot(sub["rel_day"], sub["cum_ar"] * 100.0, label=f"D{int(q)}")
    ax.axvline(0, color="gray", linestyle="--", linewidth=0.9)
    ax.axhline(0, color="black", linewidth=0.6)
    ax.set_xlabel("Trading Days Relative to Earnings Announcement (Day 0)")
    ax.set_ylabel("Mean Cumulative Abnormal Return (%)")
    ax.set_title("LQ45 Post-Earnings Announcement Drift by SUE Quintile (D1–D5)")
    ax.legend(title="Quintile")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return True
