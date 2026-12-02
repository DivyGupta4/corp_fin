# Generative AI, Retail Attention, and Stock-Market Outcomes

**Course:** Corporate Finance (BU-3005), Academic Year 2026–2027  
**Track:** Empirical Research  
**Authors:** Atri Tejasvi Somachi, Divy Gupta, Manan Singla  
**Group:** `[GROUP_NAME]`  

---

## Purpose

This repository contains the complete, reproducible empirical pipeline and LaTeX source for our BU-3005 research paper examining whether the public release of ChatGPT (30 November 2022) coincided with:
1. **Part A (Stock & Market Level):** Differential changes in realised volatility, idiosyncratic volatility, abnormal turnover, Morck–Yeung–Yu price synchronicity, illiquidity, and abnormal returns between high- and low-retail-attention U.S. equities, as well as aggregate market pairwise correlation and cross-sectional return dispersion.
2. **Part B (Factor & Anomaly Decay):** Trend-adjusted shifts, rolling alphas/Sharpe ratios, unknown-date structural breaks (Andrews 1993 sup-Wald; Bai–Perron 1998, 2003), and information-intensive versus price-based heterogeneity across Kenneth French factors and 212 Open Source Asset Pricing (Chen & Zimmermann 2022) predictors.

---

## Data Sources & Access Dates

All external datasets are retrieved programmatically from free, public, documented sources (cached in `data/raw/`). Access date: **2 December 2026**.

| Source | Coverage / Variables | Access / URL |
|---|---|---|
| `fja05680/sp500` | Point-in-time historical S&P 500 constituent intervals (2022-11-30) | GitHub (`sp500_ticker_start_end.csv`) |
| Wikipedia S&P 500 / 400 / 600 | GICS sectors & extended S&P 1500 breadth sample | Wikipedia constituent tables |
| Yahoo Finance (`yfinance`) | Daily adjusted prices, close prices, trading volume (Jan 2017–Nov 2026) | `yfinance` API |
| SEC EDGAR XBRL (`companyfacts`) | `dei:EntityCommonStockSharesOutstanding` and `us-gaap:StockholdersEquity` (point-in-time by `filed` date) | `data.sec.gov/api/xbrl/companyfacts/` |
| Kenneth French Data Library | Daily & monthly FF5 + Momentum, ST/LT Reversals, 10 Momentum deciles, $2\times 3$ Size$\times$Momentum | Dartmouth Tuck FTP |
| Open Source Asset Pricing (OSAP) | Monthly long-short returns (`PredictorPortsFull.parquet`, 1926–Dec 2025) & `SignalDoc.csv` | HuggingFace (`OpenSourceAP/CrossSection`) |
| FRED | Daily/monthly `VIXCLS`, `DGS10`, `DFF`, `DGS2`, `T10Y2Y` | `fred.stlouisfed.org` |

*Licensing & archive note:* All datasets above are publicly accessible academic or government-API sources. To keep the Moodle submission ZIP compact, `data/raw/` and the large intermediate `panel_daily.parquet` / `panel_weekly.parquet` files are excluded from `[GROUP_NAME]_AnalysisCode_Final.zip`; running `python run_all.py` re-fetches and rebuilds every file cleanly from scratch.

---

## One-Command Reproduction

From inside `project/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run_all.py
cd paper && tectonic main.tex
```

**Expected Runtime:** ~2–3 minutes when `data/raw/` is cached; ~15–20 minutes on a fresh cold cache (dominated by SEC EDGAR 10 req/sec rate-limited `companyfacts` downloads and `yfinance` batches).

---

## Folder Map

```text
project/
├── README.md
├── requirements.txt
├── config.yaml                  # Pre-specified dates, windows, thresholds, seeds
├── run_all.py                   # Master end-to-end pipeline
├── src/
│   ├── 00_verify_citations.py   # Crossref DOI verification -> citation_verification.csv & .bib
│   ├── 01_universe.py           # Point-in-time S&P 500 (30 Nov 2022) & S&P 1500 universe
│   ├── 02_download_prices.py    # Daily equity & sector ETF prices (yfinance)
│   ├── 03_download_fundamentals.py # SEC EDGAR XBRL shares & equity
│   ├── 04_download_factors_macro.py # Ken French, OSAP, FRED macro series
│   ├── 05_build_panel.py        # Stock-day, stock-week, stock-month panels & outcomes
│   ├── 06_retail_attention.py   # 2019 & 2021H2 retail-attention composites & terciles
│   ├── 07_partA_did_eventstudy.py # Baseline DiD, dynamic event study, joint pre-trend tests
│   ├── 08_partA_market_level.py # Market pairwise correlation, dispersion, ITS regressions
│   ├── 09_partB_factor_decay.py # Pre/post decay, rolling alphas, sup-Wald, Bai-Perron, heterogeneity
│   ├── 10_robustness_placebos.py # Alternative windows, Mag-7/stress exclusions, placebos, RI
│   └── 11_tables_figures.py     # All vector PDF figures, .tex tables, and output/numbers.tex
├── data/
│   ├── raw/                     # Cached downloads
│   └── processed/               # Cleaned Parquet/CSV panels and regression result tables
├── output/
│   ├── figures/                 # Vector PDF figures
│   ├── tables/                  # Auto-generated LaTeX booktabs tables
│   ├── numbers.tex              # Auto-generated LaTeX macros for every prose statistic
│   └── logs/                    # Execution logs per script
├── paper/
│   ├── main.tex
│   ├── references.bib
│   └── sections/*.tex
├── docs/
│   ├── requirements_checklist.md
│   ├── data_dictionary.md
│   ├── decision_log.md
│   ├── citation_verification.csv
│   ├── defense_brief.md
│   └── verification/
└── submission/                  # Final PDF and reproducible ZIP
```
