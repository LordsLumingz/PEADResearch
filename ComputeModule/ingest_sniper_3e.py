"""Ingest Phase 3E Tier 1 + Tier 2 verified EPS and announcement-date recoveries.

Reads the 5 parallel recovery CSVs (sniper_3e_1..5.csv), writes a consolidated
audit file to `LQ45 Constituent Crosstable List/batches/sniper_3e_consolidated.csv`,
and patches `batch_1..8_filled.csv` without fabricating any in-universe dates.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd

from config import LQ45_DIR

BATCH_DIR = LQ45_DIR / "batches"
SCRATCH_DIR = Path(
    r"C:\Users\USER\.gemini\antigravity\brain\3c75b49f-2f8b-4a58-bf0c-4937b16bf1ce\scratch"
)

# Explicit verified EPS overrides where Phase 3E corrected an earlier batch value
FORCE_EPS_OVERRIDES = {
    ("WIKA", 2016, 2),  # Audited 1H16 EPS 41.78 - Q1 11.67 = 30.11 (replaces -17.27)
}

# Verified official IDX GetFinancialReport timestamps (idx.co.id, checked 2026-12-06)
# Applies IDX regular close cutoffs: 15:00 WIB (2020-03-30..2023-03-31), 16:00 WIB otherwise
IDX_VERIFIED_DATES = {
    ("INKP", 2019, 1): ("2019-04-30", True, "idx_official_2019tw1_1616wib"),
    ("INKP", 2019, 2): ("2019-07-31", False, "idx_official_2019tw2_1159wib"),
    ("INKP", 2019, 3): ("2019-10-31", True, "idx_official_2019tw3_1628wib"),
    ("INKP", 2020, 2): ("2020-08-04", False, "idx_official_2020tw2_1006wib"),
    ("INKP", 2020, 3): ("2020-11-16", True, "idx_official_2020tw3_1654wib"),
    ("TKIM", 2019, 1): ("2019-04-30", True, "idx_official_2019tw1_1623wib"),
}


def main() -> None:
    frames = []
    for k in range(1, 6):
        p = SCRATCH_DIR / f"sniper_3e_{k}.csv"
        if not p.exists():
            raise FileNotFoundError(f"Missing Phase 3E recovery file: {p}")
        df = pd.read_csv(p)
        df["sniper_part"] = f"sniper3e_{k}"
        frames.append(df)

    rec = pd.concat(frames, ignore_index=True)
    rec["ticker"] = rec["ticker"].astype(str).str.strip().str.upper()
    rec["fiscal_year"] = rec["fiscal_year"].astype(int)
    rec["fiscal_quarter"] = rec["fiscal_quarter"].astype(int)
    rec["eps_discrete"] = pd.to_numeric(rec["eps_discrete"], errors="coerce")
    rec["announcement_date"] = rec["announcement_date"].astype("object")
    rec.loc[rec["announcement_date"].astype(str).str.strip().isin({"", "nan", "None", "NaN"}), "announcement_date"] = np.nan

    rec = rec.drop_duplicates(subset=["ticker", "fiscal_year", "fiscal_quarter"], keep="last")
    consolidated_path = BATCH_DIR / "sniper_3e_consolidated.csv"
    rec.to_csv(consolidated_path, index=False)
    print(
        f"Consolidated {len(rec)} Phase 3E rows -> {consolidated_path.name} "
        f"({int(rec['eps_discrete'].notna().sum())} EPS, {int(rec['announcement_date'].notna().sum())} dates)"
    )

    rec_lookup = rec.rename(
        columns={
            "eps_discrete": "rec_eps",
            "announcement_date": "rec_date",
            "sniper_part": "rec_source",
        }
    )[["ticker", "fiscal_year", "fiscal_quarter", "rec_eps", "rec_date", "rec_source"]]

    tot_eps = 0
    tot_ovr = 0
    tot_dt = 0
    tot_lag = 0

    for bid in range(1, 9):
        p = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(p)
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")
        df["source"] = df["source"].astype("object")

        m = df.merge(rec_lookup, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")

        # Fill missing EPS
        eps_mask = m["eps_discrete"].isna() & m["rec_eps"].notna()
        m.loc[eps_mask, "eps_discrete"] = m.loc[eps_mask, "rec_eps"].round(4)
        m.loc[eps_mask, "source"] = m.loc[eps_mask, "rec_source"]

        # Apply explicit verified EPS corrections
        ovr_mask = m.apply(
            lambda r: (r["ticker"], int(r["fiscal_year"]), int(r["fiscal_quarter"])) in FORCE_EPS_OVERRIDES,
            axis=1,
        ) & m["rec_eps"].notna()
        m.loc[ovr_mask, "eps_discrete"] = m.loc[ovr_mask, "rec_eps"].round(4)
        m.loc[ovr_mask, "source"] = m.loc[ovr_mask, "rec_source"] + "|override"

        # Fill missing verified announcement_date
        dt_mask = m["announcement_date"].isna() & m["rec_date"].notna() & m["eps_discrete"].notna()
        m.loc[dt_mask, "announcement_date"] = m.loc[dt_mask, "rec_date"]
        m.loc[dt_mask, "announcement_after_close"] = False
        m.loc[dt_mask, "source"] = m.loc[dt_mask, "source"].fillna("").astype(str) + "|" + m.loc[dt_mask, "rec_source"] + "_date"

        # Fill official IDX GetFinancialReport verified dates + after-close flags
        idx_dt_count = 0
        for row_i in m.index:
            key = (m.at[row_i, "ticker"], int(m.at[row_i, "fiscal_year"]), int(m.at[row_i, "fiscal_quarter"]))
            if key in IDX_VERIFIED_DATES and pd.isna(m.at[row_i, "announcement_date"]) and pd.notna(m.at[row_i, "eps_discrete"]):
                dt_str, ac_flag, tag = IDX_VERIFIED_DATES[key]
                m.at[row_i, "announcement_date"] = dt_str
                m.at[row_i, "announcement_after_close"] = ac_flag
                m.at[row_i, "source"] = f"{m.at[row_i, 'source'] or ''}|{tag}"
                idx_dt_count += 1

        # Lag-only placeholder date ONLY when in_universe == False
        lag_mask = (~m["in_universe"]) & m["eps_discrete"].notna() & m["announcement_date"].isna()
        if lag_mask.any():
            q_ends = [
                pd.Period(f"{int(y)}Q{int(q)}", freq="Q").end_time.normalize() + pd.Timedelta(days=45)
                for y, q in zip(m.loc[lag_mask, "fiscal_year"], m.loc[lag_mask, "fiscal_quarter"])
            ]
            m.loc[lag_mask, "announcement_date"] = [d.strftime("%Y-%m-%d") for d in q_ends]
            m.loc[lag_mask, "announcement_after_close"] = False
            m.loc[lag_mask, "source"] = m.loc[lag_mask, "source"].fillna("").astype(str) + "|lag_date_placeholder"

        m = m.drop(columns=["rec_eps", "rec_date", "rec_source"])
        m.to_csv(p, index=False)

        ne = int(eps_mask.sum())
        no = int(ovr_mask.sum())
        nd = int(dt_mask.sum()) + idx_dt_count
        nl = int(lag_mask.sum())
        tot_eps += ne
        tot_ovr += no
        tot_dt += nd
        tot_lag += nl
        print(f"  Batch {bid}: +{ne} EPS, {no} overrides, +{nd} verified dates, +{nl} lag placeholders")

    print(f"\nPhase 3E total: +{tot_eps} new EPS, {tot_ovr} EPS overrides, +{tot_dt} verified dates, +{tot_lag} lag placeholders")


if __name__ == "__main__":
    main()
