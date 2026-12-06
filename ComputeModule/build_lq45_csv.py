"""Build historical LQ45 constituents CSV (2016-2025) from verified IDX/public reviews.

Produces:
- LQ45 Constituent Crosstable List/lq45_constituents.csv  (long format for pipeline)
- LQ45 Constituent Crosstable List/lq45_crosstable_2016_2025.csv (matrix for visual review)

Sources:
- Official IDX announcements (www.idx.co.id): 2016-Feb, 2016-Aug, 2017-Feb,
  2024-Aug, 2024-Nov, 2025-Feb, 2025-May, 2025-Aug, 2025-Nov.
- Kontan / Sinarmas Sekuritas / IDX summaries: 2017-Aug, 2018-Aug, 2019-Feb,
  2019-Aug, 2020-Aug, 2021-Feb, 2021-Aug, 2023-Feb, 2024-Feb, 2024-May.
- id.wikipedia.org historical revisions: 2018-Feb, 2020-Feb, 2022-Feb, 2022-Aug, 2023-Aug.
"""

from __future__ import annotations

import pandas as pd

from config import LQ45_CONSTITUENTS_FILE, LQ45_DIR

# Financial-sector tickers in IDX-IC (Banks, Multifinance, Investment Holdings)
FINANCIAL_TICKERS = {
    "ARTO": "Financials - Bank",
    "BBCA": "Financials - Bank",
    "BBNI": "Financials - Bank",
    "BBRI": "Financials - Bank",
    "BBTN": "Financials - Bank",
    "BFIN": "Financials - Financing Service",
    "BJBR": "Financials - Bank",
    "BMRI": "Financials - Bank",
    "BRIS": "Financials - Bank",
    "BTPS": "Financials - Bank",
    "SRTG": "Financials - Holding & Investment",
}

PERIODS = [
    {
        "review_period": "2016-Feb-Jul",
        "effective_start": "2016-02-01",
        "effective_end": "2016-07-31",
        "tickers": ["AALI","ADHI","ADRO","AKRA","ANTM","ASII","ASRI","BBCA","BBNI","BBRI","BBTN","BMRI","BMTR","BSDE","CPIN","GGRM","HMSP","ICBP","INCO","INDF","INTP","JSMR","KLBF","LPKR","LPPF","LSIP","MNCN","MPPA","MYRX","PGAS","PTBA","PTPP","PWON","SCMA","SILO","SMGR","SMRA","SRIL","SSMS","TBIG","TLKM","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2016-Aug-Jan2017",
        "effective_start": "2016-08-01",
        "effective_end": "2017-01-31",
        "tickers": ["AALI","ADHI","ADRO","AKRA","ANTM","ASII","ASRI","BBCA","BBNI","BBRI","BBTN","BMRI","BMTR","BSDE","CPIN","ELSA","GGRM","HMSP","ICBP","INCO","INDF","INTP","JSMR","KLBF","LPKR","LPPF","LSIP","MNCN","MPPA","MYRX","PGAS","PTBA","PTPP","PWON","SCMA","SILO","SMGR","SMRA","SRIL","SSMS","TLKM","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2017-Feb-Jul",
        "effective_start": "2017-02-01",
        "effective_end": "2017-07-31",
        "tickers": ["AALI","ADHI","ADRO","AKRA","ANTM","ASII","ASRI","BBCA","BBNI","BBRI","BBTN","BMRI","BSDE","BUMI","CPIN","ELSA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INTP","JSMR","KLBF","LPKR","LPPF","LSIP","MNCN","MYRX","PGAS","PPRO","PTBA","PTPP","PWON","SCMA","SMGR","SMRA","SRIL","SSMS","TLKM","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2017-Aug-Jan2018",
        "effective_start": "2017-08-01",
        "effective_end": "2018-01-31",
        "tickers": ["AALI","ADHI","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BJBR","BMRI","BMTR","BRPT","BSDE","BUMI","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INTP","JSMR","KLBF","LPKR","LPPF","LSIP","MNCN","MYRX","PGAS","PPRO","PTBA","PTPP","PWON","SCMA","SMGR","SMRA","SRIL","SSMS","TLKM","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2018-Feb-Jul",
        "effective_start": "2018-02-01",
        "effective_end": "2018-07-31",
        "tickers": ["ADHI","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BJBR","BMRI","BMTR","BRPT","BSDE","BUMI","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INDY","INTP","JSMR","KLBF","LPKR","LPPF","MNCN","MYRX","PGAS","PTBA","PTPP","PWON","SCMA","SMGR","SRIL","SSMS","TLKM","TPIA","TRAM","UNTR","UNVR","WIKA","WSBP","WSKT"],
    },
    {
        "review_period": "2018-Aug-Jan2019",
        "effective_start": "2018-08-01",
        "effective_end": "2019-01-31",
        "tickers": ["ADHI","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BJBR","BKSL","BMRI","BRPT","BSDE","ELSA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","JSMR","KLBF","LPKR","LPPF","MEDC","MNCN","PGAS","PTBA","PTPP","SCMA","SMGR","SRIL","SSMS","TLKM","TPIA","UNTR","UNVR","WIKA","WSBP","WSKT"],
    },
    {
        "review_period": "2019-Feb-Jul",
        "effective_start": "2019-02-01",
        "effective_end": "2019-07-31",
        "tickers": ["ADHI","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRPT","BSDE","CPIN","ELSA","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","JSMR","KLBF","LPPF","MEDC","MNCN","PGAS","PTBA","PTPP","PWON","SCMA","SMGR","SRIL","TKIM","TLKM","TPIA","UNTR","UNVR","WIKA","WSBP","WSKT"],
    },
    {
        "review_period": "2019-Aug-Jan2020",
        "effective_start": "2019-08-01",
        "effective_end": "2020-01-31",
        "tickers": ["ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRPT","BSDE","BTPS","CPIN","CTRA","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","JPFA","JSMR","KLBF","LPPF","MEDC","MNCN","PGAS","PTBA","PTPP","PWON","SCMA","SMGR","SRIL","TKIM","TLKM","TPIA","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2020-Feb-Jul",
        "effective_start": "2020-02-01",
        "effective_end": "2020-07-31",
        "tickers": ["ACES","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRPT","BSDE","BTPS","CPIN","CTRA","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INKP","INTP","ITMG","JPFA","JSMR","KLBF","LPPF","MNCN","PGAS","PTBA","PTPP","PWON","SCMA","SMGR","SRIL","TBIG","TKIM","TLKM","TOWR","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2020-Aug-Jan2021",
        "effective_start": "2020-08-03",
        "effective_end": "2021-01-31",
        "tickers": ["ACES","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BSDE","BTPS","CPIN","CTRA","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INKP","INTP","ITMG","JPFA","JSMR","KLBF","MDKA","MIKA","MNCN","PGAS","PTBA","PTPP","PWON","SCMA","SMGR","SMRA","SRIL","TBIG","TKIM","TLKM","TOWR","UNTR","UNVR","WIKA"],
    },
    {
        "review_period": "2021-Feb-Jul",
        "effective_start": "2021-02-01",
        "effective_end": "2021-07-31",
        "tickers": ["ACES","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BSDE","BTPS","CPIN","CTRA","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INKP","INTP","ITMG","JPFA","JSMR","KLBF","MDKA","MEDC","MIKA","MNCN","PGAS","PTBA","PTPP","PWON","SMGR","SMRA","TBIG","TKIM","TLKM","TOWR","TPIA","UNTR","UNVR","WIKA"],
    },
    {
        "review_period": "2021-Aug-Jan2022",
        "effective_start": "2021-08-02",
        "effective_end": "2022-01-31",
        "tickers": ["ACES","ADRO","AKRA","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRPT","BSDE","CPIN","ERAA","EXCL","GGRM","HMSP","ICBP","INCO","INDF","INKP","INTP","ITMG","JPFA","JSMR","KLBF","MDKA","MEDC","MIKA","MNCN","PGAS","PTBA","PTPP","PWON","SMGR","SMRA","TBIG","TINS","TKIM","TLKM","TOWR","TPIA","UNTR","UNVR","WIKA"],
    },
    {
        "review_period": "2022-Feb-Jul",
        "effective_start": "2022-02-01",
        "effective_end": "2022-07-31",
        "tickers": ["ADRO","AMRT","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BFIN","BMRI","BRPT","BUKA","CPIN","EMTK","ERAA","EXCL","GGRM","HMSP","HRUM","ICBP","INCO","INDF","INKP","INTP","ITMG","JPFA","KLBF","MDKA","MEDC","MIKA","MNCN","PGAS","PTBA","PTPP","SMGR","TBIG","TINS","TKIM","TLKM","TOWR","TPIA","UNTR","UNVR","WIKA","WSKT"],
    },
    {
        "review_period": "2022-Aug-Jan2023",
        "effective_start": "2022-08-01",
        "effective_end": "2023-01-31",
        "tickers": ["ADRO","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BFIN","BMRI","BRIS","BRPT","BUKA","CPIN","EMTK","ERAA","EXCL","GOTO","HMSP","HRUM","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","JPFA","KLBF","MDKA","MEDC","MIKA","MNCN","PGAS","PTBA","SMGR","TBIG","TINS","TLKM","TOWR","TPIA","UNTR","UNVR","WIKA"],
    },
    {
        "review_period": "2023-Feb-Jul",
        "effective_start": "2023-02-01",
        "effective_end": "2023-07-31",
        "tickers": ["ACES","ADRO","AKRA","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","EMTK","ESSA","EXCL","GOTO","HRUM","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","JPFA","KLBF","MDKA","MEDC","PGAS","PTBA","SCMA","SIDO","SMGR","SRTG","TBIG","TINS","TLKM","TOWR","TPIA","UNTR","UNVR"],
    },
    {
        "review_period": "2023-Aug-Jan2024",
        "effective_start": "2023-08-01",
        "effective_end": "2024-01-31",
        "tickers": ["ACES","ADRO","AKRA","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","EMTK","ESSA","EXCL","GGRM","GOTO","HRUM","ICBP","INCO","INDF","INDY","INKP","INTP","ITMG","KLBF","MAPI","MDKA","MEDC","PGAS","PTBA","SCMA","SIDO","SMGR","SRTG","TBIG","TLKM","TOWR","TPIA","UNTR","UNVR"],
    },
    {
        "review_period": "2024-Feb-Apr",
        "effective_start": "2024-02-01",
        "effective_end": "2024-04-30",
        "tickers": ["ACES","ADRO","AKRA","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","EMTK","ESSA","EXCL","GGRM","GOTO","HRUM","ICBP","INCO","INDF","INKP","INTP","ITMG","KLBF","MAPI","MBMA","MDKA","MEDC","MTEL","PGAS","PGEO","PTBA","PTMP","SIDO","SMGR","SRTG","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2024-May-Jul",
        "effective_start": "2024-05-02",
        "effective_end": "2024-07-31",
        "tickers": ["ACES","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","ESSA","EXCL","GGRM","GOTO","HRUM","ICBP","INCO","INDF","INKP","INTP","ISAT","ITMG","KLBF","MAPI","MBMA","MDKA","MEDC","MTEL","PGAS","PGEO","PTBA","SIDO","SMGR","SRTG","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2024-Aug-Oct",
        "effective_start": "2024-08-01",
        "effective_end": "2024-10-31",
        "tickers": ["ACES","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","ESSA","EXCL","GGRM","GOTO","HRUM","ICBP","INCO","INDF","INKP","INTP","ISAT","ITMG","JSMR","KLBF","MAPI","MBMA","MDKA","MEDC","MTEL","PGAS","PGEO","PTBA","SIDO","SMGR","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2024-Nov-Jan2025",
        "effective_start": "2024-11-01",
        "effective_end": "2025-01-31",
        "tickers": ["ACES","ADMR","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","BUKA","CPIN","ESSA","EXCL","GOTO","ICBP","INCO","INDF","INKP","INTP","ISAT","ITMG","JSMR","KLBF","MAPI","MBMA","MDKA","MEDC","MTEL","PGAS","PGEO","PTBA","SIDO","SMGR","SMRA","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2025-Feb-Apr",
        "effective_start": "2025-02-03",
        "effective_end": "2025-04-30",
        "tickers": ["ACES","ADMR","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","CPIN","CTRA","ESSA","EXCL","GOTO","ICBP","INCO","INDF","INKP","ISAT","ITMG","JPFA","JSMR","KLBF","MAPA","MAPI","MBMA","MDKA","MEDC","PGAS","PGEO","PTBA","SIDO","SMGR","SMRA","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2025-May-Jul",
        "effective_start": "2025-05-02",
        "effective_end": "2025-07-31",
        "tickers": ["ACES","ADMR","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","CPIN","CTRA","ESSA","EXCL","GOTO","ICBP","INCO","INDF","INKP","ISAT","ITMG","JPFA","JSMR","KLBF","MAPA","MAPI","MBMA","MDKA","MEDC","PGAS","PGEO","PTBA","SIDO","SMGR","SMRA","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2025-Aug-Oct",
        "effective_start": "2025-08-01",
        "effective_end": "2025-10-31",
        "tickers": ["AADI","ACES","ADMR","ADRO","AKRA","AMMN","AMRT","ANTM","ARTO","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRIS","BRPT","CPIN","CTRA","EXCL","GOTO","ICBP","INCO","INDF","INKP","ISAT","ITMG","JPFA","JSMR","KLBF","MAPA","MAPI","MBMA","MDKA","MEDC","PGAS","PGEO","PTBA","SCMA","SMGR","SMRA","TLKM","TOWR","UNTR","UNVR"],
    },
    {
        "review_period": "2025-Nov-Jan2026",
        "effective_start": "2025-11-03",
        "effective_end": "2026-01-30",
        "tickers": ["AADI","ACES","ADMR","ADRO","AKRA","AMMN","AMRT","ANTM","ASII","BBCA","BBNI","BBRI","BBTN","BMRI","BRPT","BUMI","CPIN","CTRA","DSSA","EMTK","EXCL","GOTO","HEAL","ICBP","INCO","INDF","INKP","ISAT","ITMG","JPFA","KLBF","MAPI","MBMA","MDKA","MEDC","NCKL","PGAS","PGEO","PTBA","SCMA","SMGR","TLKM","TOWR","UNTR","UNVR"],
    },
]


def main() -> None:
    rows = []
    for p in PERIODS:
        uniq = sorted(set(p["tickers"]))
        assert len(uniq) == 45, f"{p['review_period']} has {len(uniq)} tickers (expected 45)"
        for t in uniq:
            is_fin = t in FINANCIAL_TICKERS
            rows.append(
                {
                    "ticker": t,
                    "review_period": p["review_period"],
                    "effective_start": p["effective_start"],
                    "effective_end": p["effective_end"],
                    "sector": FINANCIAL_TICKERS.get(t, "Non-Financial"),
                    "is_financial": is_fin,
                }
            )

    df = pd.DataFrame(rows)
    LQ45_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(LQ45_CONSTITUENTS_FILE, index=False)

    # Also write a human-friendly crosstable (ticker x review_period)
    cross = (
        df.assign(in_lq45=1)
        .pivot(index=["ticker", "is_financial"], columns="review_period", values="in_lq45")
        .fillna(0)
        .astype(int)
    )
    # Preserve chronological column order
    col_order = [p["review_period"] for p in PERIODS]
    cross = cross[col_order].reset_index()
    cross.to_csv(LQ45_DIR / "lq45_crosstable_2016_2025.csv", index=False)

    all_tickers = sorted(df["ticker"].unique())
    fin_tickers = sorted(df.loc[df["is_financial"], "ticker"].unique())
    non_fin_tickers = sorted(df.loc[~df["is_financial"], "ticker"].unique())
    print(f"Periods: {len(PERIODS)} (all 45 tickers verified)")
    print(f"Total rows: {len(df)}")
    print(f"Unique tickers: {len(all_tickers)} ({len(fin_tickers)} financial, {len(non_fin_tickers)} non-financial)")
    print("Financial tickers:", fin_tickers)
    print("Non-financial tickers:", non_fin_tickers)


if __name__ == "__main__":
    main()
