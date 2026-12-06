# Agent Instructions & Project Status

Read this before modifying data, running the pipeline, or drafting Chapter IV outputs.

## Mandatory Draft-Only Disclaimer (Delisted/Suspended Tickers)

- **Decision (Draft Only):** Follow Ho et al. (2024, Table 1) by letting `step4_build_car.py` drop the 4 delisted/suspended non-financial LQ45 tickers that failed to download from Yahoo Finance (`yfinance`) under **Table 3.4 Step 4** (*firm-quarters without trading data for CAR(−1,+61)*):
  - `SRIL` (20 firm-quarters), `WSKT` (20), `MYRX` (10), `TRAM` (2) — **52 of 1,550** non-financial firm-quarters (**3.35%**).
- **Required Asterisk (`*`) & Disclaimer:** Whenever generating, presenting, or drafting **Table 3.4**, sample descriptions, or Chapter IV results from this draft dataset, **always attach an asterisk (`*`) and disclaimer**:
  > \*Draft only: Excludes 4 subsequently delisted/suspended LQ45 tickers (`MYRX`, `SRIL`, `TRAM`, `WSKT`; 52 non-financial firm-quarters, 3.35%) due to Yahoo Finance historical price unavailability, following Ho et al. (2024, Table 1) trading-data exclusion. Because Table 3.6 commits to mitigating survivorship bias via historical constituent lists, these 4 tickers should be backfilled from a licensed source (IDX/Bloomberg/Refinitiv/TICMI) for the final version if accessible, or explicitly disclosed as a data-availability limitation.

## Current Status & Next Step

- **Ready:** `lq45_constituents.csv` (2016–2025, 24 reviews), `ihsg_daily.csv`, `lq45_index_daily.csv`, `daily_prices.csv` (78/82 non-financial tickers), `ComputeModule/` pipeline (incl. `car_quintile_paths.png` and fixed Table 3.4 Step 3 vs. Step 4 accounting), `References/` (`29/29`, with `01_Ho_Nguyen_Tran_2024.pdf` as #1 and `27_Sekaran_Bougie_2016.pdf` added from `Research Methods Books/`), and **Phase 0–3E `quarterly_eps.csv` (`2,751` rows across `78/78` = `100%` of active non-financial tickers; `2,152/2,156` = `99.81%` manifest, `1,496/1,498` = `99.87%` in-universe; `0` reconciliation issues, `0` implausible dates, `1` EPS-only lag-continuity row without verified date)**:
  - Populated from `yfinance` (`get_earnings_dates(limit=100)` + `IDR=X`), `stockanalysis.com` (`2021Q4–2025Q4` quarterly + `2021–2023` annual), official `idx.co.id` (`2019–2025` submission timestamps & cover-letter PDFs), `investing.com` (`2014–2021`, split- & FX-normalized), and Phase 3C–3E official issuer IR / Annual Report / dated Indonesian financial press recoveries across all gap tickers.
  - Full `run_pipeline.py` draft run succeeded: **`1,488` final firm-quarters** (`99.33%` of active non-financial universe) across **`78/78` active firms** and all **`40` quarters** (`ComputeModule/outputs/`, including `car_quintile_paths.png`). Table 3.4 attributes `-10` to Step 3 (`GOTO 2022Q3` recent IPO, `SSMS` 9 rows from pre-2019 IDX archive cutoff) and `-52` to Step 4 (the 4 delisted/suspended tickers).
- **Remaining:** Chapter IV–V drafting (with Section 3.2.4d public-data verification marked done, and Table 3.8 Q1–Q3 2026 supplementary check deferred/omitted due to incomplete post-announcement window). Only `4` manifest EPS gaps (`GOTO 2020Q4` pre-IPO, `SSMS 2014Q2/2016Q1/2016Q2`) + `1` unconfirmed announcement date (`SSMS 2016Q4`) remain.
