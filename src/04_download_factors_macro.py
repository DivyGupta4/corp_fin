#!/usr/bin/env python3
"""Phase 2.4: Download & cache Kenneth French factors/portfolios, OSAP anomalies, and FRED macro."""

import io
import pathlib
import zipfile
import numpy as np
import pandas as pd
import requests
from utils import ROOT, get_logger, load_config

RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
FRENCH_DIR = RAW_DIR / "french"
FRED_DIR = RAW_DIR / "fred"
OSAP_DIR = RAW_DIR / "osap"
for d in (FRENCH_DIR, FRED_DIR, OSAP_DIR, PROC_DIR):
    d.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "BU3005CorporateFinanceProject/1.0 (divy.gupta@ashoka.edu.in)"}

FRENCH_FILES = {
    "ff5_daily": "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip",
    "ff5_monthly": "F-F_Research_Data_5_Factors_2x3_CSV.zip",
    "mom_daily": "F-F_Momentum_Factor_daily_CSV.zip",
    "mom_monthly": "F-F_Momentum_Factor_CSV.zip",
    "st_rev_monthly": "F-F_ST_Reversal_Factor_CSV.zip",
    "lt_rev_monthly": "F-F_LT_Reversal_Factor_CSV.zip",
    "mom_10_monthly": "10_Portfolios_Prior_12_2_CSV.zip",
    "size_mom_6_monthly": "6_Portfolios_ME_Prior_12_2_CSV.zip",
    "size_bm_25_monthly": "25_Portfolios_5x5_CSV.zip",
}

FRENCH_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"


def parse_french_csv(raw_bytes: bytes, is_daily: bool, section_idx: int = 0) -> pd.DataFrame:
    """Parse first (Value-Weighted / main) numeric table from a Ken French CSV ZIP."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        csv_name = [n for n in zf.namelist() if n.lower().endswith(".csv")][0]
        text = zf.read(csv_name).decode("latin-1")

    lines = text.splitlines()
    blocks = []
    cur = []
    header = None
    for line in lines:
        s = line.strip()
        if not s:
            if cur and header is not None:
                blocks.append((header, cur))
                cur = []
                header = None
            continue
        first_tok = s.split(",")[0].strip()
        is_date_row = (
            (len(first_tok) == 8 and first_tok.isdigit())
            if is_daily
            else (len(first_tok) == 6 and first_tok.isdigit())
        )
        if is_date_row:
            cur.append(s)
        elif "," in s and not s.lower().startswith("copyright") and cur == []:
            header = [c.strip() for c in s.split(",")]
    if cur and header is not None:
        blocks.append((header, cur))

    hdr, rows = blocks[section_idx]
    if hdr[0] == "":
        hdr[0] = "date_raw"
    else:
        hdr = ["date_raw"] + hdr[1:]
    csv_str = "\n".join([",".join(hdr)] + rows)
    df = pd.read_csv(io.StringIO(csv_str))
    df["date_raw"] = df["date_raw"].astype(str).str.strip()
    if is_daily:
        df["date"] = pd.to_datetime(df["date_raw"], format="%Y%m%d")
    else:
        df["date"] = pd.to_datetime(df["date_raw"], format="%Y%m") + pd.offsets.MonthEnd(0)
        df["ym"] = df["date"].dt.to_period("M").astype(str)
    for col in df.columns:
        if col not in ("date_raw", "date", "ym"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df.loc[df[col] <= -99.0, col] = np.nan
            df[col] = df[col] / 100.0  # Convert percent to decimal!
    return df.drop(columns=["date_raw"])


def download_french(logger):
    parsed = {}
    for key, fname in FRENCH_FILES.items():
        dest = FRENCH_DIR / fname
        if not dest.exists():
            logger.info(f"Downloading Ken French {fname}")
            resp = requests.get(FRENCH_BASE + fname, headers=HEADERS, timeout=45)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
        is_daily = "daily" in key
        df = parse_french_csv(dest.read_bytes(), is_daily=is_daily, section_idx=0)
        # Normalise column names
        df.columns = [c.strip().lower().replace("-", "_").replace(" ", "_") for c in df.columns]
        parsed[key] = df
        df.to_parquet(PROC_DIR / f"french_{key}.parquet", index=False)
        logger.info(f"Parsed {key}: {len(df)} rows, cols={list(df.columns)[:8]}")

    # Build combined daily and monthly factor panels (in decimal)
    ff_d = parsed["ff5_daily"].merge(parsed["mom_daily"], on="date", how="inner")
    ff_d.to_parquet(PROC_DIR / "factors_daily.parquet", index=False)

    ff_m = (
        parsed["ff5_monthly"]
        .merge(parsed["mom_monthly"].drop(columns=["date"]), on="ym", how="inner")
        .merge(parsed["st_rev_monthly"].drop(columns=["date"]), on="ym", how="left")
        .merge(parsed["lt_rev_monthly"].drop(columns=["date"]), on="ym", how="left")
    )
    ff_m.to_parquet(PROC_DIR / "factors_monthly.parquet", index=False)

    # Sanity assertion: factor returns must be in decimals (std < 0.20, not percent)
    assert ff_m["mkt_rf"].std() < 0.20, "Monthly Mkt-RF looks like percent instead of decimal!"
    assert ff_d["mkt_rf"].std() < 0.10, "Daily Mkt-RF looks like percent instead of decimal!"
    logger.info(f"Saved factors_daily ({len(ff_d)} rows) and factors_monthly ({len(ff_m)} rows)")


def download_fred(cfg, logger):
    frames = []
    for sid in cfg["data_sources"]["fred_series"]:
        dest = FRED_DIR / f"{sid}.csv"
        if not dest.exists():
            url = cfg["data_sources"]["fred_base_url"] + sid
            logger.info(f"Downloading FRED {sid}")
            resp = requests.get(url, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            dest.write_text(resp.text, encoding="utf-8")
        df = pd.read_csv(dest)
        date_col = df.columns[0]
        val_col = df.columns[1]
        df = df.rename(columns={date_col: "date", val_col: sid.lower()})
        df["date"] = pd.to_datetime(df["date"])
        df[sid.lower()] = pd.to_numeric(df[sid.lower()], errors="coerce")
        frames.append(df.set_index("date"))

    macro_d = pd.concat(frames, axis=1).sort_index().reset_index()
    if "dgs10" in macro_d.columns and "dgs2" in macro_d.columns and "t10y2y" not in macro_d.columns:
        macro_d["t10y2y"] = macro_d["dgs10"] - macro_d["dgs2"]
    macro_d.to_parquet(PROC_DIR / "macro_daily.parquet", index=False)

    macro_m = macro_d.copy()
    macro_m["ym"] = macro_m["date"].dt.to_period("M").astype(str)
    macro_m = macro_m.groupby("ym", as_index=False).mean(numeric_only=True)
    macro_m.to_parquet(PROC_DIR / "macro_monthly.parquet", index=False)
    logger.info(f"Saved macro_daily ({len(macro_d)} rows) and macro_monthly ({len(macro_m)} rows)")


def download_osap(logger):
    """Download Open Source Asset Pricing PredictorPortsFull & SignalDoc from HuggingFace."""
    ports_url = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/main/Portfolios/Full%20Sets%20OP/PredictorPortsFull.parquet"
    doc_url = "https://huggingface.co/datasets/OpenSourceAP/CrossSection/resolve/main/SignalDoc.csv"

    ports_path = OSAP_DIR / "PredictorPortsFull.parquet"
    doc_path = OSAP_DIR / "SignalDoc.csv"

    for url, dest in [(doc_url, doc_path), (ports_url, ports_path)]:
        if not dest.exists() or dest.stat().st_size == 0:
            logger.info(f"Downloading OSAP {dest.name} from HuggingFace")
            resp = requests.get(url, headers=HEADERS, timeout=120)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
        else:
            logger.info(f"Using cached OSAP {dest.name}")

    ports = pd.read_parquet(ports_path)
    doc = pd.read_csv(doc_path)
    logger.info(f"OSAP PredictorPortsFull shape={ports.shape}, cols={list(ports.columns)}")
    logger.info(f"OSAP date range: {ports['date'].min()} to {ports['date'].max()}")
    logger.info(f"OSAP SignalDoc shape={doc.shape}, cols={list(doc.columns)[:12]}")


def main():
    logger = get_logger("04_download_factors_macro")
    cfg = load_config()
    download_french(logger)
    download_fred(cfg, logger)
    try:
        download_osap(logger)
    except Exception as exc:
        logger.warning(f"OSAP download issue: {exc}")


if __name__ == "__main__":
    main()
