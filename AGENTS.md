# Agent Instructions & Project Status

Read this before modifying data, running the pipeline, or drafting Chapter IV outputs.

## Mandatory Draft-Only Disclaimer (Delisted/Suspended Tickers)

- **Decision (Draft Only):** Follow Ho et al. (2024, Table 1) by letting `step4_build_car.py` drop the 4 delisted/suspended non-financial LQ45 tickers that failed to download from Yahoo Finance (`yfinance`) under **Table 3.4 Step 4** (*firm-quarters without trading data for CAR(−1,+61)*):
  - `SRIL` (20 firm-quarters), `WSKT` (20), `MYRX` (10), `TRAM` (2) — **52 of 1,550** non-financial firm-quarters (**3.35%**).
- **Required Asterisk (`*`) & Disclaimer:** Whenever generating, presenting, or drafting **Table 3.4**, sample descriptions, or Chapter IV results from this draft dataset, **always attach an asterisk (`*`) and disclaimer**:
  > \*Draft only: Excludes 4 subsequently delisted/suspended LQ45 tickers (`MYRX`, `SRIL`, `TRAM`, `WSKT`; 52 non-financial firm-quarters, 3.35%) due to Yahoo Finance historical price unavailability, following Ho et al. (2024, Table 1) trading-data exclusion. Because Table 3.6 commits to mitigating survivorship bias via historical constituent lists, these 4 tickers should be backfilled from a licensed source (IDX/Bloomberg/Refinitiv/TICMI) for the final version if accessible, or explicitly disclosed as a data-availability limitation.

## Current Status & Next Step

- **Ready:** `lq45_constituents.csv` (2016–2025, 24 reviews), `ihsg_daily.csv`, `lq45_index_daily.csv`, `daily_prices.csv` (78/82 non-financial tickers), `ComputeModule/` pipeline (incl. `car_quintile_paths.png`), `References/` (27/29), and **Phase 0–3D `quarterly_eps.csv` (`2,692` rows across `78/78` = `100%` of active non-financial tickers; `2,093/2,156` = `97.08%` manifest, `1,456/1,498` = `97.20%` in-universe; `0` reconciliation issues, `0` implausible dates)**:
  - Populated from `yfinance` (`get_earnings_dates(limit=100)` + `IDR=X`), `stockanalysis.com` (`2021Q4–2025Q4` quarterly + `2021–2023` annual), official `idx.co.id` (`2022–2025` submission timestamps), `investing.com` (`2014–2021`, split- & FX-normalized), and Phase 3C–3D official issuer IR / Annual Report recoveries across all 30 remaining gap tickers.
  - Full `run_pipeline.py` draft run succeeded: **`1,364` final firm-quarters** across **`75` firms** and all **`40` quarters** (`ComputeModule/outputs/`, including `car_quintile_paths.png`).
- **Remaining:** Only `63` manifest gap rows (`42` in-universe, `21` lag-only — largely missing exact 2016 day-level IDX release dates or isolated unexposed interim quarters), 2 missing reference PDFs (`27/29`), and Chapter IV–V drafting.
