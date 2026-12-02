#!/usr/bin/env python3
"""Phase 2.3: Download & cache SEC EDGAR XBRL companyfacts for shares outstanding and book equity."""

import json
import pathlib
import time
import pandas as pd
import requests
from utils import ROOT, get_logger, load_config

RAW_DIR = ROOT / "data" / "raw"
EDGAR_DIR = RAW_DIR / "edgar_companyfacts"
PROC_DIR = ROOT / "data" / "processed"
EDGAR_DIR.mkdir(parents=True, exist_ok=True)
PROC_DIR.mkdir(parents=True, exist_ok=True)


def extract_fact_series(facts_json: dict, taxonomy: str, tag: str, unit: str) -> pd.DataFrame:
    try:
        items = facts_json["facts"][taxonomy][tag]["units"][unit]
    except KeyError:
        return pd.DataFrame()
    rows = []
    for it in items:
        if "val" not in it or "end" not in it or "filed" not in it:
            continue
        rows.append({
            "end": it["end"],
            "filed": it["filed"],
            "val": it["val"],
            "form": it.get("form", ""),
            "tag": f"{taxonomy}:{tag}",
        })
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["end"] = pd.to_datetime(df["end"], errors="coerce")
    df["filed"] = pd.to_datetime(df["filed"], errors="coerce")
    df["val"] = pd.to_numeric(df["val"], errors="coerce")
    return df.dropna(subset=["end", "filed", "val"])


def main():
    logger = get_logger("03_download_fundamentals")
    cfg = load_config()
    headers = {"User-Agent": cfg["data_sources"]["sec_user_agent"]}

    # 1. SEC company_tickers.json
    tickers_json_path = RAW_DIR / "sec_company_tickers.json"
    if not tickers_json_path.exists():
        logger.info("Downloading SEC company_tickers.json")
        r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=headers, timeout=30)
        r.raise_for_status()
        tickers_json_path.write_text(r.text, encoding="utf-8")

    sec_map_raw = json.loads(tickers_json_path.read_text(encoding="utf-8"))
    sec_df = pd.DataFrame.from_dict(sec_map_raw, orient="index")
    sec_df["ticker"] = sec_df["ticker"].astype(str).str.strip().str.upper()
    sec_df["cik_str"] = sec_df["cik_str"].astype(int).astype(str).str.zfill(10)
    sec_lookup = dict(zip(sec_df["ticker"], sec_df["cik_str"]))

    univ = pd.read_parquet(PROC_DIR / "universe.parquet")
    # Fill CIK from SEC lookup where Wikipedia lacked CIK (e.g. exited S&P 500 firms)
    def resolve_cik(row):
        c = str(row.get("cik", "")).strip()
        if c and c != "nan" and c.isdigit():
            return c.zfill(10)
        for cand in [row["ticker"], row["yf_ticker"], row["yf_ticker"].replace("-", ".")]:
            if cand in sec_lookup:
                return sec_lookup[cand]
        return ""

    univ["cik_resolved"] = univ.apply(resolve_cik, axis=1)
    univ.to_parquet(PROC_DIR / "universe.parquet", index=False)

    # Prioritise S&P 500 PIT first, then remaining S&P 1500
    target = univ[univ["cik_resolved"] != ""].sort_values("in_sp500_pit", ascending=False)
    logger.info(f"Resolved CIKs for {len(target)}/{len(univ)} universe tickers (S&P500 PIT: {target['in_sp500_pit'].sum()})")

    shares_frames = []
    equity_frames = []
    n_fetched = 0
    n_failed = 0

    for _, row in target.iterrows():
        cik = row["cik_resolved"]
        ticker = row["ticker"]
        cache_file = EDGAR_DIR / f"CIK{cik}.json"
        if not cache_file.exists():
            url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
            try:
                resp = requests.get(url, headers=headers, timeout=20)
                if resp.status_code == 200:
                    cache_file.write_bytes(resp.content)
                    n_fetched += 1
                else:
                    n_failed += 1
                    time.sleep(0.12)
                    continue
            except Exception:
                n_failed += 1
                time.sleep(0.12)
                continue
            time.sleep(0.12)

        try:
            facts = json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            continue

        # Shares outstanding: dei:EntityCommonStockSharesOutstanding primary, fallback us-gaap
        sh = extract_fact_series(facts, "dei", "EntityCommonStockSharesOutstanding", "shares")
        if len(sh) < 4:
            sh2 = extract_fact_series(facts, "us-gaap", "CommonStockSharesOutstanding", "shares")
            sh = pd.concat([sh, sh2], ignore_index=True) if not sh2.empty else sh
        if not sh.empty:
            sh = sh[(sh["val"] > 0) & (sh["filed"] >= "2016-01-01")].copy()
            sh["ticker"] = ticker
            sh["yf_ticker"] = row["yf_ticker"]
            # Keep most recent report per filed date (prefer dei tag)
            sh["is_dei"] = sh["tag"].str.startswith("dei:")
            sh = sh.sort_values(["filed", "end", "is_dei"]).drop_duplicates(["filed"], keep="last")
            shares_frames.append(sh[["ticker", "yf_ticker", "end", "filed", "val", "tag"]])

        # Stockholders equity for Book-to-Market
        eq = extract_fact_series(facts, "us-gaap", "StockholdersEquity", "USD")
        if eq.empty:
            eq = extract_fact_series(
                facts, "us-gaap", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "USD"
            )
        if not eq.empty:
            eq = eq[eq["filed"] >= "2016-01-01"].copy()
            eq["ticker"] = ticker
            eq["yf_ticker"] = row["yf_ticker"]
            eq = eq.sort_values(["filed", "end"]).drop_duplicates(["filed"], keep="last")
            equity_frames.append(eq[["ticker", "yf_ticker", "end", "filed", "val", "tag"]])

    shares_df = pd.concat(shares_frames, ignore_index=True) if shares_frames else pd.DataFrame()
    equity_df = pd.concat(equity_frames, ignore_index=True) if equity_frames else pd.DataFrame()
    shares_df.to_parquet(PROC_DIR / "edgar_shares.parquet", index=False)
    equity_df.to_parquet(PROC_DIR / "edgar_equity.parquet", index=False)

    logger.info(
        f"EDGAR done: fetched={n_fetched}, failed={n_failed}, "
        f"shares_firms={shares_df['ticker'].nunique() if not shares_df.empty else 0}, "
        f"equity_firms={equity_df['ticker'].nunique() if not equity_df.empty else 0}"
    )


if __name__ == "__main__":
    main()
