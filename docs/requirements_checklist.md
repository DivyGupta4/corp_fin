# Requirements Checklist — BU-3005 Corporate Finance Final Project

Source of truth: `Project Guidelines (3).pdf` (governing document) and `Claude.pdf` (project prompt).

## 1. Document Structure & Formatting
- [x] **Title Page**: Paper title, course `BU-3005`, group members (`Atri Tejasvi Somachi`, `Divy Gupta`, `Manan Singla`), and date (`2 December 2026`).
- [x] **Abstract**: 227 words (within 200–250 words) covering question, approach, main findings with magnitudes, and implications.
- [x] **Word Count**: Main body (Sections 1–8, excluding abstract, references, tables, figures, and appendices) is **6,139 words** (within 4,000–7,000; target 6,000–6,500), verified via `src/count_words.py`.
- [x] **Typography & Layout**: Double-spaced, 11pt font, 2.5 cm margins on all sides, page numbers visible on all body pages (`paper/main.tex` inspected across 37 pages).
- [x] **Sections Included**:
  - [x] 1. Introduction (852 words)
  - [x] 2. Literature Review (1,012 words; critical synthesis by mechanism)
  - [x] 3. Conceptual Framework (789 words; mechanisms, H1–H3 and P1–P2 as competing predictions, Figure 1 diagram)
  - [x] 4. Data and Methodology (1,071 words; sources, Table 1 sample construction, variable definitions, retail-attention proxy, specifications, identification & threats)
  - [x] 5. Results (1,212 words; Part A descriptives → baseline DiD → dynamic event study → market-level series; Part B pre/post → rolling → break tests → heterogeneity)
  - [x] 6. Robustness and Alternative Explanations (392 words)
  - [x] 7. Discussion and Implications (498 words; corporate finance/cost of capital/disclosure, investors, regulators SEC/SEBI, AI literacy)
  - [x] 8. Conclusion (313 words; key takeaway, limitations, future work including AI-mention panel & Indian NSE/BSE investor-level data)
  - [x] References (36 verified sources)
  - [x] Appendices (Variable definitions; Anomaly classification; Motivating context Figure 8; Data & code availability; AI-use disclosure)

## 2. Citations, Literature & Verification
- [x] **Citation Style**: Chicago Author-Date (`biblatex-chicago`), consistent throughout.
- [x] **Source Count**: **36** real, verified sources (well above the 15 minimum / 20–25 target).
- [x] **Citation Verification**: Every reference checked via Crossref REST API (`api.crossref.org/works/<DOI>`) or primary publisher/author page; logged in `docs/citation_verification.csv` with evidence in `docs/verification/`. Withdrawn working paper (Kim, Muhn & Nikolaev 2024) excluded after replication-review check.
- [x] **Bib Consistency**: `src/qa_audit.py` confirms 36 cited = 36 BibTeX entries (`Unused: []`, `Missing: []`).
- [x] **Original Prose & Attribution**: Original academic prose throughout; all datasets and third-party surveys cited.

## 3. Figures, Tables & Quantitative Output
- [x] **Numbering & Self-Containment**: Figures 1–8 and Tables 1–9 numbered consecutively, each with descriptive caption, source line, and explanatory notes; all referenced in text.
- [x] **Figure Quality**: Vector PDF format (`output/figures/*.pdf`), colourblind-safe Okabe–Ito palette.
- [x] **Minimum Required Figures (8 produced)**:
  - [x] Fig 1: Conceptual framework diagram (`fig0_conceptual_framework.pdf`)
  - [x] Fig 2: Raw trends by retail-attention group (`fig3_raw_trends_groups.pdf`)
  - [x] Fig 3: Dynamic DiD event-study coefficients with 95% CIs (`fig2_dynamic_event_study.pdf`)
  - [x] Fig 4: Market-wide realised volatility, average correlation, and dispersion (`fig1_market_dynamics.pdf`)
  - [x] Fig 5: Rolling 36m alphas and cumulative log returns (`fig4_partB_rolling_strategies.pdf`)
  - [x] Fig 6: Quandt–Andrews sup-Wald break statistic across candidate dates (`fig5_sup_wald_breaks.pdf`)
  - [x] Fig 7: Placebo / randomisation-inference distributions (`fig6_placebo_ri_distributions.pdf`)
  - [x] Fig 8: Descriptive AI-adoption context (`fig7_ai_adoption_context.pdf`)
- [x] **Minimum Required Tables (9 produced)**:
  - [x] Table 1: Sample construction (`table1_sample_construction.tex`)
  - [x] Table 2: Descriptive statistics by group, pre and post (`table2_descriptives.tex`)
  - [x] Table 3: Baseline DiD (`table3_baseline_did.tex`)
  - [x] Table 4: Dynamic event-study and joint pre-trend tests (`table4_event_study_pretrends.tex`)
  - [x] Table 5: Market-level regressions (`table5_market_level.tex`)
  - [x] Table 6: Strategy-decay regressions, MDEs, and unknown-break tests (`table6_partB_decay.tex`)
  - [x] Table 7: Information-intensive vs. price-based heterogeneity (`table7_partB_heterogeneity.tex`)
  - [x] Table 8: Robustness & placebos summary (`table8_robustness_placebos.tex`)
  - [x] Table 9 (Appendix B): OSAP predictor classification (`appendix_anomaly_classification.tex`)
- [x] **Zero Hand-Typed Numbers**: Every reported statistic in text comes from `output/numbers.tex` macros or auto-generated `.tex` tables.
- [x] **Spot-Check**: 15 numbers verified by `src/qa_audit.py` in the compiled PDF (`ALL 15 NUMBERS VERIFIED IN PDF!`).

## 4. Empirical Rigour, Ethics & Honesty
- [x] **Pre-Specified Baseline**: Main specifications fixed in `config.yaml` before inspecting results.
- [x] **Causal Restraint**: Nov 2022 treated strictly as a timing marker; estimates framed as suggestive associations.
- [x] **Honest Reporting**: Failed pre-trends, Mag-7 / IT sensitivity, Nov 2021 placebo turnover drop, and Part B null results / MDEs reported prominently.
- [x] **Data Ethics & Licensing**: All exclusions and judgment calls logged in `docs/decision_log.md`; raw caches excluded from ZIP with automated download scripts intact.
- [x] **Engineering & Sanity Checks**: Cached downloads; delistings/gaps logged; seeds fixed (`20261202`); assertions for look-ahead, duplicate stock-dates, and decimal factor scaling.

## 5. Reproducibility, Defense & Submission Package
- [x] **End-to-End Reproduction**: `run_all.py` reproduced all tables, figures, and `output/numbers.tex` cleanly in 273.9s.
- [x] **Documentation**: `README.md`, `docs/data_dictionary.md`, `docs/decision_log.md`, `docs/citation_verification.csv`, `docs/defense_brief.md` complete.
- [x] **AI-Use Disclosure Appendix**: Appendix E lists tools, tasks, and verification steps with bracketed team confirmation note.
- [x] **Final Submission Files in `submission/`**:
  - [x] `submission/[GROUP_NAME]_ResearchPaper_Final.pdf`
  - [x] `submission/[GROUP_NAME]_AnalysisCode_Final.zip`
  - [ ] Team action: Replace `[GROUP_NAME]` placeholder in filenames and Title Page / Appendix D before Moodle upload prior to **2 December 2026, 11:59 PM IST**.
