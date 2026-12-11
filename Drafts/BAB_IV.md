<!--
DRAFT NOTES (remove before submission)
- Numbers come from ComputeModule/outputs/ (run_pipeline.py at commit fd7837c + export_ch4_tables.py):
  table_3_4_sample_selection.csv, descriptives.csv, quintile_counts_per_quarter.csv, test_a_portfolio.csv,
  test_b_regression.csv, robustness_*.csv, ch4_quintile_portfolio_means.csv, ch4_spread_by_year.csv,
  ch4_tercile_sides.csv, ch4_sample_profile.csv.
- Ho et al. (2024) figures verified against References/01_Ho_Nguyen_Tran_2024.pdf (Table 1, Table 4, Sections 6.2, 6.5.1).
- Chordia et al. (2009) abstract states transaction costs absorb 66%-100% of paper profits
  (proposal Table 2.1 says 70%-100%; correct Chapter II accordingly).
- Ramdhani (2021) is available as abstract only (References/26_Ramdhani_2021_abstract.pdf).
- All [TODO-CITE] and [AUTHOR CHECK] markers resolved against verified files in References/ (01-33).
-->

# BAB IV
# RESULTS AND DISCUSSION

This chapter reports the results of the tests designed in Chapter III. Section 4.1 describes the sample and the data screening. Section 4.2 presents descriptive statistics. Section 4.3 tests the hypotheses, Section 4.4 reports the robustness checks, and Section 4.5 discusses the findings in light of the theories and prior studies reviewed in Chapter II.

## 4.1 Sample and Data Screening

### 4.1.1 Sample Selection

The sample was selected using the five-step procedure described in Section 3.3. Table 4.1 completes the sample selection table that was presented as a template in Table 3.4.

**Table 4.1. Sample Selection Procedure\***

| Step | Criterion | Firm-quarters |
|---|---|---:|
| 1 | LQ45 constituent firm-quarters, Q1 2016 – Q4 2025 (45 × 40) | 1,800 |
| 2 | Less: financial-sector firm-quarters | (250) |
| 3 | Less: firm-quarters without eight consecutive quarters of statements | (10) |
| 4 | Less: firm-quarters without trading data for CAR(−1,+61)\* | (52) |
| | **Final sample** | **1,488** |

Source: Processed by the author (2026); format adapted from Ho et al. (2024, Table 1).

\*Draft only: Excludes 4 subsequently delisted/suspended LQ45 tickers (MYRX, SRIL, TRAM, WSKT; 52 non-financial firm-quarters, 3.35%) due to Yahoo Finance historical price unavailability, following Ho et al. (2024, Table 1) trading-data exclusion. Because Table 3.6 commits to mitigating survivorship bias via historical constituent lists, these 4 tickers should be backfilled from a licensed source (IDX/Bloomberg/Refinitiv/TICMI) for the final version if accessible, or explicitly disclosed as a data-availability limitation.

The historical constituent lists from the 24 semi-annual LQ45 reviews of 2016–2025 give 1,800 firm-quarters. Removing the financial sector leaves 1,550 non-financial firm-quarters. Ten more are removed in Step 3 because EPS for the same quarter of the prior year (EPS<sub>t−4</sub>) could not be derived from eight consecutive quarters of statements. One is GOTO in Q3 2022, a recent IPO with no comparable prior-year quarter. The other nine are SSMS firm-quarters whose earlier statements fall before the start of the online IDX archive. Step 4 removes 52 firm-quarters of four stocks that were later delisted or suspended and whose price histories are not available from the public price source. The final sample contains **1,488 firm-quarters\*** from **78 firms** across **40 quarters**, or 96.0% of the 1,550 non-financial firm-quarters.

The panel is unbalanced because LQ45 membership changes at every review. Each quarter contains between 34 and 40 firm-quarters, 37.2 on average. Firms appear in between 1 and 40 quarters, with a median of 16. This is the expected result of using historical rather than current constituent lists (Table 3.6).

### 4.1.2 Data Screening and Cleaning

The screening steps of Section 3.5.1 gave the following results.

a. **Missing data.** Of the 1,498 manifest firm-quarters needed for the in-universe SUE calculation, EPS was recovered for 1,496 (99.87%). The remaining gaps are concentrated in GOTO and SSMS and are absorbed by Step 3 of Table 4.1. Announcement dates come from the first publication on the IDX disclosure system or, for earlier years, from issuer and press records. In 396 firm-quarters the statement was released after market close, so day 0 was moved to the next trading day (Table 3.5).

b. **EPS reconciliation.** For every fiscal year, the discrete quarterly EPS from Equation (1) was checked against the reported annual EPS. No reconciliation differences and no implausible announcement dates remained in the final data.

c. **Duplicates and implausible returns.** The analysis data contain no duplicate firm-quarters. Daily returns above 35% in absolute value were screened. Price-source errors related to stock splits were found for two stocks (MAPI and TOWR, May 2018), but neither falls inside any sample event window. Two firm-quarters have extreme raw drift values: BRPT in Q1 2025, with a raw CAR(+2,+61) of +115.6%, and DSSA in Q4 2025, with a raw CAR(+2,+31) of −133.8%. Both reflect genuine price paths; DSSA, for example, recorded consecutive daily declines of 10–15% in April–May 2026. They are kept in the sample and are limited by winsorization.

d. **Winsorization.** SUE and each CAR variable were winsorized at the 1st and 99th percentiles, which changes 30 observations (2.0%) per variable.

**Reliability (Section 3.2.4d–e).** The full computation is scripted in Python, and rerunning `run_pipeline.py` on the archived inputs reproduces every number in this chapter. Each EPS value was cross-validated against public sources—official IDX filings, issuer annual reports and investor-relations releases, and financial data aggregators—and passed the automated annual reconciliation check with zero discrepancies. Adjusted prices are taken from Yahoo Finance. Because data compilation relied on full-sample automated reconciliation and multi-source public cross-validation rather than a separate manual 10% random audit or a second commercial price feed, that departure from the protocol in Section 3.2.4d is disclosed as a limitation in Section 5.4b.

## 4.2 Descriptive Statistics

### 4.2.1 Earnings Surprise and Abnormal Returns

Table 4.2 reports descriptive statistics for SUE and the three CAR windows, for the full sample and by SUE quintile. All values are winsorized and expressed in percent.

**Table 4.2. Descriptive Statistics of SUE and CAR (%)**

*Panel A. Full sample (N = 1,488)*

| Variable | Mean | Median | Std. dev. | Min | Max |
|---|---:|---:|---:|---:|---:|
| SUE | −0.03 | 0.02 | 4.11 | −16.83 | 18.93 |
| CAR(−1,+1) | −0.01 | −0.15 | 4.98 | −13.14 | 14.49 |
| CAR(+2,+31) | 0.38 | −0.56 | 12.40 | −27.76 | 43.56 |
| CAR(+2,+61) | 0.81 | −0.49 | 16.93 | −37.82 | 57.63 |

*Panel B. Mean by SUE quintile (pooled firm-quarters)*

| Quintile | N | SUE | CAR(−1,+1) | CAR(+2,+31) | CAR(+2,+61) |
|---|---:|---:|---:|---:|---:|
| D1 (lowest) | 316 | −4.32 | −1.26 | 0.01 | −0.29 |
| D2 | 285 | −0.68 | −1.04 | 0.00 | 0.80 |
| D3 | 293 | 0.02 | −0.03 | 0.09 | −0.15 |
| D4 | 285 | 0.62 | 1.01 | −0.27 | 0.70 |
| D5 (highest) | 309 | 4.29 | 1.31 | 1.96 | 2.96 |

Source: Processed by the author (2026).

SUE has a mean of −0.03% and a median of 0.02% of the quarter-end share price, so the sample contains a balance of positive and negative surprises. Of the 1,488 firm-quarters, 772 have a positive seasonal EPS change, 705 a negative change and 11 no change. This matches the distribution reported for Vietnam (Ho et al., 2024, Table 2: mean −0.001, median 0.001). The quintiles separate surprises clearly. D1 has a mean SUE of −4.32%, D5 has +4.29%, and D2–D4 cluster around zero.

The announcement return, CAR(−1,+1), rises almost monotonically from −1.26% in D1 to +1.31% in D5. The drift returns behave differently. The 60-day CAR(+2,+61) of D5 is +2.96%, well above the other quintiles, but D1 (−0.29%) does not differ much from D2–D4. The standard deviations of the drift windows (12.40% and 16.93%) are large compared with their means, which is typical of post-announcement returns and is why the portfolio tests in Section 4.3 use quarterly averages.

### 4.2.2 Portfolio Composition

Each quarter, the firm-quarters were sorted into five SUE quintiles. Quintile sizes range from six to eight stocks per quarter (Appendix Table A.1). D1 and D5 usually hold eight stocks and D2–D4 seven. This matches the expectation of "about seven to eight stocks per quarter" stated in Section 3.3, Step 4, and confirms that each of the 40 quarters contributes a complete D5 − D1 spread.

### 4.2.3 Cumulative Abnormal Return Paths

Figure 4.1 plots the average cumulative abnormal return of each quintile from day −1 to day +61.

![Figure 4.1. Mean cumulative abnormal return by SUE quintile, day −1 to day +61](../ComputeModule/outputs/car_quintile_paths.png)

**Figure 4.1. Mean Cumulative Abnormal Return by SUE Quintile (IHSG-adjusted)**
Source: Processed by the author (2026).

The paths separate in the expected order on days 0 and +1. D5 and D4 jump by about one percentage point, and D1 and D2 fall by about the same amount. After day +1 the paths behave differently:

- **D5 keeps rising** over the whole window, reaching about +4.5% by day +61. Most of this rise occurs after the announcement window.
- **D1 bottoms at about −2% around day +12, then partly recovers**, ending near −1.6%. Its path ends close to that of D2.
- **D2–D4 move sideways** in a narrow band around their post-announcement level.

The figure therefore shows a drift that is clear on the good-news side and absent on the bad-news side. Section 4.3 tests this pattern formally. The path is cumulated from day −1, so its value at day +61 includes the announcement window. It is averaged across firm-quarters and uses unwinsorized daily abnormal returns. Its end points therefore approximate, but do not equal, the sum of the winsorized CAR(−1,+1) and CAR(+2,+61) values in Table 4.2 (for D5, 1.31% + 2.96%).

## 4.3 Hypothesis Testing

All hypotheses were tested at α = 0.05, one-tailed (Table 3.7). Test A is the portfolio test. It treats each quarter's equal-weighted quintile average as one observation, which gives 40 quarterly observations. The mean is tested with a one-sample t-test, supported by Newey-West standard errors and the Wilcoxon signed-rank test. Test B is the pooled regression in Equation (6). It includes quarter fixed effects and uses standard errors clustered by firm (78 clusters). Table 4.3 shows the quarterly portfolio averages that underlie Test A.

**Table 4.3. Mean Quarterly CAR of SUE Quintile Portfolios (%, 40 quarters)**

| Portfolio | CAR(−1,+1) | CAR(+2,+31) | CAR(+2,+61) |
|---|---:|---:|---:|
| D1 (lowest) | −1.25 (−3.92) | −0.05 (−0.06) | −0.34 (−0.29) |
| D2 | −1.06 (−3.81) | 0.02 (0.03) | 0.85 (0.68) |
| D3 | −0.05 (−0.22) | 0.10 (0.12) | −0.22 (−0.23) |
| D4 | 1.01 (2.87) | −0.28 (−0.34) | 0.71 (0.52) |
| D5 (highest) | 1.26 (3.89) | 1.84 (1.95) | 2.75 (2.07) |
| **D5 − D1** | **2.51 (5.74)** | **1.89 (1.84)** | **3.09 (2.30)** |
| Quarters with D5 − D1 > 0 | 30 / 40 | 24 / 40 | 26 / 40 |

Source: Processed by the author (2026). t-statistics of the time-series mean are in parentheses.

### 4.3.1 Earnings Surprise and Post-Earnings Announcement Drift (H1)

H1 states that the CAR(+2,+61) of D5 is greater than that of D1.

In **Test A**, the mean quarterly D5 − D1 spread is **3.09%**, with a median of 3.39% and a standard deviation of 8.50%. This gives t = 2.30 and a one-tailed p of 0.013. The result holds with Newey-West standard errors (t = 2.23, p = 0.016) and with the Wilcoxon signed-rank test (p = 0.024). The spread is positive in 26 of the 40 quarters.

In **Test B** (Table 4.4), the coefficient on the rescaled quintile rank SUER′ is **α₁ = 2.56%**, with a firm-clustered standard error of 1.21%, t = 2.12 and a one-tailed p of 0.019. Because SUER′ runs from 0 for D1 to 1 for D5, α₁ is the estimated CAR(+2,+61) difference between D5 and D1 after removing quarter-wide effects. It is close to the portfolio spread of 3.09%.

**Table 4.4. Regression Test of Earnings Surprise on CAR (Equation 6)**

| | H1: CAR(+2,+61) | H2: CAR(−1,+1) |
|---|---:|---:|
| α₁ (SUER′) | 0.0256\*\* | 0.0285\*\*\* |
| Firm-clustered SE | (0.0121) | (0.0037) |
| t-statistic | 2.12 | 7.76 |
| One-tailed p | 0.019 | < 0.001 |
| Quarter fixed effects | Yes | Yes |
| Observations | 1,488 | 1,488 |
| Firms (clusters) | 78 | 78 |
| R² | 0.102 | 0.080 |

Source: Processed by the author (2026). \*\*, \*\*\* denote one-tailed significance at 5% and 1%.

Both tests meet the decision rule in Table 3.7: the mean spread is above zero and α₁ is above zero, each with p < 0.05. **H1 is supported.** Earnings surprise has a positive effect on post-earnings announcement drift among non-financial LQ45 stocks.

### 4.3.2 Earnings Surprise and the Announcement Reaction (H2)

H2 states that the CAR(−1,+1) of D5 is greater than that of D1. In Test A, the mean quarterly spread is **2.51%**, with a median of 2.60%, t = 5.74 and a one-tailed p below 0.001. The Newey-West p is also below 0.001, as is the Wilcoxon p. The spread is positive in 30 of the 40 quarters. In Test B, **α₁ = 2.85%**, with t = 7.76 and a one-tailed p below 0.001 (Table 4.4). Table 4.3 also shows that the announcement return rises monotonically from D1 (−1.25%) to D5 (+1.26%), and the D1, D2, D4 and D5 averages each differ from zero at the 1% level. **H2 is supported.**

As planned in Section 3.2.4b, this result is also a criterion-validity check. The surprise measure is strongly related to the price response at the announcement, so SUE based on seasonal EPS changes captures news that IDX investors treat as value-relevant.

### 4.3.3 Direction of the Drift (H3a and H3b)

H3 tests each side of the drift separately.

- **H3a (D5 > 0).** The mean quarterly CAR(+2,+61) of D5 is **+2.75%**, with a median of 3.17%, t = 2.07 and a one-tailed p of 0.023. The Newey-West p is 0.034 and the Wilcoxon p is 0.046. D5 has a positive 60-day drift in 25 of the 40 quarters. **H3a is supported.**
- **H3b (D1 < 0).** The mean quarterly CAR(+2,+61) of D1 is **−0.34%**, but the median is positive (+0.32%). The test gives t = −0.29 and a one-tailed p of 0.388. The Newey-West p is 0.392 and the Wilcoxon p is 0.455. D1 has a negative drift in only 18 of the 40 quarters. **H3b is not supported.**

The PEAD spread found for H1 therefore comes almost entirely from the long side: the D5 drift of 2.75% accounts for about 89% of the 3.09% spread.

### 4.3.4 Summary of Hypothesis Tests

**Table 4.5. Summary of Hypothesis Testing Results**

| Hypothesis | Test statistic | Estimate | One-tailed p | Decision (α = 0.05) |
|---|---|---:|---:|---|
| H1: SUE → CAR(+2,+61) | Mean D5 − D1 spread | 3.09% | 0.013 | Supported |
| | α₁ in Equation (6) | 2.56% | 0.019 | |
| H2: SUE → CAR(−1,+1) | Mean D5 − D1 spread | 2.51% | < 0.001 | Supported |
| | α₁ in Equation (6) | 2.85% | < 0.001 | |
| H3a: D5 CAR(+2,+61) > 0 | Mean D5 CAR | 2.75% | 0.023 | Supported |
| H3b: D1 CAR(+2,+61) < 0 | Mean D1 CAR | −0.34% | 0.388 | Not supported |

Source: Processed by the author (2026).

## 4.4 Robustness Checks

Table 4.6 reports the robustness checks planned in Table 3.8. Each check re-runs the H1 tests with one measurement choice changed.

**Table 4.6. Robustness Checks for H1**

| Check | Quarters | Mean spread | t (p) | NW p | Wilcoxon p | α₁ (Eq. 6) | t (p) | Conclusion |
|---|---:|---:|---|---:|---:|---:|---|---|
| Main (IHSG, quintiles, 60-day) | 40 | 3.09% | 2.30 (0.013) | 0.016 | 0.024 | 2.56% | 2.12 (0.019) | Supported |
| LQ45 index as benchmark | 40 | 3.29% | 2.40 (0.011) | 0.013 | 0.017 | 2.75% | 2.30 (0.012) | Supported |
| Terciles instead of quintiles | 40 | 1.14% | 1.12 (0.135) | 0.100 | 0.157 | 1.19% | 1.18 (0.120) | Not supported |
| 30-day window, CAR(+2,+31) | 40 | 1.89% | 1.84 (0.036) | 0.027 | 0.037 | 1.46% | 1.67 (0.049) | Supported |
| Excluding 2020 quarters | 36 | 2.95% | 2.03 (0.025) | 0.031 | 0.041 | 2.52% | 1.93 (0.029) | Supported |

Source: Processed by the author (2026). All p-values are one-tailed. For Equation (6), N = 1,488 (1,338 when 2020 is excluded) and 78 firm clusters.

**Benchmark.** Replacing the IHSG with the LQ45 index raises the spread slightly, to 3.29%, and α₁ to 2.75%. The drift is not caused by the difference between large-cap LQ45 stocks and the broad market index.

**Median and Wilcoxon.** The median quarterly spread (3.39%) is higher than the mean (3.09%), and the Wilcoxon test is significant (p = 0.024). The result is not driven by a few extreme quarters. The same holds for H2 (median 2.60%; p < 0.001) and H3a (median 3.17%; p = 0.046). For H3b, the median of D1 has the wrong sign (+0.32%).

**30-day window.** By day +31 the spread is 1.89% (p = 0.036). This is about 61% of the 60-day spread, so the drift builds up over the whole quarter rather than ending after the first month. The regression estimate for this window is only marginally significant (α₁ = 1.46%; p = 0.049).

**Excluding 2020.** Dropping the four COVID-19 quarters leaves the spread almost unchanged at 2.95% (p = 0.025). The result does not depend on the 2020 crash and recovery.

**Terciles.** With terciles the spread falls to 1.14% and is not significant (p = 0.135; α₁ p = 0.120). Separately, the top tercile T3 earns +1.42% (p = 0.114) and the bottom tercile T1 earns +0.28% (wrong sign; source `ch4_tercile_sides.csv`). This check failed. The likely reason is the pattern in Table 4.3. The drift is concentrated in the extreme top quintile, and D4 shows no drift (+0.71%; t = 0.52). The top tercile of about 12–13 stocks combines D5 with stocks from D4, which dilutes the D5 effect. Expanding the bottom group adds nothing, because D1 has no drift either. The tercile result therefore narrows the interpretation of H1: the drift applies to the largest positive surprises rather than to earnings surprise in general.

**Supplementary 2026 check.** Table 3.8 also planned a descriptive look at Q1–Q3 2026 announcements. It was omitted because announcements for Q2 and Q3 2026 did not yet have a complete +61 trading-day post-announcement window at the time of analysis, and a single quarter is too few for a meaningful comparison (Section 5.4g).

**Stability over time.** As a further descriptive check, Table 4.7 reports the average D5 − D1 spread by calendar year.

**Table 4.7. Mean Quarterly D5 − D1 Spread by Year (%)**

| Year | CAR(−1,+1) | Quarters > 0 | CAR(+2,+61) | Quarters > 0 |
|---|---:|---:|---:|---:|
| 2016 | 1.42 | 2/4 | −1.28 | 2/4 |
| 2017 | −0.01 | 1/4 | −4.91 | 0/4 |
| 2018 | 1.47 | 2/4 | 6.34 | 3/4 |
| 2019 | 4.31 | 4/4 | 4.28 | 4/4 |
| 2020 | 3.01 | 4/4 | 4.38 | 3/4 |
| 2021 | 1.99 | 3/4 | 9.64 | 3/4 |
| 2022 | 1.59 | 4/4 | 1.99 | 2/4 |
| 2023 | 2.36 | 2/4 | 7.35 | 4/4 |
| 2024 | 4.45 | 4/4 | 2.20 | 3/4 |
| 2025 | 4.53 | 4/4 | 0.94 | 2/4 |

Source: Processed by the author (2026); `ch4_spread_by_year.csv`.

The 60-day spread is negative in 2016 and 2017 and positive in every year from 2018 to 2025. The announcement spread is positive in every year except 2017 and is largest in 2019 and 2024–2025. Each yearly figure is based on only four quarters, so Table 4.7 is descriptive and not a formal test of a structural break.

## 4.5 Discussion

### 4.5.1 Existence of PEAD Among Liquid Indonesian Stocks

The main finding is that earnings surprise predicts abnormal returns over the 60 trading days after the announcement, even among the most liquid non-financial stocks on the IDX. Under the semi-strong form of the efficient market hypothesis (Fama, 1970), the earnings surprise should be fully priced by day +1. The significant drift from day +2 to day +61 therefore rejects the null expectation stated in Section 2.2.1. The result is in line with the underreaction explanation (Barberis et al., 1998; Bernard & Thomas, 1990). Prices respond correctly in direction at the announcement (H2) but not fully in size, and the remaining adjustment occurs over the following quarter. This agrees with the Indonesian whole-market evidence of Nainggolan (2025), who finds significant abnormal returns in the first week after annual earnings releases and drift of up to 30 days, and with the delayed responses reported by Wijayana and Achjari (2020) and Ramdhani (2021). The present study extends that evidence to quarterly earnings, to the LQ45 segment, and to the 2016–2025 period.

The finding is especially informative because of where it was obtained. Limits-to-arbitrage theory predicts that drift is smallest where trading is cheapest (Shleifer & Vishny, 1997). In the United States, the long-short PEAD return is 0.24% per month in the most liquid stocks and 1.79% per month in the most illiquid stocks (Chordia et al., 2009). LQ45 stocks are the IDX segment where this theory predicts the weakest drift, so a significant spread there indicates that underreaction in Indonesia is not limited to thinly traded stocks. This answers the tradability gap identified in Section 2.1.9.

### 4.5.2 Comparison with Vietnam

Table 4.8 compares the results with the design study, Ho et al. (2024).

**Table 4.8. Comparison with Ho et al. (2024)**

| | This study (IDX, LQ45 non-financial) | Ho et al. (2024) (Vietnam, all non-financial) |
|---|---|---|
| Period, observations | 2016–2025; 1,488\* firm-quarters, 78 firms | 2009–2020; 20,491 firm-quarters, 646 firms |
| Abnormal return | Stock − IHSG (LQ45 index in robustness) | Size-adjusted (market index in robustness) |
| D5 − D1, CAR(−1,+1) | 2.51% | 3.0% |
| D5 − D1, CAR(+2,+31) | 1.89% | 3.7% |
| D5 − D1, CAR(+2,+61) | 3.09% | 6.5% |
| D5 / D1, CAR(+2,+61) | +2.75% / −0.34% | +3.7% / −2.8% |

Source: This study; Ho et al. (2024, Table 4, Table 1 and Section 6.2).

The announcement reactions are of similar size: 2.51% in this study against 3.0% in Vietnam. The 60-day drift on the IDX is about half the Vietnamese figure: 3.09% against 6.5%. Two differences in the samples are consistent with a smaller drift. First, the LQ45 sample contains only the largest and most liquid stocks, and Ho et al. (2024, Section 6.5.1) themselves find that the Vietnamese spread falls from 7.7% for small firms to 5.0% for large firms, although that difference is not significant. Second, the Indonesian D1 portfolio does not drift, while the Vietnamese D1 earns −2.8%. Almost all of the gap between the two markets comes from the bad-news side: the D5 drifts are close (+2.75% against +3.7%), but the D1 drifts are not. The comparison should be read with care because the benchmark adjustments differ (market-adjusted here, size-adjusted in Ho et al.) and the periods only partly overlap.

### 4.5.3 Asymmetric Drift: Good News Is Underreacted, Bad News Is Not

The rejection of H3b is the most distinctive result. Underreaction theory, as set out in Section 2.3.3, predicts drift on both sides. In the LQ45 data, bad news is priced quickly. D1 loses 1.25% in the three days around the announcement (t = −3.92), then shows no further decline, and its path in Figure 4.1 partly recovers after day +12. Good news is priced slowly. D5 gains 1.26% at the announcement and then more than twice as much (2.75%) over the next 60 days. Positive surprises are therefore underreacted to, while negative surprises are fully priced at the announcement or slightly overreacted to.

Several explanations are possible. This study's design cannot tell them apart, so they are offered as interpretations to be tested in future work:

- **Asymmetric distraction and buying constraints.** Hirshleifer et al. (2009) find that competing same-day announcements significantly weaken the announcement reaction and strengthen post-announcement drift for positive earnings surprises, whereas their effect on negative earnings surprises is statistically insignificant. They link this asymmetry to attention-driven individual buying: individual investors can buy any stock across the market when extreme news draws attention, whereas non-short-selling sales are restricted to current shareholders. Distraction therefore mutes initial buying on good news and leaves more upward adjustment for subsequent weeks, while bad news in closely watched LQ45 stocks is sold promptly by existing holders.
- **Conservatism and directional institutional trading.** Under conservatism (Barberis et al., 1998), investors who expect mean-reverting earnings update their beliefs too slowly when a firm reports a strong positive surprise, incorporating the trend only as further information arrives. Emerging-market trading dynamics can reinforce this one-sidedness: Cai et al. (2021) report that institutional herding-driven PEAD in China is concentrated among firms with positive earnings surprises, whereas institutional ownership reduces drift in the lowest-surprise quintile when short sales are constrained.
- **Trading constraints do not explain the absence of negative drift.** Standard limits-to-arbitrage arguments predict that short-sale restrictions and tight downside price limits impede arbitrageurs from pricing bad news, which would make negative drift at least as large as positive drift (Bernard & Thomas, 1989). From March 2020 onward, the IDX and OJK suspended short selling and imposed an asymmetric lower auto-rejection (*auto reject bawah*, ARB) limit—tightened to 7% while upper limits remained at 20%–35%—to curb panic selling, significantly altering LQ45 liquidity and trading volume (Frensidy, 2021; Pramana et al., 2023). Yet D1 averages a three-day announcement return of −1.25%—well within a single day's ARB floor—followed by zero downward drift (−0.34%, p = 0.388). Downside trading restrictions therefore did not delay the pricing of negative earnings news in LQ45.

Whatever the mechanism, the practical meaning of the PEAD spread on the IDX differs from the US and Vietnamese pattern. The spread reflects continued outperformance of the strongest positive surprises rather than a symmetric long-short anomaly.

### 4.5.4 The Information Environment and Time Variation

The drift appears from 2018 onward (Table 4.7) and survives the exclusion of 2020 (Table 4.6). Both the announcement and the drift spreads are large in the most recent years. This timing coincides with the rapid expansion of retail participation on the IDX after 2019: official depository records show that total capital-market Single Investor Identification (SID) accounts grew more than eightfold from 2.48 million at the end of 2019 to 14.87 million in 2024 and 20.35 million by the end of December 2025, while equity and other securities (C-BEST) accounts rose from 1.10 million to 8.60 million, 99.73% of which belong to individual investors (Irawati, 2025; Kustodian Sentral Efek Indonesia [KSEI], 2021, 2025). Section 2.2.3 identified a rapidly growing individual investor base as a likely source of limited attention. With only four quarters per year, the study cannot show a formal link. The result is still consistent with the information-environment view in Section 2.2.5: a market whose transparency is under international scrutiny (MSCI, 2026) shows slow incorporation of public earnings news even in its most visible stocks. Hung et al. (2015) find that PEAD declines after reporting quality improves. By the same reasoning, better disclosure and investor attention to the leading IDX firms would be expected to shrink the drift found here.

### 4.5.5 Economic Significance

A 3.09% abnormal return difference over roughly three months is economically meaningful, but it is a gross, paper return before costs. Chordia et al. (2009) find that transaction costs absorb 66% to 100% of PEAD profits in the United States, although mostly in illiquid stocks. Because the drift comes from the long side, a long-only position in D5 would capture most of it without short selling. The study's ethics principle (Section 3.6.1d) still applies: these are historical return patterns, not recommendations to trade specific stocks. Transaction costs, price limits and the small number of stocks per quintile mean that the gross spread should not be read as an achievable trading profit.

### 4.5.6 Summary of the Discussion

The answers to the research questions in Table 1.3 are:

1. Earnings surprise has a positive and significant effect on CAR(+2,+61). PEAD exists among non-financial LQ45 stocks (H1).
2. Earnings surprise has a positive and significant effect on CAR(−1,+1). The market reacts in the direction of the surprise within three days (H2).
3. The drift follows the surprise only on the positive side. D5 drifts upward (H3a), but D1 does not drift downward (H3b), so the drift is asymmetric.

The findings are robust to the benchmark, the 30-day window, outliers and the COVID-19 period, but not to coarser tercile portfolios, which shows that the effect is concentrated in the most extreme positive surprises.
