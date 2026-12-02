#!/usr/bin/env python3
"""Count words in Abstract and main body (Sections 1-8) excluding tables, figures, equations, and appendices."""

import pathlib
import re

PAPER_DIR = pathlib.Path(__file__).resolve().parents[1] / "paper"
SECTIONS_DIR = PAPER_DIR / "sections"


def clean_tex_words(tex: str) -> list[str]:
    # Remove comments
    tex = re.sub(r"(?m)^%.*$", "", tex)
    tex = re.sub(r"(?<!\\)%.*$", "", tex, flags=re.M)
    # Remove figure, table, equation, align environments
    for env in ["figure", "table", "equation", "align", "tabular", "threeparttable", "tablenotes"]:
        tex = re.sub(rf"\\begin\{{{env}\*?\}}.*?\\end\{{{env}\*?\}}", " ", tex, flags=re.S)
    # Remove \input{...}, \label{...}, \ref{...}
    tex = re.sub(r"\\(input|label|includegraphics|caption|vspace|hspace)\b(\[[^\]]*\])?\{[^}]*\}", " ", tex)
    # Replace \citet{k} / \citep{k} with placeholder word "(Author Year)" so citations count realistically (~2 words)
    tex = re.sub(r"\\cite[tp]?\*?(\[[^\]]*\])*\{([^}]*)\}", lambda m: " AuthorYear " * (m.group(2).count(",") + 1), tex)
    # Remove remaining LaTeX commands while keeping inner text
    tex = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", tex)
    tex = re.sub(r"[{}~$^_\\&]", " ", tex)
    words = re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*", tex)
    return words


def main():
    abs_words = clean_tex_words((SECTIONS_DIR / "00_abstract.tex").read_text())
    print(f"Abstract: {len(abs_words)} words (target: 200-250)")

    body_files = [
        "01_introduction.tex",
        "02_literature.tex",
        "03_framework.tex",
        "04_data_methodology.tex",
        "05_results.tex",
        "06_robustness.tex",
        "07_discussion.tex",
        "08_conclusion.tex",
    ]
    total = 0
    for fn in body_files:
        w = len(clean_tex_words((SECTIONS_DIR / fn).read_text()))
        total += w
        print(f"  {fn}: {w} words")
    print(f"Total main body (Sec 1-8): {total} words (required: 4,000-7,000; target: 6,000-6,500)")


if __name__ == "__main__":
    main()
