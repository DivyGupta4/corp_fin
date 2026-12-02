"""Shared configuration, logging, seeding, and numeric helpers."""

import logging
import pathlib
import random
import numpy as np
import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_config():
    with open(ROOT / "config.yaml", "r") as f:
        return yaml.safe_load(f)


def set_all_seeds(seed: int):
    random.seed(seed)
    np.random.seed(seed)


def get_logger(name: str) -> logging.Logger:
    log_dir = ROOT / "output" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    fh = logging.FileHandler(log_dir / f"{name}.log", mode="w")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)
    return logger


def winsorise_series(s: pd.Series, lower: float = 0.01, upper: float = 0.99) -> pd.Series:
    valid = s.dropna()
    if valid.empty:
        return s
    lo, hi = valid.quantile(lower), valid.quantile(upper)
    return s.clip(lower=lo, upper=hi)


def to_yf_ticker(ticker: str) -> str:
    """Convert standard dot-class ticker (e.g. BRK.B) to Yahoo Finance hyphenated symbol."""
    return str(ticker).strip().upper().replace(".", "-")
