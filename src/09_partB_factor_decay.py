#!/usr/bin/env python3
"""Phase 4: Part B Factor & Anomaly Decay, Rolling Alphas, Structural Breaks, and Heterogeneity."""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from utils import ROOT, get_logger, load_config, set_all_seeds

PROC_DIR = ROOT / "data" / "processed"
RAW_DIR = ROOT / "data" / "raw"

INFO_CATS = {"Accounting", "Analyst", "13F", "Event", "Other"}
PRICE_CATS = {"Price", "Trading", "Options"}


def fit_nw_reg(df: pd.DataFrame, y_col: str, x_cols: list[str], lags: int = 6):
    sub = df[[y_col] + x_cols].dropna().copy()
    X = sm.add_constant(sub[x_cols])
    res = sm.OLS(sub[y_col], X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return res, len(sub)


def sup_wald_series(y: np.ndarray, trend: np.ndarray, trim: float = 0.15) -> tuple[np.ndarray, float, int]:
    """Compute Quandt-Andrews Wald sequence across trimmed candidate break indices."""
    T = len(y)
    lo = int(np.floor(trim * T))
    hi = int(np.ceil((1.0 - trim) * T))
    walds = np.full(T, np.nan)
    for tau in range(lo, hi):
        post = (np.arange(T) >= tau).astype(float)
        X = np.column_stack([np.ones(T), post, trend])
        mod = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": 6})
        b = mod.params[1]
        se = mod.bse[1]
        if se > 0:
            walds[tau] = (b / se) ** 2
    valid_idx = np.nanargmax(walds)
    return walds, float(walds[valid_idx]), int(valid_idx)


def bai_perron_1_and_2(y: np.ndarray, trend: np.ndarray, trim: float = 0.15) -> dict:
    """Exact grid-search Bai-Perron (1998, 2003) for 1 and 2 structural breaks in mean+level shift."""
    T = len(y)
    h = max(int(np.floor(trim * T)), 12)
    X_base = np.column_stack([np.ones(T), trend])
    ssr0 = float(np.sum(sm.OLS(y, X_base).fit().resid ** 2))

    # 1 break
    best1_ssr = np.inf
    best1_tau = -1
    for t1 in range(h, T - h + 1):
        d1 = (np.arange(T) >= t1).astype(float)
        X1 = np.column_stack([np.ones(T), d1, trend])
        ssr = float(np.sum(sm.OLS(y, X1).fit().resid ** 2))
        if ssr < best1_ssr:
            best1_ssr = ssr
            best1_tau = t1

    # 2 breaks
    best2_ssr = np.inf
    best2_taus = (-1, -1)
    for t1 in range(h, T - 2 * h + 1):
        d1 = (np.arange(T) >= t1).astype(float)
        for t2 in range(t1 + h, T - h + 1):
            d2 = (np.arange(T) >= t2).astype(float)
            X2 = np.column_stack([np.ones(T), d1, d2, trend])
            ssr = float(np.sum(sm.OLS(y, X2).fit().resid ** 2))
            if ssr < best2_ssr:
                best2_ssr = ssr
                best2_taus = (t1, t2)

    # UDmax / SupF(1|0) and SupF(2|1)
    f_1_0 = ((ssr0 - best1_ssr) / 1.0) / (best1_ssr / (T - 3))
    f_2_1 = ((best1_ssr - best2_ssr) / 1.0) / (best2_ssr / (T - 4))
    return {
        "best1_idx": best1_tau,
        "f_1_vs_0": float(f_1_0),
        "best2_idx1": best2_taus[0],
        "best2_idx2": best2_taus[1],
        "f_2_vs_1": float(f_2_1),
    }


def rolling_alpha_sharpe(df: pd.DataFrame, ret_col: str, ff_cols: list[str], win: int = 36) -> pd.DataFrame:
    cols_needed = list(dict.fromkeys(["ym", "date", ret_col] + ff_cols))
    sub = df[cols_needed].dropna().sort_values("date").reset_index(drop=True)
    rows = []
    for i in range(win - 1, len(sub)):
        w = sub.iloc[i - win + 1 : i + 1]
        r = w[ret_col].to_numpy()
        mean_r = float(np.mean(r))
        sd_r = float(np.std(r, ddof=1))
        sharpe_ann = (mean_r / sd_r) * np.sqrt(12.0) if sd_r > 0 else np.nan
        # Alpha wrt remaining factors (exclude ret_col itself if in ff_cols)
        rhs_cols = [c for c in ff_cols if c != ret_col]
        if rhs_cols:
            X = sm.add_constant(w[rhs_cols].to_numpy())
            alpha = float(sm.OLS(r, X).fit().params[0])
        else:
            alpha = mean_r
        rows.append({
            "ym": sub.loc[i, "ym"],
            "date": sub.loc[i, "date"],
            "mean_ret": mean_r,
            "alpha_m": alpha,
            "alpha_ann": alpha * 12.0,
            "sharpe_ann": sharpe_ann,
        })
    return pd.DataFrame(rows)


def main():
    logger = get_logger("09_partB_factor_decay")
    cfg = load_config()
    set_all_seeds(cfg["project"]["seed"])
    lags = cfg["part_b"]["newey_west_lags"]

    ff_m = pd.read_parquet(PROC_DIR / "factors_monthly.parquet")
    mom10 = pd.read_parquet(PROC_DIR / "french_mom_10_monthly.parquet")
    sz_mom = pd.read_parquet(PROC_DIR / "french_size_mom_6_monthly.parquet")
    macro_m = pd.read_parquet(PROC_DIR / "macro_monthly.parquet")

    # Build Ken French strategy panel from 1990-01 onwards
    kf = ff_m.merge(mom10.drop(columns=["date"]), on="ym", how="left").merge(
        sz_mom.drop(columns=["date"]), on="ym", how="left"
    )
    if "hi_prior" in kf.columns and "lo_prior" in kf.columns:
        kf["mom_10_1"] = kf["hi_prior"] - kf["lo_prior"]
    if "small_hiprior" in kf.columns and "small_loprior" in kf.columns:
        kf["small_mom"] = kf["small_hiprior"] - kf["small_loprior"]
    if "big_hiprior" in kf.columns and "big_loprior" in kf.columns:
        kf["big_mom"] = kf["big_hiprior"] - kf["big_loprior"]

    kf = kf[kf["ym"] >= cfg["part_b"]["french_start"]].sort_values("date").reset_index(drop=True)
    kf = kf.merge(macro_m[["ym", "vixcls", "dgs10", "dff"]], on="ym", how="left")
    kf["post"] = (kf["ym"] >= cfg["dates"]["event_month"]).astype(float)
    kf["trend"] = np.arange(len(kf), dtype=float) / 12.0  # in years

    # OSAP Anomalies (1_clear & 2_likely published anomalies; convert percent -> decimal!)
    osap_raw = pd.read_parquet(RAW_DIR / "osap" / "PredictorPortsFull.parquet")
    sig_doc = pd.read_csv(RAW_DIR / "osap" / "SignalDoc.csv")
    sig_doc["signalname"] = sig_doc["Acronym"].astype(str).str.strip()
    sig_doc["channel"] = np.where(
        sig_doc["Cat.Data"].isin(INFO_CATS), "Information",
        np.where(sig_doc["Cat.Data"].isin(PRICE_CATS), "Price", "Other")
    )
    # Keep clear/likely anomalies (212 signals)
    valid_sigs = sig_doc[sig_doc["Predictability in OP"].isin(["1_clear", "2_likely"])].copy()
    valid_sigs.to_csv(PROC_DIR / "osap_signal_classification.csv", index=False)

    osap_ls = osap_raw[osap_raw["port"] == "LS"].copy()
    osap_ls["ret"] = osap_ls["ret"] / 100.0  # Convert percent to decimal!
    assert osap_ls["ret"].std() < 0.20, "OSAP returns look like percent instead of decimal!"
    osap_ls["date"] = pd.to_datetime(osap_ls["date"])
    osap_ls["ym"] = osap_ls["date"].dt.to_period("M").astype(str)
    osap_ls = osap_ls[osap_ls["ym"] >= cfg["part_b"]["french_start"]].merge(
        valid_sigs[["signalname", "Cat.Data", "Cat.Economic", "channel", "Year", "Authors"]],
        on="signalname",
        how="inner",
    )

    # Aggregate equal-weighted composites: All OSAP, Info-intensive, Price-based
    osap_all_m = osap_ls.groupby("ym", as_index=False)["ret"].mean().rename(columns={"ret": "osap_ew_all"})
    osap_info_m = (
        osap_ls[osap_ls["channel"] == "Information"]
        .groupby("ym", as_index=False)["ret"]
        .mean()
        .rename(columns={"ret": "osap_ew_info"})
    )
    osap_price_m = (
        osap_ls[osap_ls["channel"] == "Price"]
        .groupby("ym", as_index=False)["ret"]
        .mean()
        .rename(columns={"ret": "osap_ew_price"})
    )

    kf = (
        kf.merge(osap_all_m, on="ym", how="left")
        .merge(osap_info_m, on="ym", how="left")
        .merge(osap_price_m, on="ym", how="left")
    )
    kf["osap_info_minus_price"] = kf["osap_ew_info"] - kf["osap_ew_price"]
    kf.to_parquet(PROC_DIR / "partB_strategy_returns.parquet", index=False)

    # 1. Pre/post regressions + MDE/Power + Break tests for core strategies
    strategies = [
        ("hml", "Value (HML)"),
        ("smb", "Size (SMB)"),
        ("rmw", "Profitability (RMW)"),
        ("cma", "Investment (CMA)"),
        ("mom", "Momentum (UMD)"),
        ("st_rev", "Short-Term Reversal"),
        ("lt_rev", "Long-Term Reversal"),
        ("mom_10_1", "Momentum (D10-D1)"),
        ("small_mom", "Small-Cap Momentum"),
        ("big_mom", "Large-Cap Momentum"),
        ("osap_ew_all", "OSAP All Anomalies (EW)"),
        ("osap_ew_info", "OSAP Info-Intensive (EW)"),
        ("osap_ew_price", "OSAP Price/Technical (EW)"),
        ("osap_info_minus_price", "OSAP Info minus Price"),
    ]

    reg_rows = []
    break_rows = []
    supwald_curves = []

    for col, label in strategies:
        if col not in kf.columns or kf[col].dropna().empty:
            continue
        sub = kf[["ym", "date", col, "post", "trend", "vixcls", "dgs10", "dff"]].dropna().reset_index(drop=True)
        # Spec A: Trend-adjusted pre/post (no macro)
        m1, n_obs = fit_nw_reg(sub, col, ["post", "trend"], lags=lags)
        # Spec B: Trend + Macro controls (VIX, 10Y, Fed Funds)
        m2, _ = fit_nw_reg(sub, col, ["post", "trend", "vixcls", "dgs10", "dff"], lags=lags)

        for spec_name, mod in [("trend_only", m1), ("trend_macro", m2)]:
            b = float(mod.params["post"])
            se = float(mod.bse["post"])
            pre_mean = float(sub.loc[sub["post"] == 0, col].mean())
            post_mean = float(sub.loc[sub["post"] == 1, col].mean())
            # 80% power Minimum Detectable Effect = (z_{0.975} + z_{0.80}) * SE = 2.802 * SE
            mde_m = 2.8016 * se
            reg_rows.append({
                "strategy": col,
                "label": label,
                "spec": spec_name,
                "pre_mean_m": pre_mean,
                "post_mean_m": post_mean,
                "post_coef_m": b,
                "se_m": se,
                "pvalue": float(mod.pvalues["post"]),
                "ci_lo_m": b - 1.96 * se,
                "ci_hi_m": b + 1.96 * se,
                "post_coef_ann_pct": b * 12.0 * 100.0,
                "mde_80_m_bps": mde_m * 10000.0,
                "mde_80_ann_pct": mde_m * 12.0 * 100.0,
                "trend_coef_m": float(mod.params["trend"]),
                "n_obs": n_obs,
                "n_post": int((sub["post"] == 1).sum()),
            })

        # Quandt-Andrews sup-Wald & Bai-Perron break tests
        y_arr = sub[col].to_numpy()
        tr_arr = sub["trend"].to_numpy()
        walds, sup_w, sup_idx = sup_wald_series(y_arr, tr_arr, trim=cfg["part_b"]["sup_wald_trim"])
        bp = bai_perron_1_and_2(y_arr, tr_arr, trim=cfg["part_b"]["sup_wald_trim"])

        # Direct Wald statistic at Dec 2022 (even if inside 15% right tail) & percentile across [60, T-12]
        nov_mask = sub["ym"] == cfg["dates"]["event_month"]
        if nov_mask.any():
            m_nov, _ = fit_nw_reg(sub, col, ["post", "trend"], lags=lags)
            w_nov = float((m_nov.params["post"] / m_nov.bse["post"]) ** 2) if m_nov.bse["post"] > 0 else np.nan
        else:
            w_nov = np.nan
        # Build full candidate Wald sequence [60, T-12] for plotting & percentile
        T_sub = len(sub)
        full_walds = np.full(T_sub, np.nan)
        for tau_i in range(60, T_sub - 12):
            d_i = (np.arange(T_sub) >= tau_i).astype(float)
            X_i = np.column_stack([np.ones(T_sub), d_i, tr_arr])
            mod_i = sm.OLS(y_arr, X_i).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
            if mod_i.bse[1] > 0:
                full_walds[tau_i] = (mod_i.params[1] / mod_i.bse[1]) ** 2
        valid_w = full_walds[~np.isnan(full_walds)]
        pct_nov = float(np.mean(valid_w <= w_nov) * 100.0) if not np.isnan(w_nov) and len(valid_w) > 0 else np.nan

        break_rows.append({
            "strategy": col,
            "label": label,
            "sup_wald": sup_w,
            "sup_break_ym": sub.loc[sup_idx, "ym"],
            "wald_nov2022": w_nov,
            "nov2022_wald_pct": pct_nov,
            "bp_break1_ym": sub.loc[bp["best1_idx"], "ym"] if bp["best1_idx"] >= 0 else "",
            "bp_f_1_vs_0": bp["f_1_vs_0"],
            "bp_break2a_ym": sub.loc[bp["best2_idx1"], "ym"] if bp["best2_idx1"] >= 0 else "",
            "bp_break2b_ym": sub.loc[bp["best2_idx2"], "ym"] if bp["best2_idx2"] >= 0 else "",
            "bp_f_2_vs_1": bp["f_2_vs_1"],
            "sample_start_ym": sub["ym"].iloc[0],
            "sample_end_ym": sub["ym"].iloc[-1],
        })
        for idx_t, w_val in enumerate(full_walds):
            if not np.isnan(w_val):
                supwald_curves.append({
                    "strategy": col,
                    "label": label,
                    "ym": sub.loc[idx_t, "ym"],
                    "date": sub.loc[idx_t, "date"],
                    "wald": float(w_val),
                })

        logger.info(
            f"Part B {col}: post={m1.params['post']*1200:.2f}%/yr (p={m1.pvalues['post']:.4f}), "
            f"MDE={2.8016*m1.bse['post']*1200:.2f}%/yr, supW={sup_w:.2f}@{sub.loc[sup_idx,'ym']}"
        )

    pd.DataFrame(reg_rows).to_csv(PROC_DIR / "partB_decay_regressions.csv", index=False)
    pd.DataFrame(break_rows).to_csv(PROC_DIR / "partB_structural_breaks.csv", index=False)
    pd.DataFrame(supwald_curves).to_parquet(PROC_DIR / "partB_supwald_curves.parquet", index=False)

    # 2. Rolling 36- and 60-month alphas and Sharpe ratios
    roll_frames = []
    ff5_cols = ["mkt_rf", "smb", "hml", "rmw", "cma"]
    for win in cfg["part_b"]["rolling_windows_months"]:
        for col, label in [
            ("hml", "Value (HML)"),
            ("mom", "Momentum (UMD)"),
            ("rmw", "Profitability (RMW)"),
            ("osap_ew_all", "OSAP All"),
            ("osap_ew_info", "OSAP Info"),
            ("osap_ew_price", "OSAP Price"),
        ]:
            if col not in kf.columns:
                continue
            rdf = rolling_alpha_sharpe(kf, col, ff5_cols, win=win)
            rdf["strategy"] = col
            rdf["label"] = label
            rdf["window_m"] = win
            roll_frames.append(rdf)
    pd.concat(roll_frames, ignore_index=True).to_parquet(PROC_DIR / "partB_rolling_stats.parquet", index=False)

    # 3. Anomaly-by-anomaly cross-section & panel heterogeneity test (Info vs Price)
    osap_panel = osap_ls[osap_ls["channel"].isin(["Information", "Price"])].copy()
    osap_panel["post"] = (osap_panel["ym"] >= cfg["dates"]["event_month"]).astype(float)
    osap_panel["is_info"] = (osap_panel["channel"] == "Information").astype(float)
    osap_panel["post_pub"] = (osap_panel["date"].dt.year > osap_panel["Year"]).astype(float)
    # Time index in years since 1990
    ym_p = pd.PeriodIndex(osap_panel["ym"], freq="M")
    osap_panel["trend"] = (ym_p - pd.Period("1990-01", freq="M")).map(lambda x: x.n) / 12.0

    # Per-anomaly pre/post decay slopes
    indiv_rows = []
    for sig, g in osap_panel.groupby("signalname"):
        if (g["post"] == 0).sum() < 60 or (g["post"] == 1).sum() < 12:
            continue
        g = g.sort_values("date")
        m_sig, n_sig = fit_nw_reg(g, "ret", ["post", "trend", "post_pub"], lags=lags)
        indiv_rows.append({
            "signalname": sig,
            "channel": g["channel"].iloc[0],
            "cat_data": g["Cat.Data"].iloc[0],
            "pub_year": int(g["Year"].iloc[0]),
            "pre_mean_m": float(g.loc[g["post"] == 0, "ret"].mean()),
            "post_mean_m": float(g.loc[g["post"] == 1, "ret"].mean()),
            "post_coef_m": float(m_sig.params["post"]),
            "se_m": float(m_sig.bse["post"]),
            "pvalue": float(m_sig.pvalues["post"]),
        })
    indiv_df = pd.DataFrame(indiv_rows)
    indiv_df.to_csv(PROC_DIR / "partB_osap_individual_anomalies.csv", index=False)

    # Group comparison summary + two-sample Welch test + panel DiD across anomalies (signal FE + month FE)
    from linearmodels.panel import PanelOLS
    osap_panel["ym_num"] = ym_p.astype(int)
    osap_panel["info_post"] = osap_panel["is_info"] * osap_panel["post"]
    osap_panel["info_post_pub"] = osap_panel["is_info"] * osap_panel["post_pub"]
    sub_pan = osap_panel.set_index(["signalname", "ym_num"])
    pan_res = PanelOLS(
        sub_pan["ret"],
        sub_pan[["info_post", "post_pub", "info_post_pub"]],
        entity_effects=True,
        time_effects=True,
    ).fit(cov_type="clustered", cluster_entity=True, cluster_time=True)

    info_coefs = indiv_df.loc[indiv_df["channel"] == "Information", "post_coef_m"]
    price_coefs = indiv_df.loc[indiv_df["channel"] == "Price", "post_coef_m"]
    t_het, p_het = stats.ttest_ind(info_coefs, price_coefs, equal_var=False)

    het_summary = pd.DataFrame([
        {
            "test": "Info anomalies mean post shift (monthly bps)",
            "n_signals": len(info_coefs),
            "estimate": float(info_coefs.mean() * 10000.0),
            "se": float(info_coefs.std(ddof=1) / np.sqrt(len(info_coefs)) * 10000.0),
            "pvalue": float(stats.ttest_1samp(info_coefs, 0.0).pvalue),
        },
        {
            "test": "Price anomalies mean post shift (monthly bps)",
            "n_signals": len(price_coefs),
            "estimate": float(price_coefs.mean() * 10000.0),
            "se": float(price_coefs.std(ddof=1) / np.sqrt(len(price_coefs)) * 10000.0),
            "pvalue": float(stats.ttest_1samp(price_coefs, 0.0).pvalue),
        },
        {
            "test": "Welch diff (Info - Price, monthly bps)",
            "n_signals": len(indiv_df),
            "estimate": float((info_coefs.mean() - price_coefs.mean()) * 10000.0),
            "se": np.nan,
            "pvalue": float(p_het),
        },
        {
            "test": "Panel DiD Info x Post (TWFE, monthly bps)",
            "n_signals": int(sub_pan.index.get_level_values(0).nunique()),
            "estimate": float(pan_res.params["info_post"] * 10000.0),
            "se": float(pan_res.std_errors["info_post"] * 10000.0),
            "pvalue": float(pan_res.pvalues["info_post"]),
        },
    ])
    het_summary.to_csv(PROC_DIR / "partB_heterogeneity_summary.csv", index=False)
    logger.info("Heterogeneity summary:\n" + het_summary.to_string(index=False))

    # 4. Randomisation inference for Nov 2022 across candidate break dates (Part B)
    ri_rows = []
    for col in ["hml", "mom", "osap_ew_all", "osap_ew_info", "osap_ew_price"]:
        if col not in kf.columns:
            continue
        sub = kf[["ym", col, "trend"]].dropna().reset_index(drop=True)
        T = len(sub)
        lo, hi = 60, T - 12  # candidate dates with >=5y pre and >=1y post
        for tau in range(lo, hi):
            d = (np.arange(T) >= tau).astype(float)
            X = np.column_stack([np.ones(T), d, sub["trend"].to_numpy()])
            m = sm.OLS(sub[col].to_numpy(), X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
            ri_rows.append({
                "strategy": col,
                "cand_ym": sub.loc[tau, "ym"],
                "coef_m": float(m.params[1]),
                "tstat": float(m.tvalues[1]),
                "is_nov2022": sub.loc[tau, "ym"] == cfg["dates"]["event_month"],
            })
    pd.DataFrame(ri_rows).to_csv(PROC_DIR / "partB_placebo_dates.csv", index=False)


if __name__ == "__main__":
    main()
