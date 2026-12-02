#!/usr/bin/env python3
"""Phase 3.2: Market- and group-level monthly correlation, dispersion, and ITS regressions."""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from utils import ROOT, get_logger, load_config

PROC_DIR = ROOT / "data" / "processed"


def avg_pairwise_corr(wide_ret: pd.DataFrame) -> float:
    """Average off-diagonal pairwise Pearson correlation across stocks with >=15 obs in a month."""
    valid_cols = wide_ret.columns[wide_ret.notna().sum() >= 15]
    if len(valid_cols) < 10:
        return np.nan
    corr_mat = wide_ret[valid_cols].corr().to_numpy()
    n = corr_mat.shape[0]
    mask = ~np.eye(n, dtype=bool)
    vals = corr_mat[mask]
    vals = vals[~np.isnan(vals)]
    return float(np.mean(vals)) if len(vals) > 0 else np.nan


def fit_nw(df: pd.DataFrame, y_col: str, x_cols: list[str], lags: int = 6):
    sub = df[[y_col] + x_cols].dropna().copy()
    X = sm.add_constant(sub[x_cols])
    mod = sm.OLS(sub[y_col], X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return mod, len(sub)


def main():
    logger = get_logger("08_partA_market_level")
    cfg = load_config()

    daily = pd.read_parquet(PROC_DIR / "panel_daily.parquet")
    pm = pd.read_parquet(PROC_DIR / "panel_monthly.parquet")
    att = pd.read_parquet(PROC_DIR / "retail_attention.parquet")
    macro_m = pd.read_parquet(PROC_DIR / "macro_monthly.parquet")
    ff_m = pd.read_parquet(PROC_DIR / "factors_monthly.parquet")

    sp500_d = daily[daily["in_sp500_pit"] & (~daily["is_secondary_share_class"])].dropna(subset=["ret"]).copy()
    sp500_d = sp500_d.merge(att[["ticker", "att19_high_retail"]], on="ticker", how="left")

    sp500_m = pm[pm["in_sp500_pit"] & (~pm["is_secondary_share_class"])].copy()
    sp500_m = sp500_m.merge(att[["ticker", "att19_high_retail"]], on="ticker", how="left")

    rows = []
    for ym, g_d in sp500_d.groupby("ym", sort=True):
        wide_all = g_d.pivot(index="date", columns="ticker", values="ret")
        corr_all = avg_pairwise_corr(wide_all)

        g_hi = g_d[g_d["att19_high_retail"] == 1.0]
        g_lo = g_d[g_d["att19_high_retail"] == 0.0]
        corr_hi = avg_pairwise_corr(g_hi.pivot(index="date", columns="ticker", values="ret")) if not g_hi.empty else np.nan
        corr_lo = avg_pairwise_corr(g_lo.pivot(index="date", columns="ticker", values="ret")) if not g_lo.empty else np.nan

        g_m = sp500_m[sp500_m["ym"] == ym]
        disp_all = float(g_m["ret_m"].std(ddof=1)) if g_m["ret_m"].notna().sum() >= 20 else np.nan
        disp_hi = float(g_m.loc[g_m["att19_high_retail"] == 1.0, "ret_m"].std(ddof=1))
        disp_lo = float(g_m.loc[g_m["att19_high_retail"] == 0.0, "ret_m"].std(ddof=1))
        vol_all = float(g_m["realised_vol"].mean())
        vol_hi = float(g_m.loc[g_m["att19_high_retail"] == 1.0, "realised_vol"].mean())
        vol_lo = float(g_m.loc[g_m["att19_high_retail"] == 0.0, "realised_vol"].mean())
        sync_all = float(g_m["r2_sync"].mean())
        turn_hi = float(g_m.loc[g_m["att19_high_retail"] == 1.0, "abn_turnover"].mean())
        turn_lo = float(g_m.loc[g_m["att19_high_retail"] == 0.0, "abn_turnover"].mean())

        rows.append({
            "ym": ym,
            "corr_all": corr_all,
            "corr_high": corr_hi,
            "corr_low": corr_lo,
            "corr_diff": corr_hi - corr_lo if pd.notna(corr_hi) and pd.notna(corr_lo) else np.nan,
            "disp_all": disp_all,
            "disp_high": disp_hi,
            "disp_low": disp_lo,
            "disp_diff": disp_hi - disp_lo if pd.notna(disp_hi) and pd.notna(disp_lo) else np.nan,
            "vol_all": vol_all,
            "vol_high": vol_hi,
            "vol_low": vol_lo,
            "sync_all": sync_all,
            "abn_turn_high": turn_hi,
            "abn_turn_low": turn_lo,
        })

    ts = pd.DataFrame(rows).sort_values("ym").reset_index(drop=True)
    ts["date"] = pd.to_datetime(ts["ym"] + "-01") + pd.offsets.MonthEnd(0)
    ts = ts.merge(macro_m, on="ym", how="left").merge(ff_m[["ym", "mkt_rf"]], on="ym", how="left")

    # Interrupted Time Series variables around Dec 2022 (post Nov 30 2022)
    ts["ym_period"] = pd.PeriodIndex(ts["ym"], freq="M")
    event_p = pd.Period("2022-12", freq="M")
    ts["rel_month"] = (ts["ym_period"] - event_p).apply(lambda x: x.n)
    ts["post"] = (ts["rel_month"] >= 0).astype(float)
    ts["trend"] = np.arange(len(ts), dtype=float)
    ts["post_trend"] = ts["post"] * ts["rel_month"]
    ts["mkt_abs"] = ts["mkt_rf"].abs()
    ts["vix_z"] = (ts["vixcls"] - ts["vixcls"].mean()) / ts["vixcls"].std()

    ts.to_parquet(PROC_DIR / "market_level_monthly.parquet", index=False)
    ts.to_csv(PROC_DIR / "market_level_monthly.csv", index=False)

    # Market-level regressions (2017-01 to latest, plus excluding COVID Mar-Jun 2020 check)
    reg_rows = []
    lags = cfg["part_b"]["newey_west_lags"]
    macro_ctrls = ["vixcls", "dgs10", "dff", "t10y2y", "mkt_rf", "mkt_abs"]
    its_cols = ["post", "trend", "post_trend"] + macro_ctrls

    for sample_name, sub_df in [
        ("full_2017_2026", ts),
        ("ex_covid_2020", ts[~((ts["ym"] >= "2020-03") & (ts["ym"] <= "2020-06"))]),
        ("sym_24m", ts[(ts["rel_month"] >= -24) & (ts["rel_month"] <= 23)]),
    ]:
        for y in ["corr_all", "corr_diff", "disp_all", "disp_diff", "vol_all"]:
            mod, n_obs = fit_nw(sub_df, y, its_cols, lags=lags)
            for param in ["post", "trend", "post_trend", "vixcls", "dgs10", "dff", "t10y2y", "mkt_rf"]:
                b = float(mod.params[param])
                se = float(mod.bse[param])
                reg_rows.append({
                    "sample": sample_name,
                    "outcome": y,
                    "param": param,
                    "coef": b,
                    "se": se,
                    "pvalue": float(mod.pvalues[param]),
                    "ci_lo": b - 1.96 * se,
                    "ci_hi": b + 1.96 * se,
                    "r2": float(mod.rsquared),
                    "n_obs": n_obs,
                })
            if sample_name == "full_2017_2026":
                logger.info(
                    f"Market ITS {y}: post={mod.params['post']:.4f} (p={mod.pvalues['post']:.4f}), "
                    f"post_trend={mod.params['post_trend']:.5f} (p={mod.pvalues['post_trend']:.4f}), R2={mod.rsquared:.3f}"
                )

    pd.DataFrame(reg_rows).to_csv(PROC_DIR / "partA_market_regressions.csv", index=False)


if __name__ == "__main__":
    main()
