#!/usr/bin/env python3
"""Master end-to-end reproduction script for BU-3005 Corporate Finance Final Project."""

import subprocess
import sys
import time
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent
PY = sys.executable

PIPELINE = [
    "src/01_universe.py",
    "src/02_download_prices.py",
    "src/03_download_fundamentals.py",
    "src/04_download_factors_macro.py",
    "src/05_build_panel.py",
    "src/06_retail_attention.py",
    "src/07_partA_did_eventstudy.py",
    "src/08_partA_market_level.py",
    "src/09_partB_factor_decay.py",
    "src/10_robustness_placebos.py",
    "src/11_tables_figures.py",
]


def main():
    t0 = time.time()
    for step in PIPELINE:
        print(f"\n=== Running {step} ===", flush=True)
        res = subprocess.run([PY, str(ROOT / step)], cwd=str(ROOT))
        if res.returncode != 0:
            raise RuntimeError(f"Step failed: {step} (exit {res.returncode})")
    print(f"\n=== Pipeline completed in {time.time() - t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
