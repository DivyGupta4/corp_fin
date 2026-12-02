# Data Dictionary

All continuous stock-month outcomes are winsorised at the 1st and 99th percentiles (`winsor_lower: 0.01`, `winsor_upper: 0.99`). Factor and anomaly returns are stored strictly in **decimals** (e.g., `0.01` = 1%).

## 1. Stock-Month Panel (`data/processed/panel_monthly.parquet`)

| Variable | Exact Definition | Source / Formula |
|---|---|---|
| `ticker` | Historical S&P 500 / 1500 ticker symbol as of 30 Nov 2022 | `fja05680/sp500` |
| `ym` | Calendar year-month (`YYYY-MM`) | Trading calendar |
| `ret_m` | Compounded monthly total return | $\prod_{d \in t}(1 + r_{id}) - 1$ from `yfinance` `adj_close` |
| `excess_ret_m` | Monthly return in excess of monthly risk-free rate | `ret_m` $-$ compounded daily `RF` |
| `realised_vol` | Annualised monthly realised volatility (min 15 trading days) | $\text{SD}(r_{id}) \times \sqrt{252}$ |
| `ivol_ff5` | Annualised Fama–French 5-factor idiosyncratic volatility | Residual SD from daily stock-month OLS of $(r_{id}-r_{fd})$ on $(MktRF, SMB, HML, RMW, CMA) \times \sqrt{252}$ |
| `ivol_ff3` | Annualised Fama–French 3-factor idiosyncratic volatility | Residual SD from daily FF3 OLS $\times \sqrt{252}$ |
| `r2_sync` | Monthly market-plus-sector return $R^2$ | $R^2$ from daily OLS of stock excess return on `Mkt-RF` and GICS sector ETF excess return |
| `synchronicity` | Morck, Yeung & Yu (2000) price synchronicity | $\ln\!\left(\frac{\tilde{R}^2_{it}}{1-\tilde{R}^2_{it}}\right)$, $\tilde{R}^2$ clipped to $[10^{-4}, 1-10^{-4}]$ |
| `turnover_m` | Mean daily share turnover in month $t$ | $\text{mean}_d(\text{Volume}_{id} / \text{SharesOut}_{id})$ using point-in-time `filed`-date EDGAR shares |
| `log_turnover` | Natural log of monthly mean daily turnover | $\ln(\text{turnover\_m})$ |
| `abn_turnover` | Abnormal log turnover relative to pre-event baseline | `log_turnover` $-$ stock mean over Dec 2021–Nov 2022 |
| `abn_ret_ff5m` | Out-of-sample FF5+Momentum abnormal return | $(R_{it}-R_{ft}) - \hat{\beta}'_{i,t-1} F_t$, $\hat{\beta}_{i,t-1}$ estimated over $[t-36, t-1]$ (min 24m) |
| `amihud_illiq` | Monthly mean daily Amihud illiquidity ($\times 10^6$) | $\text{mean}_d(|r_{id}| / (\text{Close}_{id}\times \text{Volume}_{id})) \times 10^6$ |
| `log_amihud` | Log-transformed Amihud illiquidity | $\ln(1 + \text{amihud\_illiq})$ |
| `pre_log_mktcap` | Pre-period mean log market cap (Dec 2021–Nov 2022) | $\ln(\text{mean}(\text{Close} \times \text{SharesOut}))$ |
| `pre_vol` | Pre-period mean annualised realised volatility | Mean of `realised_vol` over Dec 2021–Nov 2022 |
| `pre_mom_12` | Pre-period 12-month cumulative return | Compounded `ret_m` over Dec 2021–Nov 2022 |
| `pre_bm_ratio` | Pre-period book-to-market ratio | Latest `filed` `StockholdersEquity` / `mktcap` in pre-period |

## 2. Pre-Determined Retail Attention (`data/processed/retail_attention.parquet`)

| Variable | Exact Definition |
|---|---|
| `att19_neg_log_mktcap` | $-\ln(\text{mean market cap in 2019})$ |
| `att19_neg_log_price` | $-\ln(\text{mean closing price in 2019})$ |
| `att19_log_turnover` | $\ln(\text{mean daily share turnover in 2019})$ |
| `att19_composite` | Equal-weighted mean of the three cross-sectionally $z$-scored 2019 components |
| `att19_high_retail` | `1.0` for Top Tercile (T3), `0.0` for Bottom Tercile (T1), `NaN` for Middle Tercile (T2) |
| `att21h2_high_retail` | Same composite constructed strictly over Jul–Dec 2021 (`2021H2` robustness) |

## 3. Market-Level Monthly Series (`data/processed/market_level_monthly.parquet`)

| Variable | Exact Definition |
|---|---|
| `corr_all`, `corr_high`, `corr_low` | Mean off-diagonal pairwise Pearson correlation of daily stock returns within month $t$ (all S&P 500, T3, T1) |
| `disp_all`, `disp_high`, `disp_low` | Cross-sectional SD of monthly stock returns `ret_m` in month $t$ |
| `vixcls`, `dgs10`, `dff`, `t10y2y` | Monthly means of FRED VIX, 10Y Treasury, Effective Fed Funds, and 10Y–2Y spread |

## 4. Part B Strategy Panel (`data/processed/partB_strategy_returns.parquet`)

| Variable | Exact Definition |
|---|---|
| `hml`, `smb`, `rmw`, `cma`, `mom`, `st_rev`, `lt_rev` | Kenneth French monthly factor returns (decimals, 1990–latest) |
| `small_mom`, `big_mom` | $2\times 3$ Size$\times$Momentum long-short spreads (`Small_HiPrior - Small_LoPrior`, `Big_HiPrior - Big_LoPrior`) |
| `osap_ew_all` | Equal-weighted monthly mean LS return across 212 `1_clear` / `2_likely` OSAP anomalies (1990–Dec 2025) |
| `osap_ew_info` | Equal-weighted monthly mean LS return across `Information` anomalies (`Accounting`, `Analyst`, `13F`, `Event`, `Other`) |
| `osap_ew_price` | Equal-weighted monthly mean LS return across `Price` anomalies (`Price`, `Trading`, `Options`) |
