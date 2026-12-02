#!/usr/bin/env python3
"""Phase 2.1: Reconstruct point-in-time S&P 500 (30 Nov 2022) and extended S&P 1500 universes."""

import io
import json
import pathlib
import re
import pandas as pd
import requests
from bs4 import BeautifulSoup
from utils import ROOT, get_logger, load_config, to_yf_ticker

RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROC_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "BU3005CorporateFinanceProject/1.0 (divy.gupta@ashoka.edu.in)"}

# Documented post-Nov-2022 corporate ticker renames on Yahoo Finance (not delistings)
KNOWN_RENAMES = {
    "ABC": "COR",    # AmerisourceBergen -> Cencora (Aug 2023)
    "ANTM": "ELV",   # Anthem -> Elevance Health (Jun 2022)
    "FB": "META",    # Facebook -> Meta Platforms (Jun 2022)
    "FLT": "CPAY",   # Fleetcor -> Corpay (Mar 2024)
    "MMC": "MRSH",   # Marsh & McLennan -> Marsh (ticker MRSH)
    "PEAK": "DOC",   # Healthpeak Properties merger/rename (Mar 2024)
    "PKI": "RVTY",   # PerkinElmer -> Revvity (May 2023)
    "RE": "EG",      # Everest Re -> Everest Group (Jul 2023)
    "TWTR": "TWTR",  # Delisted Oct 2022 (before Nov 30, 2022)
    "WLTW": "WTW",   # Willis Towers Watson (Jan 2022)
    "BLL": "BALL",   # Ball Corp (May 2022)
    "CERN": "CERN",  # Acquired Jun 2022
    "NLOK": "GEN",   # NortonLifeLock -> Gen Digital (Nov 2022)
    "DISCA": "WBD",  # Discovery -> Warner Bros Discovery
    "VIAC": "PARA",  # ViacomCBS -> Paramount
    "XLNX": "AMD",   # Acquired Feb 2022
    "PBCT": "MTB",   # Acquired Apr 2022
    "INFO": "SPGI",  # Merged Feb 2022
    "DRE": "PLD",    # Acquired Oct 2022
    "CTXS": "CTXS",  # Taken private Sep 2022
    "NLSN": "NLSN",  # Taken private Oct 2022
    "FBHS": "FBIN",  # Fortune Brands Innovations (Dec 2022)
    "DFS": "COF",    # Discover Financial acquired by Capital One (May 2025) - keep DFS check first
}


def download_cached(url: str, dest: pathlib.Path, logger) -> pathlib.Path:
    if dest.exists() and dest.stat().st_size > 0:
        logger.info(f"Using cached {dest.name}")
        return dest
    logger.info(f"Downloading {url} -> {dest.name}")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def fetch_wikipedia_table(url: str, cache_name: str, logger) -> pd.DataFrame:
    cache_path = RAW_DIR / cache_name
    if not cache_path.exists():
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        cache_path.write_text(resp.text, encoding="utf-8")
    else:
        logger.info(f"Using cached {cache_name}")
    tables = pd.read_html(io.StringIO(cache_path.read_text(encoding="utf-8")))
    return tables[0]


def find_latest_sp500_comp_url(logger) -> str:
    """Discover latest S&P 500 Historical Components & Changes CSV from fja05680/sp500."""
    api_url = "https://api.github.com/repos/fja05680/sp500/contents/"
    resp = requests.get(api_url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    items = resp.json()
    matches = [
        it for it in items
        if it.get("name", "").startswith("S&P 500 Historical Components & Changes")
        and it.get("name", "").endswith(".csv")
    ]
    if not matches:
        raise FileNotFoundError("Could not find S&P 500 Historical Components & Changes CSV in fja05680/sp500")
    latest = sorted(matches, key=lambda x: x["name"])[-1]
    logger.info(f"Discovered fja05680/sp500 file: {latest['name']}")
    return latest["download_url"]


def main():
    logger = get_logger("01_universe")
    cfg = load_config()
    event_date = pd.Timestamp(cfg["dates"]["event_date"])

    # 1. Historical S&P 500 constituents from fja05680/sp500
    sp500_se_path = download_cached(
        cfg["data_sources"]["sp500_hist_url"],
        RAW_DIR / "sp500_ticker_start_end.csv",
        logger,
    )
    comp_dest = RAW_DIR / "sp500_historical_components.csv"
    if not comp_dest.exists():
        comp_url = find_latest_sp500_comp_url(logger)
    else:
        comp_url = cfg["data_sources"]["sp500_comp_url"]
    sp500_comp_path = download_cached(comp_url, comp_dest, logger)

    df_se = pd.read_csv(sp500_se_path)
    df_se["start_date"] = pd.to_datetime(df_se["start_date"])
    df_se["end_date"] = pd.to_datetime(df_se["end_date"], errors="coerce")

    # Point-in-time members on 2022-11-30
    pit_mask = (df_se["start_date"] <= event_date) & (
        df_se["end_date"].isna() | (df_se["end_date"] >= event_date)
    )
    pit_df = df_se.loc[pit_mask].copy()
    pit_df["ticker"] = pit_df["ticker"].astype(str).str.strip().str.upper()
    pit_tickers = sorted(pit_df["ticker"].unique())
    logger.info(f"Point-in-time S&P 500 tickers on {event_date.date()} from start_end: {len(pit_tickers)}")

    # Use sp500_ticker_start_end.csv (updated through 2026) as authoritative PIT list for 2022-11-30
    base_sp500 = pit_tickers
    universe_source = f"fja05680/sp500 sp500_ticker_start_end.csv as of {event_date.date()}"

    # 2. Fetch Wikipedia S&P 500, 400, 600 for GICS sectors & extended S&P 1500
    wiki_500 = fetch_wikipedia_table(
        "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
        "wiki_sp500.html",
        logger,
    )
    wiki_400 = fetch_wikipedia_table(
        "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
        "wiki_sp400.html",
        logger,
    )
    wiki_600 = fetch_wikipedia_table(
        "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
        "wiki_sp600.html",
        logger,
    )

    def norm_wiki(df, index_label):
        cols = {c.lower(): c for c in df.columns}
        sym_col = cols.get("symbol") or cols.get("ticker symbol") or list(df.columns)[0]
        sec_col = cols.get("gics sector") or cols.get("sector")
        sub_col = cols.get("gics sub-industry") or cols.get("sub-industry")
        name_col = cols.get("security") or cols.get("company")
        cik_col = cols.get("cik")
        out = pd.DataFrame({
            "ticker": df[sym_col].astype(str).str.strip().str.upper(),
            "company": df[name_col].astype(str).str.strip() if name_col else "",
            "gics_sector": df[sec_col].astype(str).str.strip() if sec_col else "Unknown",
            "gics_subindustry": df[sub_col].astype(str).str.strip() if sub_col else "Unknown",
            "cik": df[cik_col].astype(str).str.zfill(10) if cik_col else "",
            "wiki_index": index_label,
        })
        return out

    w500 = norm_wiki(wiki_500, "SP500")
    w400 = norm_wiki(wiki_400, "SP400")
    w600 = norm_wiki(wiki_600, "SP600")
    wiki_all = pd.concat([w500, w400, w600], ignore_index=True).drop_duplicates("ticker")

    # Build primary S&P 500 table
    sp500_df = pd.DataFrame({"ticker": base_sp500})
    sp500_df["yf_ticker"] = sp500_df["ticker"].map(lambda t: to_yf_ticker(KNOWN_RENAMES.get(t, t)))
    sp500_df["in_sp500_pit"] = True
    sp500_df = sp500_df.merge(
        wiki_all[["ticker", "company", "gics_sector", "gics_subindustry", "cik"]],
        on="ticker",
        how="left",
    )

    # Identify secondary share classes of the same firm (e.g., GOOGL/GOOG, FOX/FOXA, NWS/NWSA)
    # Keep primary common class or keep all S&P 500 lines and flag dual-class duplicates for Table 1
    DUAL_CLASS_SECONDARY = {"GOOG", "FOXA", "NWSA"}  # secondary share classes inside S&P 500
    sp500_df["is_secondary_share_class"] = sp500_df["ticker"].isin(DUAL_CLASS_SECONDARY)
    n_dual_excluded = int(sp500_df["is_secondary_share_class"].sum())

    # Extended S&P 1500 universe (PIT S&P 500 + current S&P 400 + current S&P 600)
    sp1500_extra = wiki_all[~wiki_all["ticker"].isin(sp500_df["ticker"])].copy()
    sp1500_extra["yf_ticker"] = sp1500_extra["ticker"].map(lambda t: to_yf_ticker(KNOWN_RENAMES.get(t, t)))
    sp1500_extra["in_sp500_pit"] = False
    sp1500_extra["is_secondary_share_class"] = sp1500_extra["ticker"].isin(DUAL_CLASS_SECONDARY)

    universe_df = pd.concat([sp500_df, sp1500_extra], ignore_index=True)
    universe_df = universe_df.drop_duplicates("ticker").reset_index(drop=True)
    universe_df.to_parquet(PROC_DIR / "universe.parquet", index=False)
    universe_df.to_csv(PROC_DIR / "universe.csv", index=False)

    summary = {
        "universe_source": universe_source,
        "sp500_pit_raw_count": int(len(sp500_df)),
        "sp500_secondary_share_class_excluded": n_dual_excluded,
        "sp500_after_dual_class": int((~sp500_df["is_secondary_share_class"]).sum()),
        "sp1500_total_raw_count": int(len(universe_df)),
        "sp400_added": int((universe_df["wiki_index"] == "SP400").sum()),
        "sp600_added": int((universe_df["wiki_index"] == "SP600").sum()),
    }
    with open(PROC_DIR / "sample_construction.json", "w") as f:
        json.dump(summary, f, indent=2)

    logger.info(f"Universe summary: {json.dumps(summary)}")


if __name__ == "__main__":
    main()
