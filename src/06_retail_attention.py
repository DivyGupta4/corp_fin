#!/usr/bin/env python3
"""Phase 2.6: Construct pre-determined 2019 (and 2021H2) retail-attention proxies and terciles."""

import json
import numpy as np
import pandas as pd
from utils import ROOT, get_logger, load_config

PROC_DIR = ROOT / "data" / "processed"


def zscore(s: pd.Series) -> pd.Series:
    mu = s.mean()
    sd = s.std(ddof=1)
    if pd.isna(sd) or sd <= 0:
        return s * np.nan
    return (s - mu) / sd


def compute_attention_scores(daily_df: pd.DataFrame, start: str, end: str, min_days: int, prefix: str) -> pd.DataFrame:
    sub = daily_df[(daily_df["date"] >= start) & (daily_df["date"] <= end)].copy()
    agg = sub.groupby("ticker").agg(
        n_days=("close", "count"),
        mean_close=("close", "mean"),
        mean_mktcap=("mktcap", "mean"),
        mean_turnover=("turnover", "mean"),
        mean_dvol=("dollar_vol", "mean"),
    ).reset_index()
    agg = agg[agg["n_days"] >= min_days].copy()
    agg[f"{prefix}_neg_log_mktcap"] = -np.log(agg["mean_mktcap"].where(agg["mean_mktcap"] > 0))
    agg[f"{prefix}_neg_log_price"] = -np.log(agg["mean_close"].where(agg["mean_close"] > 0))
    agg[f"{prefix}_log_turnover"] = np.log(agg["mean_turnover"].where(agg["mean_turnover"] > 0))

    # Standardise within each universe later, or across available firms here; we keep raw components too
    return agg


def assign_composite_terciles(df: pd.DataFrame, prefix: str) -> pd.DataFrame:
    out = df.copy()
    comps = [f"{prefix}_neg_log_mktcap", f"{prefix}_neg_log_price", f"{prefix}_log_turnover"]
    valid = out.dropna(subset=comps).copy()
    for c in comps:
        valid[f"{c}_z"] = zscore(valid[c])
    valid[f"{prefix}_composite"] = valid[[f"{c}_z" for c in comps]].mean(axis=1)
    valid[f"{prefix}_tercile"] = pd.qcut(valid[f"{prefix}_composite"], q=3, labels=[1, 2, 3]).astype(int)
    valid[f"{prefix}_high_retail"] = np.where(
        valid[f"{prefix}_tercile"] == 3, 1.0,
        np.where(valid[f"{prefix}_tercile"] == 1, 0.0, np.nan)
    )
    # Also individual component terciles (1 vs 3)
    for c in comps:
        t = pd.qcut(valid[c], q=3, labels=[1, 2, 3]).astype(int)
        valid[f"{c}_high"] = np.where(t == 3, 1.0, np.where(t == 1, 0.0, np.nan))
    return valid


def main():
    logger = get_logger("06_retail_attention")
    cfg = load_config()
    daily = pd.read_parquet(PROC_DIR / "panel_daily.parquet")
    univ = pd.read_parquet(PROC_DIR / "universe.parquet")

    # Main 2019 measurement window (within primary S&P 500 PIT ex-dual-class, and also S&P 1500)
    sp500_daily = daily[daily["in_sp500_pit"] & (~daily["is_secondary_share_class"])]
    att_2019_raw = compute_attention_scores(
        sp500_daily,
        cfg["dates"]["pre_attention_start"],
        cfg["dates"]["pre_attention_end"],
        cfg["universe"]["min_trading_days_2019"],
        "att19",
    )
    att_2019 = assign_composite_terciles(att_2019_raw, "att19")

    # Alternative 2021H2 window
    att_21h2_raw = compute_attention_scores(
        sp500_daily,
        cfg["dates"]["alt_attention_start"],
        cfg["dates"]["alt_attention_end"],
        100,
        "att21h2",
    )
    att_21h2 = assign_composite_terciles(att_21h2_raw, "att21h2")

    # Extended S&P 1500 2019 scores
    att_1500_raw = compute_attention_scores(
        daily[~daily["is_secondary_share_class"]],
        cfg["dates"]["pre_attention_start"],
        cfg["dates"]["pre_attention_end"],
        cfg["universe"]["min_trading_days_2019"],
        "att1500",
    )
    att_1500 = assign_composite_terciles(att_1500_raw, "att1500")

    merged = univ[["ticker", "yf_ticker", "gics_sector", "in_sp500_pit", "is_secondary_share_class"]].merge(
        att_2019.drop(columns=["n_days", "mean_close", "mean_mktcap", "mean_turnover", "mean_dvol"], errors="ignore"),
        on="ticker",
        how="left",
    ).merge(
        att_21h2[["ticker", "att21h2_composite", "att21h2_tercile", "att21h2_high_retail"]],
        on="ticker",
        how="left",
    ).merge(
        att_1500[["ticker", "att1500_composite", "att1500_tercile", "att1500_high_retail"]],
        on="ticker",
        how="left",
    )

    merged.to_parquet(PROC_DIR / "retail_attention.parquet", index=False)

    n_sp500_att19 = int(merged.loc[merged["in_sp500_pit"] & (~merged["is_secondary_share_class"]), "att19_composite"].notna().sum())
    n_high = int((merged["att19_high_retail"] == 1.0).sum())
    n_low = int((merged["att19_high_retail"] == 0.0).sum())
    logger.info(f"2019 retail attention (S&P 500 PIT): scored={n_sp500_att19}, High(T3)={n_high}, Low(T1)={n_low}")

    sample_json_path = PROC_DIR / "sample_construction.json"
    summary = json.loads(sample_json_path.read_text()) if sample_json_path.exists() else {}
    summary.update({
        "sp500_with_2019_attention_proxy": n_sp500_att19,
        "sp500_high_retail_tercile": n_high,
        "sp500_low_retail_tercile": n_low,
        "sp500_middle_tercile": n_sp500_att19 - n_high - n_low,
        "sp1500_with_2019_attention_proxy": int(merged["att1500_composite"].notna().sum()),
    })
    sample_json_path.write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
