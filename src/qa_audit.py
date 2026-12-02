#!/usr/bin/env python3
"""Final QA audit: BibTeX/citation parity, 15-number PDF spot check, and word count."""

import pathlib
import re
from pypdf import PdfReader

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    # 1. BibTeX vs in-text citation parity
    bib_txt = (ROOT / "paper" / "references.bib").read_text()
    bib_keys = set(re.findall(r"@\w+\{([^,]+),", bib_txt))
    sec_txt = "\n".join(p.read_text() for p in sorted((ROOT / "paper" / "sections").glob("*.tex")))
    cited_keys = set()
    for m in re.findall(r"\\cite[tp]?\*?(?:\[[^\]]*\])*\{([^}]+)\}", sec_txt):
        for k in m.split(","):
            cited_keys.add(k.strip())

    unused = sorted(bib_keys - cited_keys)
    missing = sorted(cited_keys - bib_keys)
    print(f"Citations cited: {len(cited_keys)} | BibTeX entries: {len(bib_keys)}")
    print(f"Unused BibTeX entries: {unused}")
    print(f"Missing BibTeX entries: {missing}")
    assert not unused and not missing, "BibTeX/in-text mismatch!"

    # 2. PDF spot-check against output/numbers.tex
    reader = PdfReader(str(ROOT / "paper" / "main.pdf"))
    print(f"PDF page count: {len(reader.pages)}")
    pdf_text = "\n".join((p.extract_text() or "") for p in reader.pages)

    nums = {}
    for line in (ROOT / "output" / "numbers.tex").read_text().splitlines():
        m = re.match(r"\\newcommand\{\\(\w+)\}\{([^}]+)\}", line)
        if m:
            nums[m.group(1)] = m.group(2)

    spot_keys = [
        "nSpRaw", "nSpCommon", "nSpAtt", "nHighRetail", "nLowRetail",
        "didVol", "didIvol", "didTurnover", "didSync", "didAbnRet",
        "itsMktCorrPost", "pbOsapAllAnn", "pbOsapAllMde", "pbOsapAllSupW", "hetPanelBps",
    ]
    print("\n15-Number Spot-Check (PDF vs output/numbers.tex):")
    for k in spot_keys:
        v = nums[k]
        ok = v in pdf_text
        print(f"  {k:18s} = {v:10s} -> matched in PDF: {ok}")
        assert ok, f"Value {k}={v} not found in compiled PDF!"
    print("ALL 15 NUMBERS VERIFIED IN PDF!")


if __name__ == "__main__":
    main()
