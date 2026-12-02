#!/usr/bin/env python3
"""Phase 5: Part A Robustness Checks, Confounder Exclusions, Placebos, and Secondary Milestones."""

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
from utils import ROOT, get_logger, load_config, set_all_seeds

PROC_DIR = ROOT / "data" / "processed"


def run_did_spec(
    df: pd.DataFrame,
    y_col: str,
    treat_col: str,
    event_ym: str,
    half_w: int,
    sector_time_fe: bool = False,
    exclude_yms: set[str] | None = None,
    use_controls: bool = True,
):
    sub = df[df[treat_col].notna()].copy()
    if exclude_yms:
        sub = sub[~sub["ym"].isin(exclude_yms)]

    sub["ym_period"] = pd.PeriodIndex(sub["ym"], freq="M")
    event_p = pd.Period(event_ym, freq="M")
    sub["rel_month"] = (sub["ym_period"] - event_p).apply(lambda x: x.n)
    sub = sub[(sub["rel_month"] >= -half_w) & (sub["rel_month"] <= half_w - 1)].copy()

    sub["post"] = (sub["rel_month"] >= 0).astype(float)
    sub["treat_post"] = sub[treat_col] * sub["post"]
    sub["ym_num"] = sub["ym_period"].astype(int)

    x_cols = ["treat_post"]
    if use_controls:
        for c in ["pre_log_mktcap", "pre_vol", "pre_mom_12"]:
            if c in sub.columns:
                sd = sub[c].std()
                z = (sub[c] - sub[c].mean()) / sd if pd.notna(sd) and sd > 0 else 0.0
                cname = f"{c}_z_post"
                sub[cname] = z.fillna(0.0) * sub["post"]
                x_cols.append(cname)

    if sector_time_fe:
        import pyfixest as pf
        sub["sec_ym"] = sub["gics_sector"].fillna("Unknown") + "_" + sub["ym"]
        need = ["ticker", "ym_num", "sec_ym", y_col] + x_cols
        clean = sub[need].dropna().copy()
        fml = f"{y_col} ~ {' + '.join(x_cols)} | ticker + sec_ym"
        fit = pf.feols(fml, data=clean, vcov={"CRV1": "ticker + ym_num"})
        b = float(fit.coef()["treat_post"])
        se = float(fit.se()["treat_post"])
        pval = float(fit.pvalue()["treat_post"])
        return {
            "beta": b,
            "se": se,
            "pvalue": pval,
            "ci_lo": b - 1.96 * se,
            "ci_hi": b + 1.96 * se,
            "n_obs": len(clean),
        }
    else:
        need = ["ticker", "ym_num", y_col] + x_cols
        clean = sub[need].dropna().set_index(["ticker", "ym_num"])
        mod = PanelOLS(clean[y_col], clean[x_cols], entity_effects=True, time_effects=True, drop_absorbed=True)
        res = mod.fit(cov_type="clustered", cluster_entity=True, cluster_time=True)
        n_obs = len(clean)
        b = float(res.params["treat_post"])
        se = float(res.std_errors["treat_post"])
        return {
            "beta": b,
            "se": se,
            "pvalue": float(res.pvalues["treat_post"]),
            "ci_lo": b - 1.96 * se,
            "ci_hi": b + 1.96 * se,
            "n_obs": n_obs,
        }


def main():
    logger = get_logger("10_robustness_placebos")
    cfg = load_config()
    set_all_seeds(cfg["project"]["seed"])

    pm = pd.read_parquet(PROC_DIR / "panel_monthly.parquet")
    pw = pd.read_parquet(PROC_DIR / "panel_weekly.parquet")
    att = pd.read_parquet(PROC_DIR / "retail_attention.parquet")

    df = pm.merge(
        att[[
            "ticker", "att19_high_retail", "att21h2_high_retail", "att1500_high_retail",
            "att19_neg_log_mktcap_high", "att19_neg_log_price_high", "att19_log_turnover_high",
        ]],
        on="ticker",
        how="left",
    )

    sp500 = df[df["in_sp500_pit"] & (~df["is_secondary_share_class"])].copy()
    sp1500 = df[~df["is_secondary_share_class"]].copy()

    # Stress months set
    stress_yms = {"2020-03", "2020-04", "2020-05", "2020-06", "2021-01", "2021-02", "2023-03"}
    mag7 = set(cfg["universe"]["mag7_tickers"])
    tech_secs = set(cfg["universe"]["excluded_sectors_tech"])

    key_outcomes = ["realised_vol", "ivol_ff5", "abn_turnover", "synchronicity", "abn_ret_ff5m", "log_amihud"]
    rob_rows = []

    specs = [
        ("baseline_12m", sp500, "att19_high_retail", "2022-12", 12, False, None),
        ("window_6m", sp500, "att19_high_retail", "2022-12", 6, False, None),
        ("window_18m", sp500, "att19_high_retail", "2022-12", 18, False, None),
        ("window_24m", sp500, "att19_high_retail", "2022-12", 24, False, None),
        ("ex_stress_periods_24m", sp500, "att19_high_retail", "2022-12", 24, False, stress_yms),
        ("ex_svb_12m", sp500, "att19_high_retail", "2022-12", 12, False, {"2023-03"}),
        ("ex_mag7", sp500[~sp500["ticker"].isin(mag7)], "att19_high_retail", "2022-12", 12, False, None),
        ("ex_it_comm_services", sp500[~sp500["gics_sector"].isin(tech_secs)], "att19_high_retail", "2022-12", 12, False, None),
        ("sector_x_month_fe", sp500, "att19_high_retail", "2022-12", 12, True, None),
        ("att_2021H2_window", sp500, "att21h2_high_retail", "2022-12", 12, False, None),
        ("comp_small_mktcap", sp500, "att19_neg_log_mktcap_high", "2022-12", 12, False, None),
        ("comp_low_price", sp500, "att19_neg_log_price_high", "2022-12", 12, False, None),
        ("comp_high_turnover", sp500, "att19_log_turnover_high", "2022-12", 12, False, None),
        ("extended_sp1500", sp1500, "att1500_high_retail", "2022-12", 12, False, None),
        ("milestone_gpt4_2023_03", sp500, "att19_high_retail", "2023-04", 12, False, None),
        ("milestone_100m_2023_02", sp500, "att19_high_retail", "2023-02", 12, False, None),
    ]

    for spec_name, dsub, tcol, ev_ym, hw, sec_fe, ex_yms in specs:
        for y in key_outcomes:
            try:
                out = run_did_spec(dsub, y, tcol, ev_ym, hw, sector_time_fe=sec_fe, exclude_yms=ex_yms)
                out.update({"spec": spec_name, "outcome": y})
                rob_rows.append(out)
            except Exception as exc:
                logger.warning(f"Spec {spec_name} / {y} failed: {exc}")
        logger.info(f"Completed robustness spec: {spec_name}")

    # Weekly frequency check (+/- 52 weeks)
    pw_m = pw.merge(att[["ticker", "att19_high_retail"]], on="ticker", how="left")
    pw_m = pw_m[pw_m["in_sp500_pit"] & (~pw_m["is_secondary_share_class"]) & pw_m["att19_high_retail"].notna()].copy()
    ev_dt = pd.Timestamp("2022-11-30")
    pw_m["rel_week"] = ((pw_m["date"] - ev_dt).dt.days / 7.0).round().astype(int)
    pw_win = pw_m[(pw_m["rel_week"] >= -52) & (pw_m["rel_week"] <= 51)].copy()
    pw_win["post"] = (pw_win["date"] > ev_dt).astype(float)
    pw_win["treat_post"] = pw_win["att19_high_retail"] * pw_win["post"]
    pw_win["yw_num"] = pd.PeriodIndex(pw_win["yw"], freq="W-FRI").astype(int)
    for y_w, y_name in [("realised_vol_w", "realised_vol"), ("abn_turnover_w", "abn_turnover")]:
        clean = pw_win[["ticker", "yw_num", y_w, "treat_post"]].dropna().set_index(["ticker", "yw_num"])
        res_w = PanelOLS(clean[y_w], clean[["treat_post"]], entity_effects=True, time_effects=True).fit(
            cov_type="clustered", cluster_entity=True, cluster_time=True
        )
        b, se = float(res_w.params["treat_post"]), float(res_w.std_errors["treat_post"])
        rob_rows.append({
            "spec": "weekly_52w",
            "outcome": y_name,
            "beta": b,
            "se": se,
            "pvalue": float(res_w.pvalues["treat_post"]),
            "ci_lo": b - 1.96 * se,
            "ci_hi": b + 1.96 * se,
            "n_obs": len(clean),
        })

    pd.DataFrame(rob_rows).to_csv(PROC_DIR / "partA_robustness_summary.csv", index=False)

    # Placebos: false November dates (2017, 2018, 2019, 2021) + randomisation inference across dates & firm assignments
    placebo_rows = []
    for yr in cfg["part_a"]["placebo_nov_years"]:
        ev_ym = f"{yr}-12"  # immediately after Nov 30 of year `yr`
        hw = 6 if yr == 2017 else 12
        for y in ["realised_vol", "ivol_ff5", "abn_turnover", "synchronicity", "abn_ret_ff5m"]:
            try:
                out = run_did_spec(sp500, y, "att19_high_retail", ev_ym, hw, use_controls=False)
                out.update({"placebo_type": f"Nov_{yr}", "outcome": y})
                placebo_rows.append(out)
            except Exception:
                pass
    pd.DataFrame(placebo_rows).to_csv(PROC_DIR / "partA_placebo_dates.csv", index=False)

    # Randomisation Inference: permute High/Low treatment labels across S&P 500 stocks (200 draws)
    ri_rows = []
    base_win = sp500[sp500["att19_high_retail"].notna()].copy()
    base_win["ym_period"] = pd.PeriodIndex(base_win["ym"], freq="M")
    base_win["rel_month"] = (base_win["ym_period"] - pd.Period("2022-12", freq="M")).apply(lambda x: x.n)
    base_win = base_win[(base_win["rel_month"] >= -12) & (base_win["rel_month"] <= 11)].copy()
    base_win["post"] = (base_win["rel_month"] >= 0).astype(float)
    base_win["ym_num"] = base_win["ym_period"].astype(int)

    tickers_list = base_win["ticker"].unique()
    actual_treat = base_win.groupby("ticker")["att19_high_retail"].first().reindex(tickers_list).to_numpy()

    # Demean outcome within stock and month once for fast exact permutation DiD!
    rng = np.random.default_rng(cfg["project"]["seed"])
    n_perm = cfg["part_a"]["randomisation_inference_n"]
    for y in ["realised_vol", "abn_turnover", "synchronicity", "abn_ret_ff5m"]:
        sub = base_win[["ticker", "ym_num", "post", y]].dropna().copy()
        # Two-way demean y (approximate iterative projection, 10 sweeps -> exact to 1e-8 for balanced/near-balanced)
        y_tilde = sub[y].to_numpy().copy()
        for _ in range(12):
            y_tilde = y_tilde - pd.Series(y_tilde).groupby(sub["ticker"].to_numpy()).transform("mean").to_numpy()
            y_tilde = y_tilde - pd.Series(y_tilde).groupby(sub["ym_num"].to_numpy()).transform("mean").to_numpy()
        t_idx = pd.Categorical(sub["ticker"], categories=tickers_list).codes
        post_arr = sub["post"].to_numpy()

        # Actual demeaned treat_post slope
        tr_actual = actual_treat[t_idx] * post_arr
        tr_actual_d = tr_actual.copy()
        for _ in range(12):
            tr_actual_d = tr_actual_d - pd.Series(tr_actual_d).groupby(sub["ticker"].to_numpy()).transform("mean").to_numpy()
            tr_actual_d = tr_actual_d - pd.Series(tr_actual_d).groupby(sub["ym_num"].to_numpy()).transform("mean").to_numpy()
        beta_actual = float(np.dot(tr_actual_d, y_tilde) / np.dot(tr_actual_d, tr_actual_d))

        for draw in range(n_perm):
            perm_treat = rng.permutation(actual_treat)
            tr_p = perm_treat[t_idx] * post_arr
            # Since sample is ~balanced, demeaned treat_post quickly
            for _ in range(6):
                tr_p = tr_p - pd.Series(tr_p).groupby(sub["ticker"].to_numpy()).transform("mean").to_numpy()
                tr_p = tr_p - pd.Series(tr_p).groupby(sub["ym_num"].to_numpy()).transform("mean").to_numpy()
            beta_p = float(np.dot(tr_p, y_tilde) / np.dot(tr_p, tr_p))
            ri_rows.append({"outcome": y, "draw": draw, "beta_perm": beta_p, "beta_actual": beta_actual})
        logger.info(f"Completed {n_perm} RI permutations for {y} (beta_actual={beta_actual:.4f})")

    pd.DataFrame(ri_rows).to_parquet(PROC_DIR / "partA_ri_permutations.parquet", index=False)


if __name__ == "__main__":
    main()
