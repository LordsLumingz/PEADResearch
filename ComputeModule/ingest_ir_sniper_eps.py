"""Ingest verified Phase 3C IR Sniper & StockAnalysis Annual recoveries into batch_1..8_filled.csv.

Computes exact discrete quarterly EPS using Eq. (1) from official audited/interim filings:
- 3-of-4 fiscal year identity: Missing_Q = FY_Annual_EPS - Sum(other 3 quarters in same FY)
- YTD subtraction: Q_k = YTD_k - YTD_{k-1}
- Direct discrete USD NI / Basic Shares * quarter-end USD/IDR FX rate (IDR=X)

All release dates come from official IR/IDX disclosures or verified Investing.com release dates
already saved in inv_batch_1..6.csv (lag-only rows use quarter_end + 45d when date is absent).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from config import LQ45_DIR, QUARTERLY_EPS_FILE
from step2b_fetch_eps_yfinance import fetch_usdidr_quarter_end, get_fx_for_quarter

BATCH_DIR = LQ45_DIR / "batches"


def load_inv_dates() -> dict[tuple[str, int, int], str]:
    """Build (ticker, fy, fq) -> plausible YYYY-MM-DD release_date map from inv_batch_1..6.csv."""
    norm = pd.read_csv(BATCH_DIR / "investing_2014_2024_normalized.csv")
    dmap: dict[tuple[str, int, int], str] = {}
    for r in norm.itertuples(index=False):
        if pd.notna(r.inv_date):
            dmap[(r.ticker, int(r.fiscal_year), int(r.fiscal_quarter))] = str(r.inv_date)
    return dmap


def main() -> None:
    fx = fetch_usdidr_quarter_end()
    qeps = pd.read_csv(QUARTERLY_EPS_FILE)
    eps_map = {
        (r.ticker, int(r.fiscal_year), int(r.fiscal_quarter)): float(r.eps_discrete)
        for r in qeps.itertuples(index=False)
        if pd.notna(r.eps_discrete)
    }
    inv_dates = load_inv_dates()

    def fx_q(y: int, q: int) -> float:
        return get_fx_for_quarter(fx, y, q)

    def sum_other3(t: str, y: int, miss_q: int) -> float:
        return sum(eps_map[(t, y, q)] for q in (1, 2, 3, 4) if q != miss_q)

    # Verified recoveries: list of (ticker, fy, fq, eps_discrete_idr, override_date_or_None, source_tag)
    recoveries: list[tuple[str, int, int, float, str | None, str]] = []

    # --- 1. INCO (PT Vale Indonesia Tbk, USD, 9,936.33872M shares constant 2015-2021) ---
    inco_sh = 9936.33872
    # 2015Q3 (lag): FY15 NI = $50.501M -> EPS_IDR = (50.501/sh)*FX(2015Q4) - sum(Q1,Q2,Q4)
    inco_fy15_idr = (50.501 / inco_sh) * fx_q(2015, 4)
    recoveries.append(("INCO", 2015, 3, inco_fy15_idr - sum_other3("INCO", 2015, 3), None, "ir_vale_fy15_3of4"))
    # 2017Q1 discrete: NI = -$6.159M (scribd/1Q17 FS)
    recoveries.append(("INCO", 2017, 1, (-6.159 / inco_sh) * fx_q(2017, 1), None, "ir_vale_1q17_fs"))
    # 2017Q3 discrete: 9M17 (-$19.627M) - 6M17 (-$21.470M) = +$1.843M (vale.com 9M17 & 6M17)
    recoveries.append(("INCO", 2017, 3, (1.843 / inco_sh) * fx_q(2017, 3), None, "ir_vale_9m17_minus_6m17"))
    # 2018Q4: FY18 NI = $60.512M (idx.co.id) - sum(Q1,Q2,Q3)
    inco_fy18_idr = (60.512 / inco_sh) * fx_q(2018, 4)
    recoveries.append(("INCO", 2018, 4, inco_fy18_idr - sum_other3("INCO", 2018, 4), None, "ir_idx_fy18_3of4"))
    # 2019Q2 discrete: -$6.016M (idx.co.id), release 2019-07-31
    recoveries.append(("INCO", 2019, 2, (-6.016 / inco_sh) * fx_q(2019, 2), "2019-07-31", "ir_idx_2q19_fs"))
    # 2019Q3 discrete: +$26.338M (idx.co.id), release 2019-10-24
    recoveries.append(("INCO", 2019, 3, (26.338 / inco_sh) * fx_q(2019, 3), "2019-10-24", "ir_idx_3q19_fs"))
    # 2019Q4 discrete: FY19 ($57.400M) - 9M19 ($0.160M) = +$57.240M (idx.co.id)
    recoveries.append(("INCO", 2019, 4, (57.240 / inco_sh) * fx_q(2019, 4), None, "ir_idx_fy19_minus_9m19"))
    # 2020Q4: FY20 NI = $82.819M (idx.co.id) - sum(Q1,Q2,Q3), release 2021-02-25
    inco_fy20_idr = (82.819 / inco_sh) * fx_q(2020, 4)
    recoveries.append(("INCO", 2020, 4, inco_fy20_idr - sum_other3("INCO", 2020, 4), "2021-02-25", "ir_idx_fy20_3of4"))
    # 2021Q1: StockAnalysis Annual FY21 NI = $165.8M / 9,936M * FX(2021Q4) - sum(Q2,Q3,Q4)
    inco_fy21_idr = (165.8 / 9936.0) * fx_q(2021, 4)
    recoveries.append(("INCO", 2021, 1, inco_fy21_idr - sum_other3("INCO", 2021, 1), None, "sa_annual_fy21_3of4"))

    # --- 2. ADRO (PT Adaro Energy Tbk, USD) ---
    # 2019Q4: FY19 Basic EPS = $0.01264 (NI $404.19M / 31,985.962M, alamtri.com), release 2020-03-03
    adro_fy19_idr = (404.190 / 31985.962) * fx_q(2019, 4)
    recoveries.append(("ADRO", 2019, 4, adro_fy19_idr - sum_other3("ADRO", 2019, 4), "2020-03-03", "ir_alamtri_fy19_3of4"))

    # --- 3. PGAS (PT Perusahaan Gas Negara Tbk, USD) ---
    # 2019Q4: FY19 NI = $67.58M / 24,241.508M (cnbcindonesia.com), release 2020-03-20
    pgas_fy19_idr = (67.580 / 24241.508196) * fx_q(2019, 4)
    recoveries.append(("PGAS", 2019, 4, pgas_fy19_idr - sum_other3("PGAS", 2019, 4), "2020-03-20", "ir_cnbc_fy19_3of4"))
    # 2021Q1: StockAnalysis Annual FY21 NI = $303.82M / 24,242M * FX(2021Q4) - sum(Q2,Q3,Q4)
    pgas_fy21_idr = (303.82 / 24242.0) * fx_q(2021, 4)
    recoveries.append(("PGAS", 2021, 1, pgas_fy21_idr - sum_other3("PGAS", 2021, 1), None, "sa_annual_fy21_3of4"))

    # --- 4. Exact 3-of-4 IDR Snipers (IR Sniper 2 & StockAnalysis Annual) ---
    # AALI 2016Q1: FY16 = 1135.85
    recoveries.append(("AALI", 2016, 1, 1135.85 - sum_other3("AALI", 2016, 1), None, "ir_aali_fy16_3of4"))
    # MNCN 2016Q2: FY16 = 98.88
    recoveries.append(("MNCN", 2016, 2, 98.88 - sum_other3("MNCN", 2016, 2), None, "ir_mncn_fy16_3of4"))
    # SMRA 2016Q2: FY16 = 21.60
    recoveries.append(("SMRA", 2016, 2, 21.60 - sum_other3("SMRA", 2016, 2), None, "ir_smra_fy16_3of4"))
    # GGRM 2015Q1 & 2016Q2: FY15 = 3345.00, FY16 = 3470.00
    recoveries.append(("GGRM", 2015, 1, 3345.00 - sum_other3("GGRM", 2015, 1), None, "ir_ggrm_fy15_3of4"))
    recoveries.append(("GGRM", 2016, 2, 3470.00 - sum_other3("GGRM", 2016, 2), None, "ir_ggrm_fy16_3of4"))
    # ICBP 2015Q3: FY15 post-split = 257.00 (indofoodcbp.com 2016 AR)
    recoveries.append(("ICBP", 2015, 3, 257.00 - sum_other3("ICBP", 2015, 3), None, "ir_icbp_fy15_postsplit_3of4"))
    # ASRI 2014Q2 & 2015Q3: FY14 = 55.85, FY15 = 30.36 (alamsuterarealty.co.id)
    recoveries.append(("ASRI", 2014, 2, 55.85 - sum_other3("ASRI", 2014, 2), None, "ir_asri_fy14_3of4"))
    recoveries.append(("ASRI", 2015, 3, 30.36 - sum_other3("ASRI", 2015, 3), None, "ir_asri_fy15_3of4"))
    # EMTK 2023Q4: StockAnalysis Annual FY23 = -2.31
    recoveries.append(("EMTK", 2023, 4, -2.31 - sum_other3("EMTK", 2023, 4), None, "sa_annual_fy23_3of4"))
    # PTMP 2023Q1 (lag): StockAnalysis Annual FY23 = 2.65
    recoveries.append(("PTMP", 2023, 1, 2.65 - sum_other3("PTMP", 2023, 1), None, "sa_annual_fy23_3of4"))
    # GOTO 2021Q2 (lag): StockAnalysis Annual FY21 = -158.73
    recoveries.append(("GOTO", 2021, 2, -158.73 - sum_other3("GOTO", 2021, 2), None, "sa_annual_fy21_3of4"))

    # --- 5. IR Sniper 3 (2015-2016 IDR Multi-Quarter Recoveries) ---
    # PTBA 2016Q2, Q3, Q4 (note: PTBA in quarterly_eps 2016Q1 is 154.00 pre-split -> check scale!)
    # Check PTBA 2017Q1 in eps_map: 82.60 (post-split or pre-split? PTBA 5:1 split was Dec 2017;
    # Investing.com PTBA 2016Q1=154.00, 2017Q1=82.60 -> 872.26 pre-split / 5 = 174.452 post-split!)
    # Wait: check PTBA 2016Q1 in eps_map to match exact scale of PTBA in quarterly_eps.csv!
    ptba_q1_16 = eps_map.get(("PTBA", 2016, 1), 154.0)
    # 6M16 NI = Rp711.77B / 2.30413B pre-split shares = 308.91 pre-split; 9M16 YTD = 457.28; FY16 = 872.26
    # Since ptba_q1_16 = 154.00 (pre-split scale matching Investing.com 2014-2016), derive in same scale:
    ptba_6m16 = 308.91
    ptba_9m16 = 457.28
    ptba_fy16 = 872.26
    recoveries.append(("PTBA", 2016, 2, ptba_6m16 - ptba_q1_16, None, "ir_ptba_6m16_minus_q1"))
    recoveries.append(("PTBA", 2016, 3, ptba_9m16 - ptba_6m16, None, "ir_ptba_9m16_minus_6m16"))
    recoveries.append(("PTBA", 2016, 4, ptba_fy16 - ptba_9m16, None, "ir_ptba_fy16_minus_9m16"))

    # WIKA 2015Q4 & 2016Q2: FY16 = 158.64 (2016 AR) -> 3-of-4 for 2016Q2!
    recoveries.append(("WIKA", 2016, 2, 158.64 - sum_other3("WIKA", 2016, 2), None, "ir_wika_fy16_3of4"))
    # AKRA 2015Q4 (5-for-1 split Jan 2022 -> post-split FY15 = 207.8 / 5 = 41.56)
    recoveries.append(("AKRA", 2015, 4, (207.8 / 5.0) - sum_other3("AKRA", 2015, 4), None, "ir_akra_fy15_postsplit_3of4"))
    # AKRA 2016Q1 & Q2: 3M16 NI Rp255B / 3,947M pre-split shares = 64.61 (/5 = 12.92 post-split); 6M16 YTD = 146.9 (/5 = 29.38)
    akra_q1_16_post = (255000.0 / 3947.0) / 5.0
    akra_6m_16_post = 146.9 / 5.0
    recoveries.append(("AKRA", 2016, 1, akra_q1_16_post, None, "ir_akra_3m16_ni_postsplit"))
    recoveries.append(("AKRA", 2016, 2, akra_6m_16_post - akra_q1_16_post, None, "ir_akra_6m16_minus_q1_postsplit"))

    # PTPP 2015Q1: FY15 = 154.23 (ipotnews.com) -> 3-of-4!
    recoveries.append(("PTPP", 2015, 1, 154.23 - sum_other3("PTPP", 2015, 1), None, "ir_ptpp_fy15_3of4"))

    # SCMA 2016Q4: 9M16 YTD = 101.55, FY16 = 102.65 (pre-split, /5 for Oct 2021 5:1 split)
    recoveries.append(("SCMA", 2016, 4, (102.65 - 101.55) / 5.0, None, "ir_scma_fy16_minus_9m16_postsplit"))

    rec_df = pd.DataFrame(
        [
            {
                "ticker": t,
                "fiscal_year": y,
                "fiscal_quarter": q,
                "rec_eps": round(val, 4),
                "rec_date": dt if dt is not None else inv_dates.get((t, y, q), np.nan),
                "rec_source": src,
            }
            for t, y, q, val, dt, src in recoveries
        ]
    )
    rec_df.to_csv(BATCH_DIR / "ir_sniper_recoveries.csv", index=False)
    print(f"Prepared {len(rec_df)} verified IR Sniper recoveries:")
    print(rec_df.to_string(index=False))

    tot_added = 0
    for bid in range(1, 9):
        p = BATCH_DIR / f"batch_{bid}_filled.csv"
        df = pd.read_csv(p)
        df["announcement_date"] = df["announcement_date"].astype("object")
        df["announcement_after_close"] = df["announcement_after_close"].astype("object")
        df["source"] = df["source"].astype("object")

        m = df.merge(rec_df, on=["ticker", "fiscal_year", "fiscal_quarter"], how="left")
        mask = m["eps_discrete"].isna() & m["rec_eps"].notna()
        m.loc[mask, "eps_discrete"] = m.loc[mask, "rec_eps"]
        m.loc[mask, "source"] = m.loc[mask, "rec_source"]

        dt_mask = mask & m["announcement_date"].isna() & m["rec_date"].notna()
        m.loc[dt_mask, "announcement_date"] = m.loc[dt_mask, "rec_date"]
        m.loc[dt_mask, "announcement_after_close"] = False

        # Lag-only placeholder if date still missing on lag-only row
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
        n_add = int(mask.sum())
        tot_added += n_add
        if n_add:
            print(f"  Batch {bid}: +{n_add} IR Sniper rows")

    print(f"\nTOTAL IR Sniper rows ingested: +{tot_added}")


if __name__ == "__main__":
    main()
