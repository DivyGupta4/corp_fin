# Project Abstract: From Proposal to Final Submission

**Project Title:** *Generative AI, Retail Participation, and Market Efficiency: Quasi-Experimental Evidence from Equity Microstructure and Anomaly Return Compression*  
**Course:** Corporate Finance (BU-3005), Academic Year 2026–2027  
**Group Members:** Atri Tejasvi Somachi, Divy Gupta, Manan Singla  
**Completion Date:** 2 December 2026  

---

## Executive Summary

This project investigates whether the rapid democratization of generative artificial intelligence—marked by the public release of ChatGPT on **30 November 2022**—coincided with measurable changes in equity microstructure, retail-investor trading convergence, or the erosion of cross-sectional factor and anomaly returns. Across four progressive milestones—from an open-ended initial idea note to a pre-specified, end-to-end reproducible econometric pipeline and 20-page research paper—the study bridges investor-decision literature, limits-to-arbitrage theory, and large-sample U.S. asset pricing data.

Using a point-in-time S&P 500 sample of **434** firms classified by pre-determined 2019 retail-attention exposure alongside **1,207** extended S&P 1500 equities, Kenneth French factor portfolios, and **212** Open Source Asset Pricing (OSAP) cross-sectional predictors (1990–2025), our empirical evidence consistently rejects a large equilibrium footprint from generative AI to date: apparent stock-level turnover reductions and abnormal return differences fail pre-trend, Magnificent 7, sector-concentration, and November 2021 placebo diagnostics; aggregate S&P 500 pairwise correlation fell after controlling for macro volatility and interest rates; and trend-adjusted anomaly returns show statistically null post-2022 shifts, with unknown-date structural breaks concentrated in **2002** rather than **2022**.

---

## Stage-by-Stage Evolution (Proposal to Final Deliverables)

### 1. Initial Project Proposal (`Finance project idea.pdf`)
- **Core Tension Defined:** Framed two competing channels arising from widespread AI financial tools: (i) an **information-assistance channel** lowering comprehension barriers and improving retail decision quality, versus (ii) a **convergence/herding channel** in which homogeneous model outputs push investors into identical trades and compress excess returns.
- **Open Scope Question:** Left open whether empirical testing should target individual investor accounts, stock-level microstructure, or market-wide outcomes while controlling for confounding macroeconomic regimes.

### 2. Literature Synthesis & Research Design Memo (`Literature and Research Design Memo (1).pdf`)
- **Literature Integration:** Synthesised foundational behavioural findings on retail overtrading (Barber & Odean 2000), institutional herding and limits to arbitrage (Lakonishok, Shleifer & Vishny 1992; Hong & Stein 1999), direct LLM stock-picking benchmarks (Pelster & Val 2024; Ko & Lee 2024; Oehler & Horn 2024), and experimental evidence separating perceived confidence from actual processing gains (Croom 2026).
- **Preliminary Evidence & Caveats:** Demonstrated via 30-day annualised volatility plots (S&P 500, Apple, JPMorgan, NVIDIA, Microsoft) that raw before/after comparisons reverse under COVID-crash exclusions or altered window lengths—establishing why formal controls and pre-specified tests are required.
- **Formal Hypotheses & Identification Posture:** Codified Hypotheses **H1** (decision support), **H2** (trading concentration/convergence), and **H3** (ambiguous equilibrium return shifts), explicitly framing 30 November 2022 as a suggestive timing marker rather than a clean exogenous shock.

### 3. Mid-Term Analysis Progress Report (`AnalysisProgressReport.pdf`)
- **Descriptive Adoption Baseline:** Assembled survey and corporate disclosure statistics documenting rapid adoption alongside the hypothesised tension:
  - Retail surveys showing 62% AI investing adoption and 54% chatbot research usage (Investing.com, March 2026, `n = 938`), 31%–38% younger-cohort buy/sell consultation (eToro, June 2026, `n = 1,000`), and 24% investor concern over AI-induced "market herding".
  - Corporate earnings-call "AI" mentions rising from **110** (Q1 2023) to **337** (Q1 2026) and **331** of 493 calls (Q2 2026), while raw YTD return spreads between AI-citers and non-citers narrowed from **11.8 percentage points** (2023) to **7.6 percentage points** (Q2 2026; FactSet Earnings Insight).
- **Expansion to Factor-Decay Propositions:** Added machine-learning return-decay studies (Fischer & Krauss 2018; Gu, Kelly & Xiu 2020) and contemporaneous generative-AI retail evidence (Baldinger 2026), introducing Propositions **P1** (information-intensive vs. price-based compression) and **P2** (cross-sectional convergence decay).

### 4. Reproducible Empirical Pipeline & Methodological Pivots (`src/`, `config.yaml`)
Every design choice, date, window, threshold, and seed (`20261202`) was locked in `config.yaml` and executed automatically via `run_all.py`:
- **Citation Verification (`00_verify_citations.py`):** Verified **36** references against the Crossref REST API and primary publisher records (`docs/citation_verification.csv`); dropped a withdrawn 2024 working paper (*Kim, Muhn & Nikolaev*) uncovered during verification.
- **Point-in-Time Universe & SEC EDGAR Fundamentals (`01`–`03`):** Reconstructed **503** point-in-time S&P 500 constituents on `2022-11-30` (excluding secondary dual-class shares `GOOG`, `FOXA`, `NWSA` to retain **500** common stocks), pulled `yfinance` daily prices (`3,502,018` rows; **476** firms covered), and merged **1,494** SEC EDGAR `companyfacts` JSONs strictly backward by filing date to prevent look-ahead bias (`1,416` share-count firms; `1,499` book-equity firms). Resolved unavailable proprietary/gated feeds (WRDS, Kaggle Robintrack, CMIE NSE/BSE retail ownership) transparently via SEC EDGAR + market microstructure proxies and public APIs (`docs/decision_log.md`).
- **Factor, Macro & Anomaly Assembly (`04`–`06`):** Downloaded Kenneth French factors, FRED macro series (`VIXCLS`, `DGS10`, `DFF`, `DGS2`, `T10Y2Y`), and OSAP `PredictorPortsFull.parquet` (`1,242,124` rows through Dec 2025; `212` `1_clear`/`2_likely` signals classified into **145** information-intensive and **67** price-based predictors). Built daily, weekly (`727,074` rows), and monthly (`167,312` rows) panels and scored **434** PIT S&P 500 stocks (**145** High T3, **144** Middle T2, **145** Low T1) plus **1,207** S&P 1500 stocks using a pre-determined 2019 retail-attention composite.
- **Part A Econometrics (`07`–`08`):** Estimated symmetric `±12`-month two-way-clustered `PanelOLS` DiD models (`N = 6,960`), dynamic event studies (`N = 10,730`, `290` firm clusters) with joint pre-trend tests, and `117`-month Newey–West market-level interrupted time series (`2017-01` to `2026-11`).
- **Part B Econometrics (`09`):** Estimated trend-adjusted pre/post factor-decay regressions (`1990`–`2026`), 80% minimum detectable effects (MDEs), rolling 36/60-month alphas and Sharpe ratios, Andrews (1993) sup-Wald and Bai–Perron (1998, 2003) structural break tests, and Info-vs.-Price panel DiD heterogeneity tests.
- **Sensitivity, Placebos & Output Generation (`10`–`11`):** Executed **17** robustness specifications (alternative windows, COVID/meme/SVB exclusions, ex-Mag7, ex-IT/Communication Services, `pyfixest` Sector × Month FE, 2021H2 attention, individual proxy components, S&P 1500 breadth, weekly frequency, and 100M-user / GPT-4 milestone markers), **4** November placebo dates (`2017`–`2021`), and **200**-draw randomisation inference permutations, generating **8** vector PDF figures, **9** booktabs LaTeX tables, and `output/numbers.tex`.

### 5. Final Paper, QA Verification & Submission Package (`paper/`, `submission/`)
- **Academic Paper (`paper/main.pdf`):** Single-spaced (`1.0`), 11pt **Playfair Display** (weight hierarchy from `Black` to `Regular`), 2.5 cm-margin Chicago Author-Date (`biblatex-chicago`) LaTeX manuscript (**20 pages** total / **19** numbered pages, **227**-word abstract, **4,004**-word main body across Sections 1–8, **7** figures and **9** tables across the main paper and Appendices A–E covering variable definitions, anomaly classification, data availability, a concise AI-use disclosure, and supplementary diagnostics).
- **Automated Verification (`src/count_words.py`, `src/qa_audit.py`):** Clean full-pipeline reproduction in `273.9s`; `36` cited = `36` BibTeX entries (`0` unused, `0` missing); `15 / 15` statistical spot-checks verified inside the compiled PDF; page-by-page layout inspection across all 20 pages.
- **Supporting Documentation & Final Package:** Complete `README.md`, `docs/data_dictionary.md`, `docs/decision_log.md`, `docs/defense_brief.md`, and `docs/requirements_checklist.md`, plus packaged `[GROUP_NAME]_ResearchPaper_Final.pdf` and `[GROUP_NAME]_AnalysisCode_Final.zip` inside `submission/`.

---

## Summary of Main Empirical Findings

| Analysis Track | Specification / Sample | Headline Result & Caveats |
|---|---|---|
| **Part A — Stock DiD** | `±12m` PIT S&P 500 (`N = 6,960`), pre-controls × Post, 2-way SEs | Realised vol (`+0.0128`, `p = 0.059`; reverses uncontrolled `-0.0222`, `p = 0.009`), IVOL (`+0.0079`, `p = 0.169`), synchronicity (`+0.0215`, `p = 0.758`), and Amihud (`0.0000`, `p = 0.461`) show null post-release shifts. |
| **Part A — Turnover & Return Diagnostics** | Dynamic event study, ex-Mag7, ex-IT/Comm, S&P 1500, Nov 2021 placebo | Apparent abnormal log turnover drop (`-0.0848`, `p = 0.076`) halves to `-0.0313` (`p = 0.265`) ex-Mag7 and appears in a Nov 2021 placebo (`-0.0541`, `p = 0.080`). FF5+Mom abnormal return (`+0.0112`, `p = 0.069`) disappears ex-IT/Comm (`+0.0050`, `p = 0.458`) and in S&P 1500 (`+0.0018`, `p = 0.700`), with pre-trend `p = 0.000`. |
| **Part A — Market ITS** | `117` monthly obs (`2017-01`–`2026-11`), Newey–West + VIX/rates | Aggregate S&P 500 pairwise correlation declined post-launch (`-0.1118`, `p = 0.001`); High-minus-Low retail correlation spread rose (`+0.0590`, `p = 0.004`); return dispersion stayed flat (`+0.0059`, `p = 0.212`). |
| **Part B — Factor & Anomaly Decay** | French factors & `212` OSAP signals (`1990`–`2025`), trend-adjusted | `osap_ew_all` raw mean moved from `0.50%/mo` to `0.17%/mo`, but trend-adjusted Post shift is `-0.20%/yr` (`p = 0.897`, 80% MDE `4.41%/yr`). Andrews sup-Wald peaks in `2002-07` (`16.32`, Bai–Perron `2002-10`); Nov 2022 sits at the `4.2` percentile. |
| **Part B — Anomaly Heterogeneity** | `145` Information-Intensive vs. `67` Price-Based OSAP signals | Info post mean `-4.53 bps/mo` (`p = 0.546`) vs. Price `-17.95 bps/mo` (`p = 0.142`); Welch difference `13.42` (`p = 0.347`); Panel DiD `Info × Post = +28.68 bps/mo` (`p = 0.204`). |

---

## Repository Contents

- `PROJECT_ABSTRACT.md` — End-to-end project summary from proposal through final submission.
- `README.md`, `requirements.txt`, `config.yaml`, `run_all.py` — Configuration and one-command pipeline runner.
- `src/` — Modular scripts (`00_verify_citations.py` through `11_tables_figures.py`, `utils.py`, `count_words.py`, `qa_audit.py`).
- `paper/` — Complete LaTeX manuscript (`main.tex`, `main.pdf`, `references.bib`, `sections/`).
- `docs/` — Checklist, data dictionary, decision log, Crossref verification evidence, and defense brief.
- `output/` — Auto-generated vector PDF figures, LaTeX tables, execution logs, and `numbers.tex`.
- `data/processed/` — Cleaned monthly/weekly panels and estimation outputs (`data/raw/` and `data/processed/panel_daily.parquet` are excluded via `.gitignore` and rebuilt by `python run_all.py`).
- `submission/` — Packaged Moodle PDF and ZIP deliverables.
