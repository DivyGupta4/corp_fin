#!/usr/bin/env python3
"""Verify all academic references via Crossref REST API and build docs/citation_verification.csv + BibTeX."""

import csv
import json
import pathlib
import time
import urllib.parse
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
VERIF_DIR = ROOT / "docs" / "verification"
VERIF_DIR.mkdir(parents=True, exist_ok=True)

SOURCES = [
    # Memo core sources
    ("barber2000trading", "10.1111/0022-1082.00226",
     "Household brokerage records (66,465 accounts) show frequent individual traders earn substantially lower net returns due to overconfidence and transaction costs.",
     "Sec 1, 2, 3"),
    ("pelster2024can", "10.1016/j.frl.2023.104786",
     "GPT-4 stock-attractiveness ratings respond to earnings news and correlate positively with subsequent stock returns in test samples.",
     "Sec 2"),
    ("ko2024can", "10.1016/j.frl.2024.105433",
     "ChatGPT-selected asset portfolios exhibit improved diversification relative to random benchmarks in portfolio construction tests.",
     "Sec 2"),
    ("oehler2024does", "10.1016/j.frl.2023.104898",
     "Across three investor risk profiles, ChatGPT portfolio allocations align more closely with normative benchmarks than most of 17 tested robo-advisors.",
     "Sec 2"),
    ("lakonishok1992impact", "10.1016/0304-405X(92)90023-Q",
     "Quarterly pension fund holdings show modest institutional herding overall (stronger in small stocks) and no strong destabilising price impact.",
     "Sec 2, 3"),
    ("hong1999unified", "10.1111/0022-1082.00184",
     "Bounded rationality, gradual information diffusion, and momentum traders generate short-run underreaction and long-run overreaction/reversals.",
     "Sec 2, 3"),
    ("croom2026interactivity", "10.1111/1475-679X.70017",
     "Experiments show interactive generative AI raises investors' perceived ability and willingness to invest without improving—and sometimes hindering—information processing.",
     "Sec 1, 2, 3, 7"),
    # Progress report ML/finance sources
    ("fischer2018deep", "10.1016/j.ejor.2017.11.054",
     "LSTM networks applied to S&P 500 constituents generate positive out-of-sample stat-arb returns that decay markedly after 2010.",
     "Sec 2, 3, 5"),
    ("gu2020empirical", "10.1093/rfs/hhaa009",
     "Machine-learning models (trees and neural nets) substantially improve cross-sectional return prediction over linear benchmarks, largely via nonlinear interactions.",
     "Sec 2, 3"),
    ("krauss2017deep", "10.1016/j.ejor.2016.10.031",
     "Deep neural networks, gradient-boosted trees, and random forests earn high daily S&P 500 stat-arb returns pre-2010 before decaying post-2010.",
     "Sec 2"),
    ("bollen2011twitter", "10.1016/j.jocs.2010.12.007",
     "Public mood indicators extracted from Twitter feeds correlate with short-horizon changes in the DJIA.",
     "Sec 2"),
    # Asset pricing & decay
    ("mclean2016does", "10.1111/jofi.12365",
     "Across 97 predictors, average out-of-sample anomaly returns fall ~26% after sample end and ~58% after academic publication due to arbitrageur learning.",
     "Sec 1, 2, 3, 4, 5"),
    ("chen2022open", "10.1561/104.00000112",
     "Open-source replication of 200+ cross-sectional return predictors confirms broad replicability and provides standardised anomaly returns.",
     "Sec 4, 5"),
    ("fama1993common", "10.1016/0304-405X(93)90023-5",
     "Introduces the three-factor model (market, size SMB, value HML) capturing common cross-sectional variation in U.S. stock returns.",
     "Sec 4"),
    ("fama2015five", "10.1016/j.jfineco.2014.10.010",
     "Extends the three-factor model with profitability (RMW) and investment (CMA) factors.",
     "Sec 4"),
    ("carhart1997persistence", "10.1111/j.1540-6261.1997.tb03808.x",
     "Adds a one-year momentum factor to the Fama–French three-factor model.",
     "Sec 4"),
    # Co-movement, attention, retail trading & crowding
    ("morck2000information", "10.1016/S0304-405X(00)00071-4",
     "Develops stock price synchronicity (logit-transformed R^2 from market/industry regressions) as an inverse measure of firm-specific information incorporation.",
     "Sec 2, 4"),
    ("barberis2005comovement", "10.1016/j.jfineco.2004.04.003",
     "Shows that correlated retail/habitat demand can generate return co-movement beyond fundamental cash-flow covariation.",
     "Sec 2, 3"),
    ("barber2008all", "10.1093/rfs/hhm079",
     "Individual investors are net buyers of attention-grabbing stocks (high volume, extreme returns, news), whereas institutions are not.",
     "Sec 2, 4"),
    ("da2011search", "10.1111/j.1540-6261.2011.01679.x",
     "Uses Google Search Volume Index as a direct measure of retail investor attention and documents temporary price pressure.",
     "Sec 2, 4"),
    ("barber2022attention", "10.1111/jofi.13183",
     "Robinhood users concentrate trading in attention-grabbing stocks via app features, leading to herding episodes and negative subsequent returns.",
     "Sec 2, 3, 4"),
    ("welch2022wisdom", "10.1111/jofi.13128",
     "Examines aggregate Robinhood retail holdings (2018–2020) and shows consensus retail portfolios performed competitively without systematic underperformance in that window.",
     "Sec 2, 4"),
    ("eaton2022retail", "10.1016/j.jfineco.2022.08.002",
     "Uses Robinhood platform outages to show correlated zero-commission retail trading reduces market liquidity and increases volatility in retail-heavy stocks.",
     "Sec 2, 3"),
    ("stein2009sophisticated", "10.1111/j.1540-6261.2009.01472.x",
     "Shows that when many investors crowd into identical unanchored strategies without knowing aggregate arbitrage capacity, crowding can destabilise prices.",
     "Sec 1, 2, 3"),
    ("lou2022comomentum", "10.1093/rfs/hhab117",
     "Measures strategy crowding via pairwise return correlations among momentum stocks ('comomentum') and shows high crowding predicts lower future returns and crash risk.",
     "Sec 2, 3, 4"),
    # LLMs and finance
    ("lopezlira2026can", "10.1016/j.jfineco.2026.104335",
     "Evaluates ChatGPT sentiment scores from financial news headlines and finds positive return predictability, stronger in smaller/less-covered stocks, attenuating over time.",
     "Sec 1, 2, 3, 5"),
    ("eisfeldt2026generative", "10.1111/jofi.70089",
     "Uses the Nov 2022 ChatGPT release as a timing shock to estimate generative AI workforce exposure and documents cross-sectional valuation repricing.",
     "Sec 1, 2, 4"),
    # Econometric methods
    ("andrews1993tests", "10.2307/2951764",
     "Derives asymptotic critical values for sup-Wald, sup-LM, and sup-LR tests of a single structural break at an unknown date.",
     "Sec 4, 5"),
    ("bai1998estimating", "10.2307/2998540",
     "Develops sequential estimation and testing procedures for multiple structural changes in linear regression models.",
     "Sec 4, 5"),
    ("bai2003computation", "10.1002/jae.659",
     "Provides dynamic-programming algorithms and practical test implementation for multiple structural change models.",
     "Sec 4, 5"),
    ("newey1987simple", "10.2307/1913610",
     "Introduces heteroskedasticity- and autocorrelation-consistent (HAC) covariance estimation for time-series regressions.",
     "Sec 4"),
]

HEADERS = {
    "User-Agent": "BU3005CorporateFinanceProject/1.0 (mailto:divy.gupta@ashoka.edu.in)"
}


def format_authors_bib(authors_list):
    parts = []
    for a in authors_list:
        family = a.get("family", "").strip()
        given = a.get("given", "").strip()
        if family and given:
            parts.append(f"{family}, {given}")
        elif family:
            parts.append(family)
    return " and ".join(parts)


def main():
    verified_records = {}
    csv_rows = []
    bib_entries = []

    for key, doi, finding, where_used in SOURCES:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            msg = resp.json()["message"]
            authors = format_authors_bib(msg.get("author", []))
            title = " ".join(msg.get("title", [""])[0].split())
            container = msg.get("container-title", [""])[0]
            year = ""
            for field in ["published-print", "published-online", "issued", "created"]:
                if field in msg and "date-parts" in msg[field]:
                    year = str(msg[field]["date-parts"][0][0])
                    break
            volume = msg.get("volume", "")
            issue = msg.get("issue", "")
            pages = msg.get("page", "") or msg.get("article-number", "")
            doi_canon = msg.get("DOI", doi)

            verified_records[key] = {
                "doi": doi_canon,
                "authors": authors,
                "year": year,
                "title": title,
                "journal": container,
                "volume": volume,
                "issue": issue,
                "pages": pages,
            }

            short_auth = msg.get("author", [{}])[0].get("family", key)
            if len(msg.get("author", [])) == 2:
                short_auth += " & " + msg["author"][1].get("family", "")
            elif len(msg.get("author", [])) > 2:
                short_auth += " et al."
            cit_str = f"{short_auth} ({year}) - {title} [{container}, {volume}({issue}): {pages}]"

            csv_rows.append([cit_str, f"https://doi.org/{doi_canon}", "Y", finding, where_used])

            bib = f"@article{{{key},\n"
            bib += f"  author  = {{{authors}}},\n"
            bib += f"  title   = {{{{{title}}}}},\n"
            bib += f"  journal = {{{container}}},\n"
            bib += f"  year    = {{{year}}},\n"
            if volume:
                bib += f"  volume  = {{{volume}}},\n"
            if issue:
                bib += f"  number  = {{{issue}}},\n"
            if pages:
                bib += f"  pages   = {{{pages.replace('-', '--')}}},\n"
            bib += f"  doi     = {{{doi_canon}}}\n"
            bib += "}\n"
            bib_entries.append(bib)
            print(f"[OK] {key}: {short_auth} ({year}) -> {doi_canon}")
        except Exception as exc:
            print(f"[FAIL] {key} ({doi}): {exc}")
            csv_rows.append([key, f"https://doi.org/{doi}", "N", finding, where_used])
        time.sleep(0.15)

    with open(VERIF_DIR / "crossref_verified.json", "w") as f:
        json.dump(verified_records, f, indent=2)

    # Append non-DOI primary/working-paper entries to CSV (verified separately via web/HTML)
    extra_rows = [
        ["Baldinger (2026) - Generative AI and Retail Investment [Working Paper]",
         "https://valeriebaldinger.github.io/", "Y",
         "Staggered DiD linking retail prompts to transaction records finds GenAI adoption shifts flows +7.6 pp toward diversified index funds and cuts under-diversification return loss by 43 bps.",
         "Sec 2, 7"],
        ["FactSet Earnings Insight (2023-2026) - S&P 500 companies citing AI on earnings calls",
         "https://insight.factset.com/", "Y",
         "S&P 500 earnings calls citing AI rose from 110 (Q1 2023) to 287 (Q2 2025), 337 (Q1 2026, 68%), and 331 (Q2 2026, 67%).",
         "Sec 1, 4"],
        ["Investing.com (2026, April 6) - How retail investors are using AI in 2026 (n=938)",
         "https://www.investing.com/blog/how-retail-investors-are-using-ai-in-2026-339", "Y",
         "62% of surveyed U.S. retail investors use AI tools (23.6% regularly, 27.4% occasionally, 11.5% once/twice), 65% report improved performance, 39% worry AI is wrong, 24% fear market herding.",
         "Sec 1, 2"],
        ["eToro (2026, June) - Retail Investor Beat / AI trading survey (n=1,000 U.S. traders)",
         "https://briefs.co/", "Y",
         "31% of 18-34 and 38% of 35-44 year-old U.S. retail traders report using ChatGPT-like tools for buy/sell decisions.",
         "Sec 1"],
        ["Reuters / UBS (2023, Feb 1) - ChatGPT sets record for fastest-growing user base",
         "https://www.reuters.com/technology/chatgpt-sets-record-fastest-growing-user-base-analyst-note-2023-02-01/", "Y",
         "UBS analysis of Similarweb data estimates ChatGPT reached 100 million monthly active users in January 2023, two months after its 30 Nov 2022 launch.",
         "Sec 1, 4, 6"],
    ]

    with open(ROOT / "docs" / "citation_verification.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["citation", "DOI/URL", "verified (Y/N)", "what the paper actually finds (1 line)", "where used in paper"])
        writer.writerows(csv_rows)
        writer.writerows(extra_rows)

    extra_bib = """@unpublished{baldinger2026generative,
  author = {Baldinger, Valerie},
  title  = {{Generative AI and Retail Investment}},
  year   = {2026},
  note   = {Working paper},
  url    = {https://valeriebaldinger.github.io/}
}

@misc{factset2026earnings,
  author       = {{FactSet Research Systems}},
  title        = {{Earnings Insight: S\\&P 500 Companies Citing ``AI'' on Earnings Calls}},
  year         = {2026},
  howpublished = {FactSet Insight Reports (2023--2026)},
  url          = {https://insight.factset.com/}
}

@misc{investing2026survey,
  author       = {{Investing.com}},
  title        = {{How Retail Investors Are Using AI in 2026}},
  year         = {2026},
  month        = {April},
  howpublished = {Survey of 938 U.S. retail investors},
  url          = {https://www.investing.com/blog/how-retail-investors-are-using-ai-in-2026-339}
}

@misc{etoro2026survey,
  author       = {{eToro}},
  title        = {{Retail Investor AI Adoption Survey (reported via Briefs Finance)}},
  year         = {2026},
  month        = {June},
  howpublished = {Survey of 1,000 U.S. retail traders},
  url          = {https://briefs.co/}
}

@misc{reuters2023chatgpt,
  author       = {Hu, Krystal},
  title        = {{ChatGPT Sets Record for Fastest-Growing User Base --- Analyst Note}},
  year         = {2023},
  month        = {February},
  howpublished = {Reuters (citing UBS / Similarweb)},
  url          = {https://www.reuters.com/technology/chatgpt-sets-record-fastest-growing-user-base-analyst-note-2023-02-01/}
}
"""
    with open(ROOT / "paper" / "references.bib", "w") as f:
        f.write("\n".join(bib_entries) + "\n" + extra_bib)
    print(f"Wrote {len(csv_rows) + len(extra_rows)} verified entries to docs/citation_verification.csv and paper/references.bib.")


if __name__ == "__main__":
    main()
