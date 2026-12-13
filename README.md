# PEADResearch
This is for PEAD Research

## Repository Structure
- [AGENTS.md](AGENTS.md) — Agent handoff notes, current project status, and mandatory limitation disclosures.
- `Drafts/` — Full thesis and chapter sources in Markdown, Word, and PDF:
  - **Full submission files:** [Full_Thesis_PEAD_LQ45.docx](Drafts/Full_Thesis_PEAD_LQ45.docx) and [Full_Thesis_PEAD_LQ45.pdf](Drafts/Full_Thesis_PEAD_LQ45.pdf) (`67` pages, English-only: Cover, Front Matter `i–vii` with live Word `TABLE OF CONTENTS` / `LIST OF TABLES` / `LIST OF FIGURES`, Chapters I–V, 32-entry `REFERENCES`, and `APPENDIX A`), built reproducibly by `Drafts/build_full_thesis.py`, `Drafts/finalize_word.ps1`, and `Drafts/make_fig_3_1.py`.
  - **Markdown sources & figures:** [BAB_I_III.md](Drafts/BAB_I_III.md), [BAB_IV.md](Drafts/BAB_IV.md), [BAB_V.md](Drafts/BAB_V.md), [DAFTAR_PUSTAKA_MERGED.md](Drafts/DAFTAR_PUSTAKA_MERGED.md), [APPENDIX_AND_REFERENCES.md](Drafts/APPENDIX_AND_REFERENCES.md), and `Drafts/figures/`.
- [REFERENCES.md](REFERENCES.md) — Reference inventory (`References/` 01–36, including IFRS Foundation 2016/2024 profiles and World Bank 2016 ROSC Vietnam; 32 active entries in the final English paper).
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
