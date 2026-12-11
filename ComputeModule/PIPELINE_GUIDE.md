# LQ45 PEAD Compute Pipeline Guide

Plain-English guide to how the Python compute pipeline works, how each script maps to your thesis proposal (Chapters I–III), and where to edit things if you need to change a parameter or present the methodology.

---

## 1. End-to-End Compute Flow

```mermaid
flowchart TD
    A["LQ45 Constituent Crosstable List/<br/>lq45_constituents.csv"] --> S1["step1_universe.py<br/>Expand 2016–2025 quarters<br/>Drop financial-sector firms"]
    S1 --> S2["step2_fetch_prices.py<br/>Download .JK stocks, ^JKSE, ^JKLQ45<br/>into JKSE DATA/"]
    B["LQ45 Constituent Crosstable List/<br/>quarterly_eps.csv"] --> S3["step3_build_sue.py<br/>Discrete EPS (Eq. 1) + 8Q check<br/>SUE (Eq. 2) + 1%/99% winsorize<br/>Quarterly quintiles (SUER) & terciles"]
    S1 --> S3
    S2 --> C["JKSE DATA/<br/>daily_prices.csv, ihsg_daily.csv,<br/>lq45_index_daily.csv"]
    C --> S3
    S3 --> S4["step4_build_car.py<br/>Align Day 0 (after-hours -> next day)<br/>Daily AR (Eq. 3) & CAR (Eq. 4)<br/>(-1,+1), (+2,+31), (+2,+61) + winsorize"]
    C --> S4
    S4 --> S5["step5_analysis.py<br/>Descriptives & CAR path plot<br/>Test A: Portfolio t-test, NW, Wilcoxon<br/>Test B: Pooled OLS + Qtr FE + Firm-Cluster SE<br/>Table 3.8 Robustness checks"]
    S5 --> OUT["ComputeModule/outputs/<br/>CSV tables + PNG drift plot"]
```

---

## 2. Inputs You Need (and Exact Columns)

Copy the `*_template.csv` files and remove `_template` from the filenames once filled.

### Folder: `LQ45 Constituent Crosstable List/`
1. **`lq45_constituents.csv`** — Historical LQ45 review lists (Feb & Aug reviews, 2016–2025) to avoid survivorship bias (Table 3.6):
   - `ticker`: 4-letter IDX code (e.g., `TLKM`, `ASII`; `.JK` is stripped automatically).
   - `review_period`: Label (e.g., `2016-Feb`).
   - `effective_start`, `effective_end`: Dates (`YYYY-MM-DD`) when the constituent list is active.
   - `sector`: Industry/sector name.
   - `is_financial`: `true`/`false` (or `1`/`0`). If left blank, `step1_universe.py` auto-detects financial firms from `sector` using keywords in `config.py`.

2. **`quarterly_eps.csv`** — Financial statement EPS & IDX disclosure dates (include 2014–2015 so 2016 Q1 has 8 consecutive quarters and `t−4` baseline):
   - `ticker`: 4-letter IDX code.
   - `fiscal_year`, `fiscal_quarter`: Integer (`2015..2025`, `1..4`).
   - `eps_ytd`: Cumulative year-to-date EPS from IDX interim reports.
   - `eps_discrete`: Leave blank if you only have `eps_ytd`; `step3_build_sue.py` derives it via Eq. (1). If already discrete, fill this in and it takes priority.
   - `announcement_date`: First IDX publication date (`YYYY-MM-DD`).
   - `announcement_after_close`: `true` if published after IDX market close (shifts Day 0 to the next trading day), else `false`.
   - `adj_factor`: Corporate action split/bonus adjustment factor applied to `EPS_{t-4}` (`eps_t4_adj = eps_t4_raw / adj_factor`). Use `1.0` if your EPS series is already split-adjusted.

### Folder: `JKSE DATA/`
Populated automatically by `step2_fetch_prices.py` (or filled manually from Bloomberg/Refinitiv/IDX):
- **`daily_prices.csv`**: `date,ticker,adj_close`
- **`ihsg_daily.csv`**: `date,adj_close` (main benchmark)
- **`lq45_index_daily.csv`**: `date,adj_close` (optional; enables the LQ45 benchmark robustness check in Table 3.8)

---

## 3. Step-by-Step Script Breakdown

| Script | Proposal Reference | What It Does |
|---|---|---|
| `config.py` | Sections 1.4.1, 3.2–3.5 | Central settings: folder paths, `2016–2025` range, event windows, `1%/99%` winsorization, `α = 0.05`, and financial-sector filter keywords. |
| `step1_universe.py` | Section 3.3, Table 3.4 Steps 1–2 | Maps each quarter end (Q1 2016 – Q4 2025) to active LQ45 constituents, drops financial firms, and logs Steps 1–2 counts. |
| `step2_fetch_prices.py` | Table 3.5 | Downloads daily adjusted close prices for all non-financial LQ45 tickers (`<TICKER>.JK`), IHSG (`^JKSE`), and LQ45 (`^JKLQ45`) via `yfinance`. |
| `step3_build_sue.py` | Eq. (1)–(2), Section 3.5.1, Table 3.4 Step 3 | Converts YTD EPS to discrete quarterly EPS, checks Q1+Q2+Q3+Q4 = annual YTD EPS, drops firm-quarters lacking 8 consecutive quarters, computes `SUE = (EPS_t − EPS_{t-4}) / P_t`, winsorizes at 1%/99%, and ranks each quarter into quintiles (`SUER` 1–5, `SUER' = (SUER−1)/4`) and terciles (`1–3`). |
| `step4_build_car.py` | Eq. (3)–(4), Table 3.4 Step 4 | Aligns Day 0 on the trading calendar, computes daily `AR = R_stock − R_bench`, sums `CAR(−1,+1)`, `CAR(+2,+31)`, and `CAR(+2,+61)` for IHSG and LQ45 benchmarks, drops incomplete `(-1,+61)` windows, winsorizes CARs at 1%/99%, and builds the day `−1..+61` quintile path. |
| `step5_analysis.py` | Eq. (5)–(6), Sections 3.5.2–3.5.4, Tables 3.7–3.8 | Computes descriptives, Test A (one-tailed portfolio t-test + Newey-West HAC SE + Wilcoxon signed-rank on ~40 quarterly spreads), Test B (pooled OLS `CAR ~ SUER' + Quarter FE` with firm-clustered SEs), all Table 3.8 robustness checks, and saves `car_quintile_paths.png`. |
| `run_pipeline.py` | Figure 3.1 | Runs Steps 1, 3, 4, and 5 in sequence and prints summary tables to the terminal. Supports `--smoke-test` to verify logic on synthetic data. |

> **Note on `statsmodels` & `matplotlib`:** `step5_analysis.py` uses `statsmodels` for Newey-West HAC and firm-clustered OLS when installed, and falls back to exact `numpy`/`scipy` formulas if `statsmodels` is not installed. Installing `matplotlib` enables automatic saving of `car_quintile_paths.png`.

---

## 4. Data Acquisition Protocol (Mandatory for All Pulls)

All data collection in this repository must follow this protocol so that every dataset is reproducible, auditable for Chapter III (Section 3.2.4d–e & Table 3.5), and safe from silent overwrites:

1. **Sanctioned sources only:** Use only official/documented public feeds (`yfinance` for IDX daily prices & indices, official IDX announcements/financial statements, or licensed university terminals such as Bloomberg/Refinitiv/TICMI). Never use undocumented private APIs or bypass authentication.
2. **Scripted pulls with explicit date bounds:** Run all programmatic downloads via versioned scripts in `ComputeModule/` with explicit `--start` and `--end` dates (never hardcode "today" implicitly).
3. **Standardized adjustment & formatting:**
   - Daily prices and indices pulled via `yfinance` must use `auto_adjust=True` (corporate-action & dividend adjusted), timezone-naive ISO dates (`YYYY-MM-DD`), sorted ascending by `(ticker, date)` or `date`, with `NaN` rows dropped.
   - Stock tickers are stored without the `.JK` suffix in CSVs (`TLKM`, `ASII`); `step2_fetch_prices.py` appends `.JK` automatically when querying Yahoo Finance.
4. **Template-safe & non-destructive writes:** Never edit `*_template.csv`. Write real data to the matching non-template filename (`ihsg_daily.csv`, `lq45_index_daily.csv`, `daily_prices.csv`, `lq45_constituents.csv`, `quarterly_eps.csv`). Use `--indices-only` when pulling benchmarks before `lq45_constituents.csv` exists so `daily_prices.csv` is not overwritten.
5. **Post-pull verification & logging:** Immediately after every pull, verify (a) row count, (b) first and last date, and (c) failed/missing tickers, then append an entry to the **Data Pull Log** below.
6. **Raw vs. computed separation:** Raw inputs stay in `JKSE DATA/` and `LQ45 Constituent Crosstable List/`; all cleaned, winsorized, and statistical outputs go exclusively to `ComputeModule/outputs/`.

### Data Pull Log

| Date (WIB) | Source / Method | Command / Script | Output File(s) | Rows | Date Span | Notes |
|---|---|---|---|---:|---|---|
| 2026-12-05 | Yahoo Finance (`yfinance`, `auto_adjust=True`) | `python step2_fetch_prices.py --indices-only --start 2015-01-01 --end 2026-12-05` | `JKSE DATA/ihsg_daily.csv` (`^JKSE`) | 2,884 | `2015-01-02` → `2026-12-04` | Main market benchmark |
| 2026-12-05 | Yahoo Finance (`yfinance`, `auto_adjust=True`) | `python step2_fetch_prices.py --indices-only --start 2015-01-01 --end 2026-12-05` | `JKSE DATA/lq45_index_daily.csv` (`^JKLQ45`) | 2,884 | `2015-01-02` → `2026-12-04` | Robustness benchmark (Table 3.8) |
| 2026-12-06 | Official IDX announcements (`idx.co.id`), Kontan/Sinarmas summaries, `id.wikipedia.org` revisions | `python build_lq45_csv.py` | `LQ45 Constituent Crosstable List/lq45_constituents.csv` & `lq45_crosstable_2016_2025.csv` | 1,080 (24 periods × 45) | `2016-02-01` → `2026-01-30` | 93 unique tickers (11 financial, 82 non-financial); 1,800 → 1,550 non-financial firm-quarters |
| 2026-12-06 | Yahoo Finance (`yfinance`, `auto_adjust=True`) | `python step2_fetch_prices.py --start 2015-01-01 --end 2026-12-05` | `JKSE DATA/daily_prices.csv` | 206,631 (78/82 tickers) | `2015-01-02` → `2026-12-04` | 4 failed (delisted/suspended on Yahoo): `MYRX`, `SRIL`, `TRAM`, `WSKT`\* |
| 2026-12-06 | Yahoo Finance (`yfinance` `get_earnings_dates(limit=100)` + `IDR=X` FX) | `python build_eps_manifest.py --batches 8; python step2b_fetch_eps_yfinance.py; python export_gap_batches.py --export` | `eps_target_manifest.csv`, `eps_baseline_yfinance.csv`, `eps_yfinance_raw.csv`, `eps_gaps_report.csv`, `batches/batch_1..8_gaps.csv` | 1,772 baseline (1,173/2,156 manifest; 871/1,498 in-universe) | `2012Q1` → `2026Q1` | 59/78 tickers covered; 983 manifest gap rows exported into 8 balanced batches (128 dates pre-filled); `validate_eps_batch.py` PASS |
| 2026-12-06 | StockAnalysis (`stockanalysis.com` quarterly Income Statement IDR + USD `NI/Shares × IDR=X`) + official IDX (`idx.co.id` 2022–2025 submission timestamps) | `python ingest_stockanalysis_eps.py; python ingest_idx_dates.py; python export_gap_batches.py --merge` | `LQ45 Constituent Crosstable List/quarterly_eps.csv` (+ `batches/batch_1..8_filled.csv`, `sa_wave_1a..1e.csv`, `sa_usd_2a..2b.csv`, `idx_dates_2022..2025.csv`) | 2,131 merged (1,532/2,156 = 71.06% manifest; 1,127/1,498 = 75.23% in-universe) | `2012Q1` → `2026Q1` | 70/78 tickers covered; `0` implausible dates, `0` reconciliation issues; `run_pipeline.py` ran cleanly (`848` final firm-quarters across `62` firms, `40` quarters); `624` pre-2021Q4 gap rows remain |
| 2026-12-06 | Investing.com (`investing.com` historical earnings across 52 gap tickers, USD/FX & `yfinance`-split normalized) | `python ingest_investing_eps.py; python export_gap_batches.py --merge; python run_pipeline.py` | `LQ45 Constituent Crosstable List/quarterly_eps.csv` (+ `batches/inv_batch_1..6.csv`, `investing_2014_2024_normalized.csv`) | 2,491 merged (1,892/2,156 = 87.76% manifest; 1,384/1,498 = 92.39% in-universe) | `2012Q1` → `2026Q1` | 76/78 tickers covered; `0` implausible dates, `0` reconciliation issues; `run_pipeline.py` ran cleanly (**`1,151` final firm-quarters** across `70` firms, `40` quarters); `264` manifest rows (`114` in-universe) remain |
| 2026-12-06 | Official issuer IR / Annual Reports (`alamtri.com`, `vale.com`, `idx.co.id`, `akr.co.id`, `scm.co.id`, `wika.co.id`, `ptpp.co.id`, `alamsuterarealty.co.id`, `indofoodcbp.com`) + StockAnalysis Annual (`2021–2023`) | `python ingest_ir_sniper_eps.py; python export_gap_batches.py --merge; python run_pipeline.py` | `LQ45 Constituent Crosstable List/quarterly_eps.csv` (+ `batches/ir_sniper_recoveries.csv`, `ComputeModule/outputs/car_quintile_paths.png`) | 2,520 merged (1,921/2,156 = 89.10% manifest; 1,404/1,498 = 93.72% in-universe) | `2012Q1` → `2026Q1` | `+32` high-impact sniper rows unlocked `+109` final firm-quarters (**`1,260` final firm-quarters** across `73` firms, `40` quarters); `0` implausible dates, `0` reconciliation issues; `car_quintile_paths.png` generated; `235` manifest rows (`94` in-universe) remain |
| 2026-12-06 | Phase 3D Parallel IR Snipers (6 agents across all 30 remaining gap tickers: `TPIA`, `BRPT`, `INKP`, `TKIM`, `MEDC`, `MDKA`, `INDY`, `BUMI`, `INDF`, `LSIP`, `HMSP`, `ADRO`, `ANTM`, `ADHI`, `SSMS`, `ELSA`, `PPRO`, `MPPA`, `SILO`, `WSBP`, `SCMA`, `AKRA`, `WIKA`, `PTPP`, `BMTR`, `BKSL`, `ITMG`, `ESSA`, `HRUM`) | `python ingest_sniper_3d.py; python export_gap_batches.py --merge; python run_pipeline.py` | `LQ45 Constituent Crosstable List/quarterly_eps.csv` (+ `batches/sniper_3d_1..6.csv`, `sniper_3d_consolidated.csv`, `ComputeModule/outputs/*`) | 2,692 merged (2,093/2,156 = **97.08%** manifest; 1,456/1,498 = **97.20%** in-universe) | `2012Q1` → `2026Q1` | **`78/78` active tickers covered (100%)**; `+199` EPS & `+96` verified dates; `0` implausible dates, `0` reconciliation issues; **`1,364` final firm-quarters** across `75` firms & `40` quarters (`H1` Test A `p=0.023`, Test B `p=0.015`, `H2` `p<1e-7`, `H3a` `p=0.021`); only `63` manifest rows (`42` in-universe) remain |
| 2026-12-06 | Phase 3E Tier 1 + Tier 2 Parallel Recovery (5 agents across all 17 remaining active gap tickers) + direct `idx.co.id` `GetFinancialReport` timestamps & cover-letter PDFs (`INKP` `2019Q1–Q3, 2020Q2–Q3`; `TKIM` `2019Q1`) + Table 3.4 Step 3 vs. Step 4 accounting fix | `python ingest_sniper_3e.py; python export_gap_batches.py --merge; python run_pipeline.py` | `LQ45 Constituent Crosstable List/quarterly_eps.csv` (+ `batches/sniper_3e_consolidated.csv`, `ComputeModule/outputs/*`) | 2,751 merged (2,152/2,156 = **99.81%** manifest; 1,496/1,498 = **99.87%** in-universe) | `2012Q1` → `2026Q1` | `+29` new EPS, `1` EPS override (`WIKA 2016Q2` = `30.11`), `+39` verified dates (incl. 6 official IDX 2019–2020 timestamps with after-close flags), `+19` lag placeholders; `0` implausible dates, `0` reconciliation issues; **`1,488` final firm-quarters** (`99.33%` of active universe) across **`78/78` active firms** & `40` quarters (Table 3.4: Step 3 `-10`, Step 4 `-52`\*); `H1` Test A `+3.09%` (`t=2.30`, `p=0.013`, NW `p=0.016`), Test B `+2.56%` (`t=2.12`, `p=0.019`) |

> **\*Draft-Only Disclaimer (Delisted/Suspended Tickers):** For the **draft** analysis only, this pipeline follows Ho et al. (2024, Table 1) by allowing `step4_build_car.py` to drop the 4 delisted/suspended tickers lacking Yahoo Finance daily price feeds (`MYRX`: 10, `SRIL`: 20, `TRAM`: 2, `WSKT`: 20 — **52 of 1,550** non-financial firm-quarters, **3.35%**) under **Table 3.4 Step 4**. Every draft Table 3.4 and Chapter IV methodology/results discussion **must carry an asterisk (`*`) and disclaimer** noting that these 4 tickers are excluded due to Yahoo Finance coverage (a minor survivorship-bias caveat relative to Table 3.6) and should be backfilled from Bloomberg/Refinitiv/TICMI/IDX for the final version if accessible.

---

## 5. How to Run It

Open PowerShell in `ComputeModule/`:

```powershell
# 1. (Recommended) Install optional/full dependencies
pip install -r requirements.txt

# 2. Verify the pipeline on synthetic dummy data (writes to outputs/_smoke_test/)
python run_pipeline.py --smoke-test

# 3a. Download IHSG (^JKSE) and LQ45 (^JKLQ45) indices only (no constituent list needed yet)
python step2_fetch_prices.py --indices-only --start 2015-01-01 --end 2026-12-05

# 3b. Once lq45_constituents.csv is ready, download daily stock prices + IHSG + LQ45
python step2_fetch_prices.py --start 2015-01-01 --end 2026-12-05

# 4. Once quarterly_eps.csv is also ready, run the full real analysis
python run_pipeline.py

# 5. Export supplementary Chapter IV tables (read-only; uses outputs/analysis_dataset.csv)
python export_ch4_tables.py
```

---

## 6. Output Files -> Chapter IV Mapping

All outputs are written to `ComputeModule/outputs/`:

| Output File | Use in Thesis (Chapter IV) |
|---|---|
| `table_3_4_sample_selection.csv` | Completes **Table 3.4** (Sample Selection Procedure). **Must include `*` + draft-only disclaimer** for the 4 delisted/suspended tickers (`MYRX`, `SRIL`, `TRAM`, `WSKT`; 52 firm-quarters, 3.35%) dropped in Step 4 due to Yahoo Finance unavailability. |
| `descriptives.csv` | Descriptive statistics table (overall & by quintile D1–D5). |
| `quintile_counts_per_quarter.csv` | Stocks per quintile per quarter (Section 3.5.2). |
| `car_quintile_paths.png` | Average `CAR(−1,+61)` drift path chart for D1–D5 (Section 3.5.2). |
| `test_a_portfolio.csv` | **Test A** results for H1 (`CAR(+2,+61)` spread), H2 (`CAR(−1,+1)` spread), H3a (D5 > 0), and H3b (D1 < 0), including Newey-West and Wilcoxon p-values. |
| `quarterly_spreads_60d.csv`, `quarterly_spreads_3d.csv` | Quarter-by-quarter quintile means and D5−D1 spreads (for appendices or time-series plots). |
| `test_b_regression.csv` | **Test B** pooled OLS (`Eq. 6`) results for H1 and H2 (`α1`, firm-clustered SE, one-tailed p-value, R²). |
| `robustness_portfolio.csv`, `robustness_regression.csv` | **Table 3.8** robustness checks (LQ45 benchmark, terciles, 30-day window, excluding 2020). |
| `analysis_dataset.csv` | Cleaned firm-quarter dataset (for archiving as thesis appendix, Section 3.2.4e). |
| `ch4_quintile_portfolio_means.csv` | From `export_ch4_tables.py`: time-series mean of quarterly D1–D5 and D5−D1 CARs for all three windows (two-tailed t, positive-quarter counts) → **Table 4.3**. |
| `ch4_spread_by_year.csv` | From `export_ch4_tables.py`: mean quarterly D5−D1 spread per calendar year (3-day & 60-day) → **Table 4.7**. |
| `ch4_tercile_sides.csv` | From `export_ch4_tables.py`: T3 > 0, T1 < 0, and T3−T1 tests supporting the tercile robustness discussion (Section 4.4). |
| `ch4_sample_profile.csv` | From `export_ch4_tables.py`: sample composition facts (firm-quarters per quarter, quarters per firm, surprise signs, after-close count, winsorized counts) → **Section 4.1–4.2**. |
| `eps_reconciliation_issues.csv` | Only created if derived `Q1+Q2+Q3+Q4 != Q4 YTD` for any firm-year (data QC check, Section 3.5.1b). |

---

## 7. Quick "How to Modify" Cheat Sheet

If your supervisor asks for a change during revision or defense:

- **Change study years (e.g., 2018–2025):** Edit `START_YEAR` and `END_YEAR` in `config.py`.
- **Change event windows (e.g., `(+2,+45)` or `(-2,+2)`):** Edit the `WINDOWS` dictionary in `config.py`.
- **Change winsorization (e.g., 2.5%/97.5% or turn off):** Edit `WINSOR_LOWER` and `WINSOR_UPPER` in `config.py` (set `0.0` and `1.0` to disable).
- **Change financial-sector exclusion rules:** Edit `FINANCIAL_SECTOR_KEYWORDS` in `config.py` or set `is_financial` explicitly in `lq45_constituents.csv`.
- **Switch to two-tailed p-values:** In `step5_analysis.py`, multiply `_one_tailed_p_from_t(...)` by 2 (capped at 1.0) or pass `alternative="two-sided"` to `stats.wilcoxon`.
- **Add control variables to Eq. (6) (e.g., firm size or liquidity):** Add the columns to `X_df` inside `run_regression_test()` in `step5_analysis.py`.

---

## 8. Numeric Precision & Stata/SPSS Parity (Defense Reference)

Why running this pipeline in Python (`pandas` / `scipy` / `statsmodels`) is **1:1 equivalent to Stata** and does **not** suffer from floating-point precision discrepancies (per Section 3.5.5 of the proposal):

### Floating-Point Precision (Not Significant)
- **Python (`numpy`/`pandas`/`statsmodels`)** and **SPSS** both store and compute all numeric values in **IEEE 754 64-bit double precision (`float64`, ~15–17 digits)**.
- **Stata** defaults to storing variables as 32-bit `float` (~7 digits), but **promotes all internal calculations to 64-bit `double`**, only rounding back if saved into a `float` variable.
- **Implication:** Any representation difference is at the ~7th decimal place (Stata `float` storage) to ~15th decimal place (`double`), which has **zero effect** on 3–4 decimal thesis tables or `p < 0.05` decisions.

### Estimator Parity Locked in `step5_analysis.py`
| Estimator | Stata Equivalent | `step5_analysis.py` Configuration | Parity |
|---|---|---|---|
| **Test B: Firm-clustered OLS (Eq. 6)** | `regress y x i.quarter, vce(cluster ticker)` | `cov_type="cluster"`, `use_correction=True` (CR1 scaling $\frac{G}{G-1}\frac{N-1}{N-K}$), `use_t=True` ($t(G-1)$) | **1:1 exact match** |
| **Test A: Newey-West HAC SE** | `newey y, lag(L)` | `cov_type="HAC"`, `use_correction=True` ($\frac{N}{N-k}$), `use_t=True` ($t(N-1)$), Bartlett kernel, `maxlags = floor(4*(N/100)^(2/9))` (`L = 3` for `N = 40`) | **1:1 exact match** when Stata uses the same `lag(3)` |
| **Winsorization & Quintiles** | `winsor2` / `xtile` | `pandas.quantile` (linear) + `qcut(rank(method="first"), 5)` | Negligible difference at `N ≈ 1,400–1,550` |
| **Wilcoxon signed-rank** | `signrank` | `scipy.stats.wilcoxon(..., zero_method="wilcox")` | Negligible (~3rd decimal; secondary robustness check only) |

*(Note: Standard SPSS OLS does not natively support Petersen firm-clustered SEs or Newey-West HAC SEs; Python and Stata are the two tools explicitly specified in Section 3.5.5.)*

