# Defense Brief — BU-3005 Corporate Finance Final Project

**Purpose:** Plain-language guide so every group member (Atri Tejasvi Somachi, Divy Gupta, Manan Singla) can explain every design choice, formula, assumption, and empirical result without relying on AI tools during Q&A.

---

## 1. Core Research Question & Why It Matters for Corporate Finance
- **Question:** Did the public arrival of generative AI (ChatGPT, 30 November 2022) coincide with (a) greater stock-level trading convergence and co-movement in retail-exposed U.S. equities, and (b) compression of excess returns to publicly known return-predicting strategies—or does the evidence point to no change or macroeconomic confounders?
- **Corporate Finance Connection:** Price informativeness (whether stock prices reflect firm-specific cash-flow fundamentals vs. correlated retail sentiment) directly governs equity issuance costs, the cost of capital, and managerial investment feedback (Morck, Yeung, and Yu 2000). Meanwhile, if common AI tools crowd anomalies or accelerate disclosure processing, corporate valuation signals and factor premia shift.
- **Key Conceptual Separation:** We explicitly separate (1) *access* to lower-cost AI explanations, (2) *actual investor decision quality* (unobserved in public stock data), and (3) *equilibrium market outcomes*.

## 2. Why We Changed Design from the Progress Report
- In the November Progress Report, we considered a firm-quarter panel regressing outcomes on corporate earnings-call "AI" mentions (FactSet).
- **Why we changed:** Corporate AI mentions measure *firms' business/operational exposure* to AI (e.g., Nvidia or Microsoft talking about AI products), NOT *investors' use* of AI to pick stocks. We therefore present the FactSet and Investing.com/eToro numbers strictly as motivating context and list an AI-mention transcript panel as future work.

## 3. Sample Construction & Pre-Determined Retail-Attention Proxy (Part A)
- **Why point-in-time S&P 500 on 30 Nov 2022?** Using today's S&P 500 list would introduce *survivorship bias* (dropping firms that failed or were acquired after 2022, such as Silicon Valley Bank or Activision Blizzard, and adding post-2022 winners like Palantir or Airbnb). We lock the exact 503 constituents active on 30 Nov 2022 from `fja05680/sp500`, remove 3 secondary dual-class shares (`GOOG`, `FOXA`, `NWSA`) to avoid double-counting firms, log `yfinance` gaps/delistings, and add S&P 1500 as an explicitly flagged breadth check.
- **Why 2019 for the retail-attention proxy?** Measuring retail attention in 2019 (pre-COVID and pre-2021 GameStop/AMC meme episode) ensures treatment assignment is strictly pre-determined and cannot be contaminated by the 2020–2023 retail boom or AI itself.
- **How the proxy is built:** Equal-weighted average of three cross-sectionally $z$-scored 2019 attributes known from Barber & Odean (2008) and Barber et al. (2022) to attract retail traders: small market cap ($-\ln\text{ME}$), low share price ($-\ln P$), and high daily share turnover ($\ln(\text{Volume}/\text{SharesOut})$). We use SEC EDGAR `companyfacts` shares merged strictly by *filing date* (`filed`) so future share counts never leak backward. Top tercile (T3) = High Retail Attention; Bottom tercile (T1) = Low Retail Attention.

## 4. Key Formulas Explained Simply
1. **Baseline DiD:**
   $$Y_{it} = \alpha_i + \gamma_t + \beta(\text{HighRetail}_i \times \text{Post}_t) + X'_i\text{Post}_t \delta + \varepsilon_{it}$$
   - $\alpha_i$ (stock FE) absorbs permanent firm differences; $\gamma_t$ (month FE) absorbs market-wide shocks (like Fed rate hikes or aggregate market rallies).
   - $\beta$ asks: *after Dec 2022, did High-Retail stocks change differently from Low-Retail stocks?*
   - Pre-period controls (size, volatility, 12m momentum) interacted with $\text{Post}_t$ allow different-sized or higher-beta stocks to respond differently to the 2022–2023 macro cycle.
   - Standard errors are clustered two-way by stock and month to allow correlation both within a firm over time and across firms in the same month.
2. **Dynamic Event Study & Pre-Trends:** Replaces $\text{Post}_t$ with separate monthly dummies $k \in [-12, +12]$ (omitting $k=-1$, Nov 2022, since ChatGPT launched on the last day of Nov 2022). If $\beta_{-12}, \dots, \beta_{-2}$ are jointly nonzero (pre-trend Wald $p < 0.05$), High- and Low-Retail stocks were already diverging before ChatGPT.
3. **Price Synchronicity (Morck, Yeung, and Yu 2000):** $\psi_{it} = \ln(R^2_{it}/(1-R^2_{it}))$ from regressing a stock's daily returns on market + sector ETF returns each month. Higher $\psi_{it}$ means more of the stock's variance is market/sector co-movement rather than firm-specific news.
4. **Out-of-Sample Abnormal Return:** $(R_{it}-R_{ft}) - \hat{\beta}'_{i,t-1}F_t$ using trailing 36-month FF5+Momentum betas (strictly $t-36$ to $t-1$) so post-event factor covariances don't leak into pre-event expected returns.
5. **Part B Trend-Adjusted Decay & Unknown-Break Tests:**
   $$r_{jt} = a_j + b_j \text{Post}_t + c_j \text{Trend}_t + \gamma'_j Z_t + e_{jt}$$
   - Why include $\text{Trend}_t$? McLean & Pontiff (2016) proved anomaly returns decay over time after publication anyway; without $\text{Trend}_t$, secular decay since 1990 looks like a post-2022 drop.
   - Why Newey–West SEs? Monthly factor returns can have autocorrelation and volatility clustering.
   - Why Andrews (1993) sup-Wald & Bai–Perron (1998)? Instead of forcing the break at Nov 2022, let the data choose *which* date between 1995 and 2021–2025 has the strongest break. Across 212 OSAP anomalies, the data pick **2002**, not 2022!
   - Why 80% MDE? Because 3–4 years of volatile monthly factor returns can easily miss a real 5–10%/yr effect on single factors (MDEs are 13–24%/yr on single French factors, vs. 4.4%/yr on the 212-anomaly OSAP composite).

## 5. Summary of Results (Verified)
- **Part A (Stock & Market Level):**
  - Sample: 503 PIT S&P 500 constituents on 30 Nov 2022 $\rightarrow$ 500 unique common stocks $\rightarrow$ 476 with `yfinance` data $\rightarrow$ 434 with 2019 EDGAR retail-attention score (145 High Retail T3, 145 Low Retail T1).
  - Baseline DiD ($\pm 12$m, preferred with pre-controls & two-way clustered SEs, $N=6,960$):
    - Realised volatility: $+0.0128$ ($p=0.059$) — marginal and reverses from uncontrolled TWFE ($-0.0222, p=0.009$), while failing pre-trends ($p=0.002$) and turning null under Mag-7/IT exclusions and $\pm 6/\pm 18/\pm 24$m windows.
    - FF5 idiosyncratic volatility: $+0.0079$ ($p=0.169$) — null.
    - Morck–Yeung–Yu price synchronicity: $+0.0215$ ($p=0.758$) — null.
    - Abnormal log turnover: $-0.0848$ ($p=0.076$, $-0.320$ pre-SD) — BUT cuts by >60% and turns insignificant without Magnificent 7 ($-0.0313, p=0.265$), shows elevated early-2022 pre-event leads reverting prior to Nov 2022, and shows up in the Nov 2021 placebo ($-0.0541, p=0.080$).
    - FF5+Mom abnormal returns: $+0.0112$ ($p=0.069$) — BUT fails pre-trends ($p=0.0001$), drops to $+0.0050$ ($p=0.458$) without IT/Communication Services, and vanishes in S&P 1500 ($+0.0018, p=0.700$).
  - Market-level ITS (117 months, Jan 2017–Nov 2026, Newey–West with VIX/rates/market controls): aggregate S&P 500 pairwise correlation *fell* post-Nov 2022 ($\hat{\beta}=-0.1118, p=0.001$).
- **Part B (Verified):**
  - Equal-weighted composite of 212 clear/likely OSAP anomalies (`osap_ew_all`, 1990–Dec 2025): trend-adjusted post-Nov-2022 shift is **$-0.20\%/\text{yr}$ ($p = 0.897$)** with 80% MDE $= 4.41\%/\text{yr}$.
  - Individual Ken French factors (HML $-0.05\%/\text{yr}$, SMB $-6.04\%/\text{yr}$, RMW $-7.64\%/\text{yr}$, CMA $-7.70\%/\text{yr}$, Mom $+5.32\%/\text{yr}$) show no statistically robust post-2022 break (and adding 2022–2025 rate/VIX controls alters point estimates because Fed tightening strongly overlaps `Post`).
  - Both sup-Wald and Bai–Perron locate structural breaks in **1999–2007** (especially **2002** for OSAP composites), not late 2022.
  - Information-intensive anomalies (141 signals) vs. Price/technical anomalies (59 signals) show no significant differential decay (`Panel DiD Info x Post = +28.7 bps/mo, p = 0.204`).

## 6. Anticipated Examiner Questions & Concise Answers
1. **"Why use ChatGPT's release date if it isn't a randomised experiment?"**  
   We explicitly frame 30 Nov 2022 as a *timing marker*, not a causal RCT. Our DiD compares stocks with high vs. low *pre-determined* retail exposure to absorb aggregate shocks, and we test pre-trends, placebos, Fed-cycle controls, and Mag-7/IT exclusions.
2. **"Could the 2023–2025 AI mega-cap rally (Nvidia, Microsoft, Meta) drive all your results?"**  
   That's why Table 8 explicitly re-runs Part A excluding the Magnificent 7 and excluding the entire Information Technology and Communication Services sectors, and adds Sector $\times$ Month fixed effects.
3. **"Why did you drop Kim, Muhn & Nikolaev (2024)?"**  
   During mandatory Crossref/arXiv verification, we discovered the authors placed `arXiv:2407.17866` under review/withdrawal in early 2025 due to replication inconsistencies. Per academic-integrity rules, we dropped unverified/withdrawn claims and cited peer-reviewed *JFE*/*JF* papers (Lopez-Lira & Tang 2026; Eisfeldt et al. 2026) and Baldinger (2026) instead.
4. **"Why is the MDE 24%/yr on HML but 4.4%/yr on OSAP?"**  
   Single-factor monthly returns have high volatility ($\approx 3\text{--}4\%/\text{month}$), so over only 36–48 post-release months $\text{SE}(\hat{b})$ is large. Averaging across 212 anomalies diversifies away idiosyncratic noise, shrinking the 80% MDE to 4.41%/yr—still finding zero break ($-0.20\%/\text{yr}$).
5. **"If you find no factor compression in Part B, is the project a failure?"**  
   No—a well-powered, honestly reported null result is scientifically informative. It shows that despite 62% self-reported retail AI usage in 2026 surveys, public equity-anomaly premia have not yet suffered an aggregate post-ChatGPT collapse beyond the secular post-2002 decay documented by McLean & Pontiff (2016).
