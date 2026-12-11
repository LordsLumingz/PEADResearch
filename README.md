# PEADResearch
This is for PEAD Research

## Repository Structure
- [AGENTS.md](AGENTS.md) — Agent handoff notes, current project status, and mandatory draft-only disclaimers.
- `Drafts/` — Chapter IV–V drafts and Appendix A in Markdown, PDF, and Word (all `[TODO-CITE]` and `[AUTHOR CHECK]` items resolved, with mandatory `*` draft-only disclaimer): [BAB_IV.md](Drafts/BAB_IV.md) ([BAB_IV.pdf](Drafts/BAB_IV.pdf)), [BAB_V.md](Drafts/BAB_V.md) ([BAB_V.pdf](Drafts/BAB_V.pdf)), [APPENDIX_AND_REFERENCES.md](Drafts/APPENDIX_AND_REFERENCES.md) ([APPENDIX_AND_REFERENCES.pdf](Drafts/APPENDIX_AND_REFERENCES.pdf)), combined [BAB_IV_V_Complete_Draft.pdf](Drafts/BAB_IV_V_Complete_Draft.pdf), and merged Word [BAB_IV_V_Complete_Draft.docx](Drafts/BAB_IV_V_Complete_Draft.docx).
- [REFERENCES.md](REFERENCES.md) — 29 proposal references (`DAFTAR PUSTAKA`) + 4 verified Chapter IV–V additions (`References/` 01–33).
- `LQ45 Constituent Crosstable List/` — Historical LQ45 constituent lists (`lq45_constituents.csv`, `lq45_crosstable_2016_2025.csv`, 24 reviews 2016–2025) plus templates (`lq45_constituents_template.csv`, `quarterly_eps_template.csv`).
- `JKSE DATA/` — Daily adjusted prices (`daily_prices.csv`, 78 non-financial LQ45 tickers), IHSG (`ihsg_daily.csv`), and LQ45 index (`lq45_index_daily.csv`) pulled via `yfinance`, plus templates.
- `ComputeModule/` — Modular Python pipeline matching Chapters I–III (see [ComputeModule/PIPELINE_GUIDE.md](ComputeModule/PIPELINE_GUIDE.md) for the compute flow, mandatory **Data Acquisition Protocol & Pull Log**, schema, and modification cheat sheet):
  - `build_lq45_csv.py` — Builds `lq45_constituents.csv` and `lq45_crosstable_2016_2025.csv` from the 24 verified 2016–2025 LQ45 reviews.
  - `config.py` — Paths, study period (Q1 2016 – Q4 2025), event windows, winsorization, and financial-sector filters.
  - `step1_universe.py` — Non-financial LQ45 firm-quarter universe builder (Table 3.4 Steps 1–2).
  - `step2_fetch_prices.py` — Daily price, IHSG (`^JKSE`), and LQ45 (`^JKLQ45`) downloader via `yfinance`.
  - `step3_build_sue.py` — Discrete quarterly EPS (Eq. 1), 8-quarter check, SUE (Eq. 2), 1%/99% winsorization, and quarterly quintile/tercile ranking.
  - `step4_build_car.py` — Day 0 alignment, daily AR (Eq. 3), and `CAR(-1,+1)`, `CAR(+2,+31)`, `CAR(+2,+61)` (Eq. 4).
  - `step5_analysis.py` — Descriptives, Test A (portfolio spread t-test, Newey-West, Wilcoxon), Test B (Eq. 6 pooled OLS with quarter FE & firm-clustered SE), Table 3.8 robustness checks, and event-time CAR path plot.
  - `export_ch4_tables.py` — Read-only export of supplementary Chapter IV tables (`outputs/ch4_*.csv`) from `analysis_dataset.csv`.
  - `run_pipeline.py` — End-to-end runner (`python run_pipeline.py --smoke-test` for synthetic verification; `python run_pipeline.py` for real data).
