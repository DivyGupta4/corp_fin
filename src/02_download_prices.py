#!/usr/bin/env python3
"""Phase 2.2: Download and cache daily adjusted prices and volumes via yfinance."""

import json
import pathlib
import time
import numpy as np
import pandas as pd
import yfinance as yf
from utils import ROOT, get_logger, load_config, to_yf_ticker

RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
CACHE_PATH = RAW_DIR / "prices_daily.parquet"
IDX_CACHE_PATH = RAW_DIR / "index_etfs_daily.parquet"

BENCHMARKS = [
    "^GSPC", "^VIX",
    "XLK", "XLF", "XLV", "XLE", "XLI", "XLP", "XLY", "XLU", "XLB", "XLRE", "XLC"
]


def download_batches(tickers, start, end, logger, batch_size=60):
    frames = []
    for i in range(0, len(tickers), batch_size):
        batch = tickers[i : i + batch_size]
        logger.info(f"Downloading batch {i // batch_size + 1}/{(len(tickers) - 1) // batch_size + 1} ({len(batch)} tickers)")
        df = yf.download(
            batch,
            start=start,
            end=end,
            auto_adjust=False,
            actions=False,
            group_by="ticker",
            threads=True,
            progress=False,
        )
        if df.empty:
            continue
        if isinstance(df.columns, pd.MultiIndex):
            for t in batch:
                if t in df.columns.get_level_values(0):
                    sub = df[t].copy()
                    sub = sub.dropna(how="all")
                    if not sub.empty:
                        sub["yf_ticker"] = t
                        sub = sub.reset_index().rename(columns={"Date": "date"})
                        frames.append(sub)
        else:
            if len(batch) == 1:
                sub = df.dropna(how="all").copy()
                sub["yf_ticker"] = batch[0]
                sub = sub.reset_index().rename(columns={"Date": "date"})
                frames.append(sub)
        time.sleep(0.5)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    out.columns = [str(c).lower().replace(" ", "_") for c in out.columns]
    out["date"] = pd.to_datetime(out["date"]).dt.tz_localize(None)
    return out


def main():
    logger = get_logger("02_download_prices")
    cfg = load_config()
    start = cfg["dates"]["sample_start"]
    end = cfg["dates"]["sample_end"]

    univ = pd.read_parquet(PROC_DIR / "universe.parquet")
    yf_tickers = sorted(univ["yf_ticker"].dropna().unique().tolist())

    if CACHE_PATH.exists() and CACHE_PATH.stat().st_size > 0:
        logger.info(f"Loading cached {CACHE_PATH}")
        prices = pd.read_parquet(CACHE_PATH)
        have_tickers = set(prices["yf_ticker"].dropna().unique())
        missing_new = [t for t in yf_tickers if t not in have_tickers and t in {"FISV", "MRSH"}]
        if missing_new:
            logger.info(f"Fetching newly mapped tickers: {missing_new}")
            extra = download_batches(missing_new, start, end, logger, batch_size=20)
            if not extra.empty:
                prices = pd.concat([prices, extra], ignore_index=True)
                prices.to_parquet(CACHE_PATH, index=False)
    else:
        prices = download_batches(yf_tickers, start, end, logger, batch_size=60)
        prices.to_parquet(CACHE_PATH, index=False)
        logger.info(f"Saved {len(prices)} daily rows to {CACHE_PATH}")

    if IDX_CACHE_PATH.exists() and IDX_CACHE_PATH.stat().st_size > 0:
        logger.info(f"Loading cached {IDX_CACHE_PATH}")
        bench = pd.read_parquet(IDX_CACHE_PATH)
    else:
        bench = download_batches(BENCHMARKS, start, end, logger, batch_size=20)
        bench.to_parquet(IDX_CACHE_PATH, index=False)
        logger.info(f"Saved {len(bench)} benchmark rows to {IDX_CACHE_PATH}")

    # Log coverage and dropouts per ticker
    cov = (
        prices.groupby("yf_ticker")
        .agg(
            n_days=("date", "count"),
            first_date=("date", "min"),
            last_date=("date", "max"),
            n_valid_adj=("adj_close", lambda s: int(s.notna().sum())),
        )
        .reset_index()
    )
    log_df = univ.merge(cov, on="yf_ticker", how="left")
    log_df["n_days"] = log_df["n_days"].fillna(0).astype(int)
    log_df.to_csv(PROC_DIR / "price_download_log.csv", index=False)

    sp500_log = log_df[log_df["in_sp500_pit"] & (~log_df["is_secondary_share_class"])]
    n_missing = int((sp500_log["n_days"] == 0).sum())
    n_delisted_early = int(((sp500_log["n_days"] > 0) & (sp500_log["last_date"] < pd.Timestamp("2023-11-30"))).sum())
    logger.info(
        f"S&P 500 PIT (ex-dual class): total={len(sp500_log)}, missing_yf={n_missing}, "
        f"ended_before_2023_11_30={n_delisted_early}"
    )

    sample_json_path = PROC_DIR / "sample_construction.json"
    summary = json.loads(sample_json_path.read_text()) if sample_json_path.exists() else {}
    summary.update({
        "sp500_missing_yfinance": n_missing,
        "sp500_with_yfinance_data": int((sp500_log["n_days"] > 0).sum()),
        "sp500_ended_before_2023_11_30": n_delisted_early,
        "sp1500_with_yfinance_data": int((log_df["n_days"] > 0).sum()),
    })
    sample_json_path.write_text(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
