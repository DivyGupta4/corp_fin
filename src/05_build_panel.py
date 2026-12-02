#!/usr/bin/env python3
"""Phase 2.5: Build validated daily, weekly, and monthly stock panels with sanity assertions."""

import json
import numpy as np
import pandas as pd
from utils import ROOT, get_logger, load_config, winsorise_series

PROC_DIR = ROOT / "data" / "processed"
RAW_DIR = ROOT / "data" / "raw"

SECTOR_ETF_MAP = {
    "Information Technology": "XLK",
    "Financials": "XLF",
    "Health Care": "XLV",
    "Energy": "XLE",
    "Industrials": "XLI",
    "Consumer Staples": "XLP",
    "Consumer Discretionary": "XLY",
    "Utilities": "XLU",
    "Materials": "XLB",
    "Real Estate": "XLRE",
    "Communication Services": "XLC",
}


def ols_resid_std_and_r2(y: np.ndarray, X: np.ndarray) -> tuple[float, float]:
    """Fast OLS residual std (ddof=k+1) and R^2 with intercept."""
    n = len(y)
    if n < X.shape[1] + 5:
        return np.nan, np.nan
    X_int = np.column_stack([np.ones(n), X])
    beta, _, _, _ = np.linalg.lstsq(X_int, y, rcond=None)
    resid = y - X_int @ beta
    tss = np.sum((y - y.mean()) ** 2)
    rss = np.sum(resid ** 2)
    if tss <= 1e-16:
        return np.nan, np.nan
    dof = max(n - X_int.shape[1], 1)
    resid_std = np.sqrt(rss / dof)
    r2 = max(0.0, min(1.0, 1.0 - rss / tss))
    return resid_std, r2


def main():
    logger = get_logger("05_build_panel")
    cfg = load_config()

    univ = pd.read_parquet(PROC_DIR / "universe.parquet")
    prices = pd.read_parquet(RAW_DIR / "prices_daily.parquet")
    bench = pd.read_parquet(RAW_DIR / "index_etfs_daily.parquet")
    ff_d = pd.read_parquet(PROC_DIR / "factors_daily.parquet")
    ff_m = pd.read_parquet(PROC_DIR / "factors_monthly.parquet")
    shares = pd.read_parquet(PROC_DIR / "edgar_shares.parquet")
    equity = pd.read_parquet(PROC_DIR / "edgar_equity.parquet")

    # Deduplicate and sort daily prices
    prices = prices.dropna(subset=["date", "adj_close", "close"]).copy()
    prices = prices.sort_values(["yf_ticker", "date"]).drop_duplicates(["yf_ticker", "date"], keep="last")

    # Map universe metadata
    meta_cols = ["ticker", "yf_ticker", "company", "gics_sector", "in_sp500_pit", "is_secondary_share_class"]
    df = prices.merge(univ[meta_cols].drop_duplicates("yf_ticker"), on="yf_ticker", how="inner")
    df = df.sort_values(["ticker", "date"]).reset_index(drop=True)

    # Daily returns (guard against stale gaps > 10 days)
    df["prev_adj"] = df.groupby("ticker")["adj_close"].shift(1)
    df["prev_date"] = df.groupby("ticker")["date"].shift(1)
    df["gap_days"] = (df["date"] - df["prev_date"]).dt.days
    df["ret"] = np.where(
        (df["gap_days"] <= 10) & (df["prev_adj"] > 0),
        df["adj_close"] / df["prev_adj"] - 1.0,
        np.nan,
    )
    # Remove non-positive price or extreme erroneous return spikes (> 200% or <= -100% only? Keep all real returns, log extreme)
    n_extreme = int((df["ret"].abs() > 1.0).sum())
    logger.info(f"Daily observations with |ret| > 100%: {n_extreme}")

    # Merge SEC EDGAR shares & book equity strictly by filed date (zero look-ahead)
    df["date"] = pd.to_datetime(df["date"]).astype("datetime64[ns]")
    shares_clean = shares.sort_values(["filed", "ticker"]).rename(columns={"val": "shares_out"}).copy()
    shares_clean["filed"] = pd.to_datetime(shares_clean["filed"]).astype("datetime64[ns]")
    df = df.sort_values(["date", "ticker"]).reset_index(drop=True)
    shares_clean = shares_clean.sort_values(["filed", "ticker"]).reset_index(drop=True)
    df = pd.merge_asof(
        df,
        shares_clean[["ticker", "filed", "shares_out"]],
        left_on="date",
        right_on="filed",
        by="ticker",
        direction="backward",
    ).drop(columns=["filed"])

    if not equity.empty:
        eq_clean = equity.sort_values(["filed", "ticker"]).rename(columns={"val": "book_equity"}).reset_index(drop=True)
        eq_clean["filed"] = pd.to_datetime(eq_clean["filed"]).astype("datetime64[ns]")
        df = pd.merge_asof(
            df,
            eq_clean[["ticker", "filed", "book_equity"]],
            left_on="date",
            right_on="filed",
            by="ticker",
            direction="backward",
        ).drop(columns=["filed"])
    else:
        df["book_equity"] = np.nan

    # Sanity assertion: no look-ahead in shares (already guaranteed by merge_asof direction='backward')
    assert df.duplicated(["ticker", "date"]).sum() == 0, "Duplicate (ticker, date) rows detected!"

    # Compute daily market cap, dollar volume, turnover, Amihud illiquidity
    df["dollar_vol"] = df["close"] * df["volume"]
    df["mktcap"] = np.where(df["shares_out"] > 0, df["close"] * df["shares_out"], np.nan)
    df["turnover"] = np.where((df["shares_out"] > 0) & (df["volume"] >= 0), df["volume"] / df["shares_out"], np.nan)
    df["amihud_d"] = np.where(df["dollar_vol"] > 0, (df["ret"].abs() / df["dollar_vol"]) * 1e6, np.nan)

    # Benchmark sector ETF daily returns
    bench["date"] = pd.to_datetime(bench["date"]).astype("datetime64[ns]")
    ff_d["date"] = pd.to_datetime(ff_d["date"]).astype("datetime64[ns]")
    bench = bench.sort_values(["yf_ticker", "date"]).drop_duplicates(["yf_ticker", "date"])
    bench["bench_ret"] = bench.groupby("yf_ticker")["adj_close"].pct_change()
    bench_wide = bench.pivot(index="date", columns="yf_ticker", values="bench_ret").reset_index()

    # Merge daily Fama-French factors and market/sector returns
    df = df.merge(ff_d, on="date", how="left")
    df = df.merge(bench_wide, on="date", how="left")

    df["sector_etf"] = df["gics_sector"].map(SECTOR_ETF_MAP).fillna("^GSPC")
    # Vectorised sector return lookup
    sec_ret = np.where(df["sector_etf"] == "^GSPC", df["^GSPC"], np.nan)
    for sec, etf in SECTOR_ETF_MAP.items():
        if etf in df.columns:
            mask = df["sector_etf"] == sec
            sec_ret = np.where(mask, df[etf], sec_ret)
    df["sector_ret"] = np.where(pd.isna(sec_ret), df.get("^GSPC", np.nan), sec_ret)
    df["ym"] = df["date"].dt.to_period("M").astype(str)
    df["yw"] = df["date"].dt.to_period("W-FRI").astype(str)

    # Save daily panel for primary S&P 500 + extended S&P 1500
    df.to_parquet(PROC_DIR / "panel_daily.parquet", index=False)
    logger.info(f"Saved panel_daily: {len(df)} rows, {df['ticker'].nunique()} tickers")

    # Build Stock-Month Panel
    min_days = cfg["universe"]["min_trading_days_month"]
    valid_d = df.dropna(subset=["ret"]).copy()
    valid_d["excess_ret_d"] = valid_d["ret"] - valid_d["rf"].fillna(0.0)
    valid_d["sec_excess_d"] = valid_d["sector_ret"] - valid_d["rf"].fillna(0.0)

    logger.info("Computing stock-month outcomes (volatility, IVOL, synchronicity, turnover, Amihud)...")
    valid_d = valid_d.sort_values(["ticker", "ym", "date"]).reset_index(drop=True)
    t_arr = valid_d["ticker"].to_numpy()
    ym_arr = valid_d["ym"].to_numpy()
    yf_arr = valid_d["yf_ticker"].to_numpy()
    sec_arr = valid_d["gics_sector"].to_numpy()
    sp500_arr = valid_d["in_sp500_pit"].to_numpy()
    dual_arr = valid_d["is_secondary_share_class"].to_numpy()
    set_etf_arr = valid_d["sector_etf"].to_numpy()

    ret_arr = valid_d["ret"].to_numpy(dtype=float)
    ex_arr = valid_d["excess_ret_d"].to_numpy(dtype=float)
    rf_arr = valid_d["rf"].fillna(0.0).to_numpy(dtype=float)
    ff5_mat = valid_d[["mkt_rf", "smb", "hml", "rmw", "cma"]].to_numpy(dtype=float)
    sec_ex_arr = valid_d["sec_excess_d"].to_numpy(dtype=float)
    turn_arr = valid_d["turnover"].to_numpy(dtype=float)
    ami_arr = valid_d["amihud_d"].to_numpy(dtype=float)
    mc_arr = valid_d["mktcap"].to_numpy(dtype=float)
    cl_arr = valid_d["close"].to_numpy(dtype=float)
    eq_arr = valid_d["book_equity"].to_numpy(dtype=float)

    n_tot = len(valid_d)
    boundaries = [0]
    if n_tot > 1:
        chg = (t_arr[1:] != t_arr[:-1]) | (ym_arr[1:] != ym_arr[:-1])
        boundaries.extend((np.flatnonzero(chg) + 1).tolist())
    boundaries.append(n_tot)

    monthly_rows = []
    for idx_b in range(len(boundaries) - 1):
        s, e = boundaries[idx_b], boundaries[idx_b + 1]
        n_g = e - s
        if n_g < min_days:
            continue
        r = ret_arr[s:e]
        realised_vol = float(np.std(r, ddof=1) * np.sqrt(252.0))
        m_ret = float(np.prod(1.0 + r) - 1.0)
        rf_m = float(np.prod(1.0 + rf_arr[s:e]) - 1.0)

        ex_g = ex_arr[s:e]
        ff_g = ff5_mat[s:e]
        ff_ok = (~np.isnan(ex_g)) & (~np.isnan(ff_g).any(axis=1))
        if ff_ok.sum() >= min_days:
            res5, _ = ols_resid_std_and_r2(ex_g[ff_ok], ff_g[ff_ok])
            res3, _ = ols_resid_std_and_r2(ex_g[ff_ok], ff_g[ff_ok, :3])
            ivol_ff5 = float(res5 * np.sqrt(252.0)) if not np.isnan(res5) else np.nan
            ivol_ff3 = float(res3 * np.sqrt(252.0)) if not np.isnan(res3) else np.nan
        else:
            ivol_ff5, ivol_ff3 = np.nan, np.nan

        se_g = sec_ex_arr[s:e]
        mkt_g = ff_g[:, 0]
        sync_ok = (~np.isnan(ex_g)) & (~np.isnan(mkt_g)) & (~np.isnan(se_g))
        if sync_ok.sum() >= min_days:
            if set_etf_arr[s] == "^GSPC":
                _, r2_sync = ols_resid_std_and_r2(ex_g[sync_ok], mkt_g[sync_ok, None])
            else:
                _, r2_sync = ols_resid_std_and_r2(ex_g[sync_ok], np.column_stack([mkt_g[sync_ok], se_g[sync_ok]]))
            if not np.isnan(r2_sync):
                r2_clip = np.clip(r2_sync, 1e-4, 1.0 - 1e-4)
                synchronicity = float(np.log(r2_clip / (1.0 - r2_clip)))
            else:
                synchronicity = np.nan
        else:
            r2_sync, synchronicity = np.nan, np.nan

        t_g = turn_arr[s:e]
        t_valid = t_g[~np.isnan(t_g)]
        mean_turn = float(t_valid.mean()) if len(t_valid) > 0 else np.nan
        log_turn = float(np.log(mean_turn)) if not np.isnan(mean_turn) and mean_turn > 0 else np.nan

        a_g = ami_arr[s:e]
        a_valid = a_g[~np.isnan(a_g)]
        mean_amihud = float(a_valid.mean()) if len(a_valid) > 0 else np.nan
        log_amihud = float(np.log1p(mean_amihud)) if not np.isnan(mean_amihud) and mean_amihud >= 0 else np.nan

        mc_g = mc_arr[s:e]
        mc_valid = mc_g[~np.isnan(mc_g)]
        mean_mktcap = float(mc_valid.mean()) if len(mc_valid) > 0 else np.nan

        mean_price = float(np.nanmean(cl_arr[s:e]))
        eq_g = eq_arr[s:e]
        eq_valid = eq_g[~np.isnan(eq_g)]
        mean_eq = float(eq_valid[-1]) if len(eq_valid) > 0 else np.nan

        monthly_rows.append({
            "ticker": t_arr[s],
            "yf_ticker": yf_arr[s],
            "gics_sector": sec_arr[s],
            "in_sp500_pit": bool(sp500_arr[s]),
            "is_secondary_share_class": bool(dual_arr[s]),
            "ym": ym_arr[s],
            "n_days": n_g,
            "ret_m": m_ret,
            "excess_ret_m": m_ret - rf_m,
            "realised_vol": realised_vol,
            "ivol_ff5": ivol_ff5,
            "ivol_ff3": ivol_ff3,
            "r2_sync": r2_sync,
            "synchronicity": synchronicity,
            "turnover_m": mean_turn,
            "log_turnover": log_turn,
            "amihud_illiq": mean_amihud,
            "log_amihud": log_amihud,
            "mktcap_m": mean_mktcap,
            "price_m": mean_price,
            "book_equity_m": mean_eq,
        })

    pm = pd.DataFrame(monthly_rows)
    pm["date"] = pd.to_datetime(pm["ym"] + "-01") + pd.offsets.MonthEnd(0)
    pm = pm.sort_values(["ticker", "date"]).reset_index(drop=True)
    assert pm.duplicated(["ticker", "ym"]).sum() == 0, "Duplicate (ticker, ym) in monthly panel!"

    # Merge monthly FF5 + Mom and compute trailing 36m (t-36..t-1) out-of-sample FF5+Mom abnormal returns
    pm = pm.merge(ff_m.drop(columns=["date"]), on="ym", how="left")
    factor_cols = ["mkt_rf", "smb", "hml", "rmw", "cma", "mom"]
    pm["abn_ret_ff5m"] = np.nan
    for ticker, idx in pm.groupby("ticker", sort=False).groups.items():
        sub = pm.loc[idx].sort_values("date")
        if len(sub) < 25:
            continue
        vals_y = sub["excess_ret_m"].to_numpy()
        vals_X = sub[factor_cols].to_numpy()
        abn = np.full(len(sub), np.nan)
        for pos in range(24, len(sub)):
            start_pos = max(0, pos - 36)
            y_win = vals_y[start_pos:pos]
            X_win = vals_X[start_pos:pos]
            valid_mask = (~np.isnan(y_win)) & (~np.isnan(X_win).any(axis=1))
            if valid_mask.sum() >= 24 and not np.isnan(vals_y[pos]) and not np.isnan(vals_X[pos]).any():
                X_int = np.column_stack([np.ones(valid_mask.sum()), X_win[valid_mask]])
                beta, _, _, _ = np.linalg.lstsq(X_int, y_win[valid_mask], rcond=None)
                # Expected return uses factor loadings beta[1:] (alpha_hat = 0 for abnormal return benchmark)
                exp_r = vals_X[pos] @ beta[1:]
                abn[pos] = vals_y[pos] - exp_r
        pm.loc[sub.index, "abn_ret_ff5m"] = abn

    # Abnormal turnover relative to stock's own pre-period mean (pre-Dec 2022 in main window or 2021-12..2022-11)
    pre_mask = (pm["ym"] >= "2021-12") & (pm["ym"] <= "2022-11")
    pre_turn_mean = pm.loc[pre_mask].groupby("ticker")["log_turnover"].mean().rename("pre_mean_log_turn")
    pm = pm.merge(pre_turn_mean, on="ticker", how="left")
    pm["abn_turnover"] = pm["log_turnover"] - pm["pre_mean_log_turn"]

    # Winsorise continuous outcomes at 1/99
    wl, wh = cfg["universe"]["winsor_lower"], cfg["universe"]["winsor_upper"]
    for col in [
        "realised_vol", "ivol_ff5", "ivol_ff3", "r2_sync", "synchronicity",
        "log_turnover", "abn_turnover", "abn_ret_ff5m", "excess_ret_m", "amihud_illiq", "log_amihud"
    ]:
        pm[col] = winsorise_series(pm[col], wl, wh)

    # Pre-period characteristics (measured strictly before Dec 2022: Dec 2021 - Nov 2022)
    pre_df = pm[pre_mask].copy()
    pre_chars = pre_df.groupby("ticker").agg(
        pre_log_mktcap=("mktcap_m", lambda s: np.log(s.mean()) if s.notna().any() and s.mean() > 0 else np.nan),
        pre_vol=("realised_vol", "mean"),
        pre_mom_12=("ret_m", lambda s: float(np.prod(1.0 + s.dropna()) - 1.0) if len(s.dropna()) >= 9 else np.nan),
        pre_bm=("book_equity_m", "last"),
        pre_mktcap=("mktcap_m", "last"),
    ).reset_index()
    pre_chars["pre_bm_ratio"] = np.where(
        (pre_chars["pre_mktcap"] > 0) & pre_chars["pre_bm"].notna(),
        pre_chars["pre_bm"] / pre_chars["pre_mktcap"],
        np.nan,
    )
    pre_chars["pre_bm_ratio"] = winsorise_series(pre_chars["pre_bm_ratio"], wl, wh)
    pm = pm.merge(
        pre_chars[["ticker", "pre_log_mktcap", "pre_vol", "pre_mom_12", "pre_bm_ratio"]],
        on="ticker",
        how="left",
    )

    pm.to_parquet(PROC_DIR / "panel_monthly.parquet", index=False)
    logger.info(f"Saved panel_monthly: {len(pm)} rows, {pm['ticker'].nunique()} tickers")

    # Build Stock-Week Panel (for weekly robustness)
    valid_w = valid_d.groupby(["ticker", "yw"], as_index=False).agg(
        yf_ticker=("yf_ticker", "first"),
        gics_sector=("gics_sector", "first"),
        in_sp500_pit=("in_sp500_pit", "first"),
        is_secondary_share_class=("is_secondary_share_class", "first"),
        date=("date", "max"),
        n_days=("ret", "count"),
        ret_w=("ret", lambda s: float(np.prod(1.0 + s) - 1.0)),
        realised_vol_w=("ret", lambda s: float(np.std(s, ddof=1) * np.sqrt(252.0)) if len(s) >= 3 else np.nan),
        turnover_w=("turnover", "mean"),
        amihud_w=("amihud_d", "mean"),
    )
    valid_w = valid_w[valid_w["n_days"] >= 3].copy()
    valid_w["log_turnover_w"] = np.where(valid_w["turnover_w"] > 0, np.log(valid_w["turnover_w"]), np.nan)
    pre_w_mask = (valid_w["date"] >= "2021-12-01") & (valid_w["date"] <= "2022-11-30")
    pre_w_turn = valid_w.loc[pre_w_mask].groupby("ticker")["log_turnover_w"].mean().rename("pre_turn_w")
    valid_w = valid_w.merge(pre_w_turn, on="ticker", how="left")
    valid_w["abn_turnover_w"] = valid_w["log_turnover_w"] - valid_w["pre_turn_w"]
    for col in ["realised_vol_w", "abn_turnover_w", "amihud_w"]:
        valid_w[col] = winsorise_series(valid_w[col], wl, wh)
    valid_w.to_parquet(PROC_DIR / "panel_weekly.parquet", index=False)
    logger.info(f"Saved panel_weekly: {len(valid_w)} rows")


if __name__ == "__main__":
    main()
