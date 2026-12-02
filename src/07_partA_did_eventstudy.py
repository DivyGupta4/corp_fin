#!/usr/bin/env python3
"""Phase 3.1: Part A Baseline DiD and Dynamic Event-Study regressions."""

import json
import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
from utils import ROOT, get_logger, load_config

PROC_DIR = ROOT / "data" / "processed"


def run_twoway_panel(df: pd.DataFrame, y_col: str, x_cols: list[str], cluster_mode: str = "twoway"):
    sub = df[["ticker", "ym_num", y_col] + x_cols].dropna().copy()
    sub = sub.set_index(["ticker", "ym_num"])
    mod = PanelOLS(sub[y_col], sub[x_cols], entity_effects=True, time_effects=True, drop_absorbed=True)
    if cluster_mode == "twoway":
        res = mod.fit(cov_type="clustered", cluster_entity=True, cluster_time=True)
    else:
        res = mod.fit(cov_type="clustered", cluster_entity=True)
    return res, len(sub), sub.index.get_level_values(0).nunique(), sub.index.get_level_values(1).nunique()


def add_controls_z(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in ["pre_log_mktcap", "pre_vol", "pre_mom_12", "pre_bm_ratio"]:
        if c in out.columns:
            mu = out[c].mean()
            sd = out[c].std()
            out[f"{c}_z"] = (out[c] - mu) / sd if pd.notna(sd) and sd > 0 else 0.0
    return out


def main():
    logger = get_logger("07_partA_did_eventstudy")
    cfg = load_config()

    pm = pd.read_parquet(PROC_DIR / "panel_monthly.parquet")
    att = pd.read_parquet(PROC_DIR / "retail_attention.parquet")

    df = pm.merge(
        att[["ticker", "att19_composite", "att19_tercile", "att19_high_retail", "att21h2_high_retail"]],
        on="ticker",
        how="left",
    )
    # Primary sample: S&P 500 PIT ex-secondary share class, top vs bottom tercile
    base = df[df["in_sp500_pit"] & (~df["is_secondary_share_class"]) & df["att19_high_retail"].notna()].copy()

    # Relative month where 2022-12 is 0, 2022-11 is -1 (last pre-release month since Nov 30 is month-end)
    base["ym_period"] = pd.PeriodIndex(base["ym"], freq="M")
    event_p = pd.Period("2022-12", freq="M")
    base["rel_month"] = (base["ym_period"] - event_p).apply(lambda x: x.n)
    base["ym_num"] = base["ym_period"].astype(int)
    base["post"] = (base["rel_month"] >= 0).astype(float)
    base["treat_post"] = base["att19_high_retail"] * base["post"]

    # Main symmetric window: +/- 12 months -> rel_month in [-12, 11] (12 pre: Dec 2021-Nov 2022; 12 post: Dec 2022-Nov 2023)
    half_w = cfg["windows"]["main_months_half"]
    win = base[(base["rel_month"] >= -half_w) & (base["rel_month"] <= half_w - 1)].copy()
    win = add_controls_z(win)
    for c in ["pre_log_mktcap_z", "pre_vol_z", "pre_mom_12_z", "pre_bm_ratio_z"]:
        win[f"{c}_post"] = win[c].fillna(0.0) * win["post"]

    outcomes = ["realised_vol", "ivol_ff5", "abn_turnover", "synchronicity", "abn_ret_ff5m", "log_amihud"]
    did_rows = []

    for y in outcomes:
        pre_sub = win[win["post"] == 0][y].dropna()
        pre_sd = float(pre_sub.std(ddof=1)) if len(pre_sub) > 1 else np.nan
        pre_mean = float(pre_sub.mean()) if len(pre_sub) > 0 else np.nan
        pre_treat_mean = float(win.loc[(win["post"] == 0) & (win["att19_high_retail"] == 1), y].mean())

        # Spec 1: Two-way FE only, two-way cluster
        res1, n1, n_firms1, n_t1 = run_twoway_panel(win, y, ["treat_post"], "twoway")
        # Spec 2: Two-way FE + pre-controls * Post, two-way cluster (Preferred baseline)
        ctrl_cols = ["pre_log_mktcap_z_post", "pre_vol_z_post", "pre_mom_12_z_post"]
        res2, n2, n_firms2, n_t2 = run_twoway_panel(win, y, ["treat_post"] + ctrl_cols, "twoway")
        # Spec 3: Same with stock-only clustering
        res3, _, _, _ = run_twoway_panel(win, y, ["treat_post"] + ctrl_cols, "entity")
        # Spec 4: Add pre_bm_ratio * Post (on sample with valid B/M)
        win_bm = win.dropna(subset=["pre_bm_ratio"]).copy()
        res4, n4, n_firms4, _ = run_twoway_panel(
            win_bm, y, ["treat_post"] + ctrl_cols + ["pre_bm_ratio_z_post"], "twoway"
        )

        for spec_name, res, n_obs, nf in [
            ("twfe_nocontrols", res1, n1, n_firms1),
            ("twfe_controls_twoway", res2, n2, n_firms2),
            ("twfe_controls_entity", res3, n2, n_firms2),
            ("twfe_controls_bm", res4, n4, n_firms4),
        ]:
            b = float(res.params["treat_post"])
            se = float(res.std_errors["treat_post"])
            pval = float(res.pvalues["treat_post"])
            ci_lo = b - 1.96 * se
            ci_hi = b + 1.96 * se
            did_rows.append({
                "outcome": y,
                "spec": spec_name,
                "beta": b,
                "se": se,
                "tstat": b / se if se > 0 else np.nan,
                "pvalue": pval,
                "ci_lo": ci_lo,
                "ci_hi": ci_hi,
                "n_obs": n_obs,
                "n_firms": nf,
                "r2_within": float(res.rsquared_within),
                "pre_sd": pre_sd,
                "pre_mean": pre_mean,
                "pre_treat_mean": pre_treat_mean,
                "beta_in_pre_sd": b / pre_sd if pre_sd and pre_sd > 0 else np.nan,
                "pct_of_pre_mean": (b / abs(pre_mean) * 100.0) if pre_mean and abs(pre_mean) > 1e-6 else np.nan,
            })
        logger.info(
            f"DiD {y} (preferred): beta={res2.params['treat_post']:.4f} "
            f"(SE={res2.std_errors['treat_post']:.4f}, p={res2.pvalues['treat_post']:.4f}, "
            f"SD_eff={res2.params['treat_post']/pre_sd:.3f})"
        )

    did_df = pd.DataFrame(did_rows)
    did_df.to_csv(PROC_DIR / "partA_did_results.csv", index=False)

    # Dynamic Event Study on extended [-18, +18] window binned at <= -12 and >= +12, omitting k = -1
    es_base = base[(base["rel_month"] >= -18) & (base["rel_month"] <= 18)].copy()
    es_base["k_bin"] = es_base["rel_month"].clip(lower=-12, upper=12)
    es_base = add_controls_z(es_base)
    for c in ["pre_log_mktcap_z", "pre_vol_z", "pre_mom_12_z"]:
        es_base[f"{c}_post"] = es_base[c].fillna(0.0) * es_base["post"]

    ks = [k for k in range(-12, 13) if k != -1]
    k_cols = []
    for k in ks:
        cname = f"es_k_{k}".replace("-", "m")
        es_base[cname] = ((es_base["k_bin"] == k) & (es_base["att19_high_retail"] == 1.0)).astype(float)
        k_cols.append(cname)

    es_rows = []
    pretrend_rows = []
    pre_k_cols = [f"es_k_{k}".replace("-", "m") for k in ks if k <= -2]
    post_k_cols = [f"es_k_{k}".replace("-", "m") for k in ks if k >= 0]

    for y in outcomes:
        ctrl_cols = ["pre_log_mktcap_z_post", "pre_vol_z_post", "pre_mom_12_z_post"]
        # Use stock-clustered SEs (289 firm clusters) for dynamic event-study leads/lags and joint Wald tests,
        # because single-month interaction dummies are rank-deficient under time clustering (n_time = 37).
        res, n_obs, n_firms, _ = run_twoway_panel(es_base, y, k_cols + ctrl_cols, "entity")
        # Reference k = -1
        es_rows.append({"outcome": y, "rel_month": -1, "coef": 0.0, "se": 0.0, "ci_lo": 0.0, "ci_hi": 0.0, "pvalue": np.nan})
        for k, cname in zip(ks, k_cols):
            b = float(res.params[cname])
            se = float(res.std_errors[cname])
            es_rows.append({
                "outcome": y,
                "rel_month": k,
                "coef": b,
                "se": se,
                "ci_lo": b - 1.96 * se,
                "ci_hi": b + 1.96 * se,
                "pvalue": float(res.pvalues[cname]),
            })
        # Joint Wald test for pre-event leads k in [-12, -2]
        beta_pre = res.params[pre_k_cols].to_numpy()
        cov_pre = res.cov.loc[pre_k_cols, pre_k_cols].to_numpy()
        wald_stat = float(beta_pre.T @ np.linalg.solve(cov_pre, beta_pre))
        from scipy.stats import chi2
        df_pre = len(pre_k_cols)
        pval_pre = float(1.0 - chi2.cdf(wald_stat, df_pre))

        beta_post = res.params[post_k_cols].to_numpy()
        cov_post = res.cov.loc[post_k_cols, post_k_cols].to_numpy()
        wald_post = float(beta_post.T @ np.linalg.solve(cov_post, beta_post))
        df_post = len(post_k_cols)
        pval_post = float(1.0 - chi2.cdf(wald_post, df_post))

        pretrend_rows.append({
            "outcome": y,
            "pre_wald_chi2": wald_stat,
            "pre_df": df_pre,
            "pre_pvalue": pval_pre,
            "post_wald_chi2": wald_post,
            "post_df": df_post,
            "post_pvalue": pval_post,
            "n_obs": n_obs,
            "n_firms": n_firms,
        })
        logger.info(f"Event study {y}: pre-trend Wald={wald_stat:.2f} (p={pval_pre:.4f}), post Wald={wald_post:.2f} (p={pval_post:.4f})")

    pd.DataFrame(es_rows).to_csv(PROC_DIR / "partA_event_study_coefs.csv", index=False)
    pd.DataFrame(pretrend_rows).to_csv(PROC_DIR / "partA_pretrend_tests.csv", index=False)

    # Group-level descriptive stats pre vs post (main window)
    desc_rows = []
    for grp_val, grp_label in [(1.0, "High Retail (T3)"), (0.0, "Low Retail (T1)")]:
        for post_val, per_label in [(0.0, "Pre (Dec 2021-Nov 2022)"), (1.0, "Post (Dec 2022-Nov 2023)")]:
            sub = win[(win["att19_high_retail"] == grp_val) & (win["post"] == post_val)]
            for y in outcomes + ["ret_m", "r2_sync"]:
                s = sub[y].dropna()
                desc_rows.append({
                    "group": grp_label,
                    "period": per_label,
                    "variable": y,
                    "n": len(s),
                    "mean": float(s.mean()),
                    "sd": float(s.std(ddof=1)),
                    "median": float(s.median()),
                    "p25": float(s.quantile(0.25)),
                    "p75": float(s.quantile(0.75)),
                })
    pd.DataFrame(desc_rows).to_csv(PROC_DIR / "partA_descriptives.csv", index=False)


if __name__ == "__main__":
    main()
