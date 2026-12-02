#!/usr/bin/env python3
"""Phase 6: Generate all vector PDF figures, auto-generated LaTeX tables, and output/numbers.tex."""

import json
import pathlib
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch
from utils import ROOT, get_logger, load_config

PROC_DIR = ROOT / "data" / "processed"
OUT_DIR = ROOT / "output"
FIG_DIR = OUT_DIR / "figures"
TAB_DIR = OUT_DIR / "tables"
FIG_DIR.mkdir(parents=True, exist_ok=True)
TAB_DIR.mkdir(parents=True, exist_ok=True)

# Colourblind-safe Okabe-Ito palette
C_BLUE = "#0072B2"
C_VERM = "#D55E00"
C_GREEN = "#009E73"
C_PURPLE = "#CC79A7"
C_AMBER = "#E69F00"
C_DARK = "#2B2B2B"
C_GRAY = "#7F7F7F"

mpl.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "figure.dpi": 300,
    "savefig.bbox": "tight",
})

OUTCOME_LABELS = {
    "realised_vol": "Realised Volatility (Ann.)",
    "ivol_ff5": "Idiosyncratic Vol. (FF5, Ann.)",
    "abn_turnover": "Abnormal Log Turnover",
    "synchronicity": "Price Synchronicity (Logit $R^2$)",
    "abn_ret_ff5m": "Abnormal Return (FF5+Mom)",
    "log_amihud": "Log(1 + Amihud Illiquidity)",
    "ret_m": "Monthly Return",
    "r2_sync": "Market/Sector $R^2$",
}


def stars(p: float) -> str:
    if pd.isna(p):
        return ""
    if p < 0.01:
        return "***"
    if p < 0.05:
        return "**"
    if p < 0.10:
        return "*"
    return ""


def tex_escape(s: str) -> str:
    return (
        str(s)
        .replace("&", "\\&")
        .replace("%", "\\%")
        .replace("_", "\\_")
        .replace("#", "\\#")
    )


def make_fig0_conceptual():
    fig, ax = plt.subplots(figsize=(8.8, 4.0))
    ax.set_xlim(0, 10.6)
    ax.set_ylim(0, 5.2)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc="#F4F7FA", ec=C_DARK):
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.14,rounding_size=0.15", facecolor=fc, edgecolor=ec, lw=1.2)
        ax.add_patch(p)
        ax.text(x + w / 2, y + h * 0.72, title, ha="center", va="center", fontweight="bold", fontsize=8.4, color=ec)
        ax.text(x + w / 2, y + h * 0.30, body, ha="center", va="center", fontsize=7.3, color=C_DARK)

    box(0.15, 1.9, 2.25, 1.35, "Shock / Timing Marker", "Widely Accessible GenAI\n(ChatGPT, 30 Nov 2022)\nInfo-processing cost ↓", "#EBF3FA", C_BLUE)
    box(3.1, 3.45, 2.85, 1.35, "H1 / P1: Decision Support", "Better analysis of filings & news\n(esp. accounting/info signals)\n[Individual quality unobserved]", "#EBF8F2", C_GREEN)
    box(3.1, 0.35, 2.85, 1.35, "H2 / P2: Common Signals", "Correlated attention & trades\nin high-retail-attention stocks\n(Barber & Odean; Stein 2009)", "#FDF2EC", C_VERM)
    box(6.75, 3.45, 3.65, 1.35, "Part A: Stock & Market Outcomes", "Turnover, volatility, synchronicity,\npairwise correlation & dispersion\n(High- vs. Low-Retail DiD)", "#F7F7F7", C_DARK)
    box(6.75, 0.35, 3.65, 1.35, "Part B: Factor & Anomaly Returns", "H3: Compression of published\npremia (esp. info-intensive)\nvs. pre-existing trend & noise", "#F7F7F7", C_DARK)

    arrow_kw = dict(arrowstyle="-|>", lw=1.3, color=C_DARK, mutation_scale=12)
    ax.annotate("", xy=(3.02, 4.10), xytext=(2.46, 2.85), arrowprops=arrow_kw)
    ax.annotate("", xy=(3.02, 1.05), xytext=(2.46, 2.30), arrowprops=arrow_kw)
    ax.annotate("", xy=(6.68, 4.10), xytext=(6.02, 4.10), arrowprops=arrow_kw)
    ax.annotate("", xy=(6.68, 1.05), xytext=(6.02, 1.05), arrowprops=arrow_kw)
    ax.annotate("", xy=(6.68, 3.75), xytext=(6.02, 1.35), arrowprops=dict(arrowstyle="-|>", lw=1.1, ls="--", color=C_VERM, mutation_scale=11))
    ax.annotate("", xy=(6.68, 1.35), xytext=(6.02, 3.75), arrowprops=dict(arrowstyle="-|>", lw=1.1, ls="--", color=C_GREEN, mutation_scale=11))

    fig.savefig(FIG_DIR / "fig0_conceptual_framework.pdf")
    plt.close(fig)


def make_fig1_market_dynamics(mkt: pd.DataFrame):
    fig, axes = plt.subplots(3, 1, figsize=(8.0, 7.2), sharex=True)
    ev = pd.Timestamp("2022-11-30")
    covid_s, covid_e = pd.Timestamp("2020-03-01"), pd.Timestamp("2020-06-30")

    panels = [
        (axes[0], "vol_all", "S&P 500 Mean Realised Volatility (Annualised)", "Realised Vol.", C_BLUE),
        (axes[1], "corr_all", "Mean Pairwise Daily Return Correlation", "Pairwise Corr.", C_VERM),
        (axes[2], "disp_all", "Cross-Sectional Monthly Return Dispersion (SD)", "Return SD", C_GREEN),
    ]
    for ax, col, title, ylab, clr in panels:
        ax.axvspan(covid_s, covid_e, color="#CCCCCC", alpha=0.35, label="COVID-19 Stress (Mar–Jun 2020)")
        ax.plot(mkt["date"], mkt[col], color=clr, lw=1.5, label=ylab)
        ax.axvline(ev, color=C_DARK, ls="--", lw=1.3, label="ChatGPT Launch (30 Nov 2022)")
        ax.set_title(title, loc="left")
        ax.set_ylabel(ylab)

    axes[0].legend(loc="upper right", frameon=True, ncol=3, fontsize=7.8)
    axes[2].xaxis.set_major_locator(mdates.YearLocator())
    axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axes[2].set_xlabel("Month")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_market_dynamics.pdf")
    plt.close(fig)


def make_fig2_event_study(es: pd.DataFrame, pt: pd.DataFrame):
    fig, axes = plt.subplots(2, 2, figsize=(8.4, 5.8), sharex=True)
    outcomes = ["abn_turnover", "realised_vol", "synchronicity", "abn_ret_ff5m"]
    titles = [
        "(a) Abnormal Log Turnover",
        "(b) Realised Volatility (Annualised)",
        "(c) Price Synchronicity (Logit $R^2$)",
        "(d) Abnormal Return (FF5+Momentum)",
    ]
    for ax, y, title in zip(axes.flat, outcomes, titles):
        sub = es[es["outcome"] == y].sort_values("rel_month")
        p_pre = pt.loc[pt["outcome"] == y, "pre_pvalue"].values[0]
        ax.axhline(0, color=C_GRAY, lw=0.9)
        ax.axvline(-0.5, color=C_DARK, ls="--", lw=1.1)
        ax.errorbar(
            sub["rel_month"], sub["coef"],
            yerr=1.96 * sub["se"],
            fmt="o-", color=C_BLUE, ecolor="#7FB3D5", elinewidth=1.2, capsize=2.5, markersize=3.8,
        )
        ax.set_title(f"{title}\n(Pre-trend Wald p = {p_pre:.3f})", loc="left", fontsize=9.5)
        ax.set_ylabel("DiD Coef. (High − Low)")
    axes[1, 0].set_xlabel("Months Relative to Dec 2022 (k = −1 Omitted)")
    axes[1, 1].set_xlabel("Months Relative to Dec 2022 (k = −1 Omitted)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_dynamic_event_study.pdf")
    plt.close(fig)


def make_fig3_raw_trends(pm: pd.DataFrame, att: pd.DataFrame, mkt: pd.DataFrame):
    df = pm.merge(att[["ticker", "att19_high_retail"]], on="ticker", how="inner")
    df = df[df["in_sp500_pit"] & (~df["is_secondary_share_class"]) & df["att19_high_retail"].notna()].copy()
    df["date"] = pd.to_datetime(df["ym"] + "-01") + pd.offsets.MonthEnd(0)
    df = df[(df["date"] >= "2021-01-01") & (df["date"] <= "2024-12-31")]

    grp = df.groupby(["date", "att19_high_retail"], as_index=False)[["abn_turnover", "realised_vol", "synchronicity"]].mean()
    hi = grp[grp["att19_high_retail"] == 1.0]
    lo = grp[grp["att19_high_retail"] == 0.0]

    mkt_sub = mkt[(mkt["date"] >= "2021-01-01") & (mkt["date"] <= "2024-12-31")]

    fig, axes = plt.subplots(2, 2, figsize=(8.4, 5.6), sharex=True)
    ev = pd.Timestamp("2022-11-30")

    pairs = [
        (axes[0, 0], hi["date"], hi["abn_turnover"], lo["date"], lo["abn_turnover"], "(a) Abnormal Log Turnover", "Abn. Log Turnover"),
        (axes[0, 1], hi["date"], hi["realised_vol"], lo["date"], lo["realised_vol"], "(b) Mean Realised Volatility", "Realised Vol."),
        (axes[1, 0], hi["date"], hi["synchronicity"], lo["date"], lo["synchronicity"], "(c) Price Synchronicity (Logit $R^2$)", "Synchronicity"),
        (axes[1, 1], mkt_sub["date"], mkt_sub["corr_high"], mkt_sub["date"], mkt_sub["corr_low"], "(d) Within-Group Pairwise Correlation", "Pairwise Corr."),
    ]
    for ax, d1, y1, d2, y2, title, ylab in pairs:
        ax.plot(d1, y1, color=C_VERM, lw=1.6, label="High Retail Attention (T3)")
        ax.plot(d2, y2, color=C_BLUE, lw=1.6, ls="-.", label="Low Retail Attention (T1)")
        ax.axvline(ev, color=C_DARK, ls="--", lw=1.1)
        ax.set_title(title, loc="left", fontsize=9.5)
        ax.set_ylabel(ylab)
        ax.xaxis.set_major_locator(mdates.YearLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    axes[0, 0].legend(loc="upper left", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_raw_trends_groups.pdf")
    plt.close(fig)


def make_fig4_partB_rolling(roll: pd.DataFrame, kf: pd.DataFrame):
    fig, axes = plt.subplots(2, 1, figsize=(8.2, 6.2), sharex=True)
    ev = pd.Timestamp("2022-11-30")

    r36 = roll[roll["window_m"] == 36].copy()
    series_cfg = [
        ("hml", "Value (HML)", C_BLUE, "-"),
        ("mom", "Momentum (UMD)", C_VERM, "-"),
        ("osap_ew_info", "OSAP Info-Intensive (EW)", C_GREEN, "-"),
        ("osap_ew_price", "OSAP Price/Tech (EW)", C_PURPLE, "--"),
    ]
    for col, lbl, clr, ls in series_cfg:
        s = r36[r36["strategy"] == col]
        axes[0].plot(s["date"], s["alpha_ann"] * 100.0, color=clr, ls=ls, lw=1.5, label=lbl)
    axes[0].axhline(0, color=C_GRAY, lw=0.8)
    axes[0].axvline(ev, color=C_DARK, ls="--", lw=1.2)
    axes[0].set_title("(a) Rolling 36-Month Annualised FF5 Alpha (%)", loc="left")
    axes[0].set_ylabel("Alpha (% p.a.)")
    axes[0].legend(loc="upper right", ncol=2, fontsize=8)

    kf_s = kf[kf["date"] >= "2000-01-01"].copy()
    for col, lbl, clr, ls in series_cfg:
        s = kf_s[["date", col]].dropna()
        cum = (1.0 + s[col]).cumprod()
        cum = cum / cum.iloc[0]
        axes[1].plot(s["date"], np.log(cum), color=clr, ls=ls, lw=1.5, label=lbl)
    axes[1].axvline(ev, color=C_DARK, ls="--", lw=1.2, label="ChatGPT Launch (30 Nov 2022)")
    axes[1].set_title("(b) Cumulative Log Excess Return Index (Jan 2000 = 0)", loc="left")
    axes[1].set_ylabel("Cum. Log Return")
    axes[1].set_xlabel("Date")
    axes[1].xaxis.set_major_locator(mdates.YearLocator(4))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_partB_rolling_strategies.pdf")
    plt.close(fig)


def make_fig5_sup_wald(sw: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    ev = pd.Timestamp("2022-11-30")
    for col, lbl, clr, ls in [
        ("osap_ew_all", "OSAP All Anomalies (EW)", C_DARK, "-"),
        ("osap_ew_info", "OSAP Info-Intensive (EW)", C_GREEN, "-"),
        ("osap_ew_price", "OSAP Price/Tech (EW)", C_PURPLE, "--"),
        ("mom", "Momentum (UMD)", C_VERM, "-."),
        ("hml", "Value (HML)", C_BLUE, ":"),
    ]:
        sub = sw[sw["strategy"] == col].sort_values("date")
        ax.plot(sub["date"], sub["wald"], color=clr, ls=ls, lw=1.5, label=lbl)
    # Andrews (1993) 5% critical value for p=1 break parameter with 15% trimming is ~8.85
    ax.axhline(8.85, color=C_GRAY, ls=":", lw=1.1, label="Andrews (1993) 5% Crit. Val. (8.85)")
    ax.axvline(ev, color=C_DARK, ls="--", lw=1.3, label="ChatGPT Launch (30 Nov 2022)")
    ax.set_title("Quandt–Andrews Break-Date Wald Statistic Across Candidate Dates", loc="left")
    ax.set_ylabel("HAC Wald Statistic")
    ax.set_xlabel("Candidate Break Date")
    ax.legend(loc="upper right", ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig5_sup_wald_breaks.pdf")
    plt.close(fig)


def make_fig6_placebo_ri(ri_a: pd.DataFrame, pl_b: pd.DataFrame):
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.8))

    # Left: Part A permutation distribution for abnormal turnover
    sub_a = ri_a[ri_a["outcome"] == "abn_turnover"]
    b_act = float(sub_a["beta_actual"].iloc[0])
    p_ri_a = float((np.abs(sub_a["beta_perm"]) >= abs(b_act)).mean())
    axes[0].hist(sub_a["beta_perm"], bins=22, color="#B0C4DE", edgecolor=C_DARK, alpha=0.85)
    axes[0].axvline(b_act, color=C_VERM, lw=2.0, ls="--", label=f"Observed = {b_act:.4f}\n(RI p = {p_ri_a:.3f})")
    axes[0].set_title("(a) Part A: Randomisation Inference\n(Abnormal Log Turnover)", loc="left", fontsize=9.5)
    axes[0].set_xlabel("Placebo DiD Coefficient")
    axes[0].set_ylabel("Frequency (200 Permutations)")
    axes[0].legend(loc="upper right", fontsize=8)

    # Right: Part B candidate break dates distribution for OSAP All Anomalies
    sub_b = pl_b[pl_b["strategy"] == "osap_ew_all"]
    t_nov = float(sub_b.loc[sub_b["is_nov2022"], "tstat"].iloc[0])
    pct_b = float((sub_b["tstat"] <= t_nov).mean() * 100.0)
    axes[1].hist(sub_b["tstat"], bins=28, color="#C8E6C9", edgecolor=C_DARK, alpha=0.85)
    axes[1].axvline(t_nov, color=C_VERM, lw=2.0, ls="--", label=f"Nov 2022 t = {t_nov:.2f}\n(Pctile = {pct_b:.1f}%)")
    axes[1].set_title("(b) Part B: Candidate-Date Placebo\n(OSAP All Anomalies t-stat)", loc="left", fontsize=9.5)
    axes[1].set_xlabel("Post-Break HAC t-Statistic")
    axes[1].set_ylabel("Candidate Months")
    axes[1].legend(loc="upper left", fontsize=8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_placebo_ri_distributions.pdf")
    plt.close(fig)


def make_fig7_ai_adoption():
    """Descriptive motivating context from Progress Report (re-verified FactSet & Investing.com 2026)."""
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 3.3))

    # Panel (a): Investing.com March 2026 survey (n=938)
    cats = ["Regularly", "Occasionally", "Once/twice", "Plan to try", "No plans"]
    vals = [23.6, 27.4, 11.5, 21.0, 17.0]
    cols = [C_BLUE, C_BLUE, C_BLUE, C_GRAY, C_GRAY]
    axes[0].barh(cats[::-1], vals[::-1], color=cols[::-1], edgecolor=C_DARK, linewidth=0.6)
    for i, v in enumerate(vals[::-1]):
        axes[0].text(v + 0.6, i, f"{v:.1f}%", va="center", fontsize=8)
    axes[0].set_xlim(0, 35)
    axes[0].set_title("(a) Retail Investor AI Use\n(Investing.com, Mar 2026, n=938)", loc="left", fontsize=9)
    axes[0].set_xlabel("% of Respondents")

    # Panel (b): FactSet S&P 500 earnings calls citing AI (verified quarters)
    qtrs = ["Q1'23", "Q4'23", "Q1'24", "Q4'24", "Q2'25", "Q1'26", "Q2'26"]
    cnts = [110, 179, 212, 241, 287, 337, 331]
    axes[1].plot(qtrs, cnts, "o-", color=C_VERM, lw=1.8, markersize=5)
    for x, y in zip(qtrs, cnts):
        axes[1].text(x, y + 10, str(y), ha="center", fontsize=7.8)
    axes[1].set_ylim(50, 380)
    axes[1].set_title("(b) S&P 500 Calls Citing 'AI'\n(FactSet Earnings Insight)", loc="left", fontsize=9)
    axes[1].set_ylabel("# of S&P 500 Firms")
    axes[1].tick_params(axis="x", rotation=30)

    # Panel (c): Raw YTD return gap (FactSet)
    x = np.arange(2)
    w = 0.34
    citers = [13.3, 15.7]
    non_citers = [1.5, 8.1]
    axes[2].bar(x - w / 2, citers, width=w, color=C_BLUE, edgecolor=C_DARK, lw=0.6, label="Cited AI")
    axes[2].bar(x + w / 2, non_citers, width=w, color="#A6CEE3", edgecolor=C_DARK, lw=0.6, label="Did Not Cite AI")
    for xi, c, nc in zip(x, citers, non_citers):
        axes[2].text(xi - w / 2, c + 0.4, f"{c:.1f}%", ha="center", fontsize=8)
        axes[2].text(xi + w / 2, nc + 0.4, f"{nc:.1f}%", ha="center", fontsize=8)
    axes[2].set_xticks(x)
    axes[2].set_xticklabels(["2023 (Q2'23)", "2026 (Q2'26)"])
    axes[2].set_ylim(0, 19.5)
    axes[2].set_title("(c) Raw YTD Return Gap\n(Uncontrolled, FactSet)", loc="left", fontsize=9)
    axes[2].set_ylabel("Avg. YTD Return (%)")
    axes[2].legend(loc="upper left", fontsize=7.5)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig7_ai_adoption_context.pdf")
    plt.close(fig)


def write_tables(
    sample_info: dict,
    desc: pd.DataFrame,
    did: pd.DataFrame,
    pt: pd.DataFrame,
    es: pd.DataFrame,
    mkt_reg: pd.DataFrame,
    pb_reg: pd.DataFrame,
    pb_brk: pd.DataFrame,
    het: pd.DataFrame,
    rob: pd.DataFrame,
    pl_a: pd.DataFrame,
    sig_cls: pd.DataFrame,
):
    # Table 1: Sample construction
    t1_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Sample Construction and Exclusion Log}",
        r"\label{tab:sample_construction}",
        
        r"\begin{tabular}{lr}",
        r"\toprule",
        r"Filtering Step & Number of Firms \\",
        r"\midrule",
        f"Point-in-time S\\&P 500 constituents on 30 Nov 2022 & {sample_info['sp500_pit_raw_count']:,} \\\\",
        f"\\quad Less: secondary dual-class shares (GOOG, FOXA, NWSA) & $-${sample_info['sp500_secondary_share_class_excluded']:,} \\\\",
        f"Primary S\\&P 500 common-stock universe & {sample_info['sp500_after_dual_class']:,} \\\\",
        f"\\quad Less: missing or delisted in \\texttt{{yfinance}} & $-${sample_info['sp500_missing_yfinance']:,} \\\\",
        f"S\\&P 500 firms with daily price/volume data & {sample_info['sp500_with_yfinance_data']:,} \\\\",
        f"\\quad Less: insufficient 2019 SEC EDGAR shares or $<200$ trading days & $-${sample_info['sp500_with_yfinance_data'] - sample_info['sp500_with_2019_attention_proxy']:,} \\\\",
        f"S\\&P 500 firms with 2019 retail-attention composite & {sample_info['sp500_with_2019_attention_proxy']:,} \\\\",
        f"\\quad Treatment group: Top tercile (High Retail Attention, T3) & {sample_info['sp500_high_retail_tercile']:,} \\\\",
        f"\\quad Control group: Bottom tercile (Low Retail Attention, T1) & {sample_info['sp500_low_retail_tercile']:,} \\\\",
        f"\\quad Excluded middle tercile (T2) in baseline DiD & {sample_info['sp500_middle_tercile']:,} \\\\",
        r"\midrule",
        f"Extended S\\&P 1500 universe (PIT S\\&P 500 + current S\\&P 400/600) & {sample_info['sp1500_total_raw_count']:,} \\\\",
        f"Extended S\\&P 1500 firms with 2019 retail-attention proxy & {sample_info['sp1500_with_2019_attention_proxy']:,} \\\\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Historical S\&P 500 constituent intervals (\texttt{fja05680/sp500}), Wikipedia S\&P 400/600 tables, \texttt{yfinance}, and SEC EDGAR XBRL \texttt{companyfacts}.",
        r"\par\noindent\textit{Notes:} The primary sample locks index membership as of 30 November 2022 to prevent post-event survivorship and look-ahead bias. The extended S\&P 1500 sample supplements point-in-time S\&P 500 firms with current S\&P MidCap 400 and SmallCap 600 lists and is used strictly as a breadth robustness check.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table1_sample_construction.tex").write_text("\n".join(t1_lines))

    # Table 2: Descriptives
    t2_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Descriptive Statistics by Retail-Attention Tercile (Pre vs.\ Post Nov 2022)}",
        r"\label{tab:descriptives}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lrrrrrrrr}",
        r"\toprule",
        r" & \multicolumn{4}{c}{High Retail Attention (T3)} & \multicolumn{4}{c}{Low Retail Attention (T1)} \\",
        r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
        r" & \multicolumn{2}{c}{Pre (12m)} & \multicolumn{2}{c}{Post (12m)} & \multicolumn{2}{c}{Pre (12m)} & \multicolumn{2}{c}{Post (12m)} \\",
        r"Outcome Variable & Mean & SD & Mean & SD & Mean & SD & Mean & SD \\",
        r"\midrule",
    ]
    for v in ["realised_vol", "ivol_ff5", "abn_turnover", "synchronicity", "abn_ret_ff5m", "log_amihud", "ret_m"]:
        def get_ms(grp, per):
            r = desc[(desc["variable"] == v) & (desc["group"] == grp) & (desc["period"] == per)]
            if r.empty:
                return "---", "---"
            return f"{r['mean'].iloc[0]:.4f}", f"{r['sd'].iloc[0]:.4f}"
        hm1, hs1 = get_ms("High Retail (T3)", "Pre (Dec 2021-Nov 2022)")
        hm2, hs2 = get_ms("High Retail (T3)", "Post (Dec 2022-Nov 2023)")
        lm1, ls1 = get_ms("Low Retail (T1)", "Pre (Dec 2021-Nov 2022)")
        lm2, ls2 = get_ms("Low Retail (T1)", "Post (Dec 2022-Nov 2023)")
        t2_lines.append(f"{tex_escape(OUTCOME_LABELS.get(v, v))} & {hm1} & {hs1} & {hm2} & {hs2} & {lm1} & {ls1} & {lm2} & {ls2} \\\\")
    t2_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Authors' calculations from \texttt{yfinance}, SEC EDGAR XBRL, and Kenneth French Data Library.",
        r"\par\noindent\textit{Notes:} Sample covers the symmetric $\pm 12$-month window around 30 November 2022 (Pre: Dec 2021--Nov 2022; Post: Dec 2022--Nov 2023) for point-in-time S\&P 500 stocks in the top (T3) and bottom (T1) terciles of the 2019 retail-attention composite. All continuous outcomes are winsorised at the 1st and 99th percentiles.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table2_descriptives.tex").write_text("\n".join(t2_lines))

    # Table 3: Baseline DiD
    t3_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Baseline Difference-in-Differences Estimates (High vs.\ Low Retail Attention, $\pm 12$ Months)}",
        r"\label{tab:baseline_did}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lccccccc}",
        r"\toprule",
        r"Outcome & (1) TWFE & (2) Preferred & 95\% CI (Pref.) & (3) Firm SE & (4) +B/M Ctrl & $\hat{\beta}/\text{SD}_{\text{pre}}$ & $N$ \\",
        r"\midrule",
    ]
    for y in ["realised_vol", "ivol_ff5", "abn_turnover", "synchronicity", "abn_ret_ff5m", "log_amihud"]:
        def g(sp):
            return did[(did["outcome"] == y) & (did["spec"] == sp)].iloc[0]
        r1, r2, r3, r4 = g("twfe_nocontrols"), g("twfe_controls_twoway"), g("twfe_controls_entity"), g("twfe_controls_bm")
        if abs(r2["pre_mean"]) >= 0.05:
            pct_str = f"({r2['pct_of_pre_mean']:.1f}\\%)"
        elif y == "abn_turnover":
            pct_str = f"({(np.exp(r2['beta']) - 1.0) * 100.0:.1f}\\%)"
        else:
            pct_str = "(---)"
        t3_lines.append(
            f"{tex_escape(OUTCOME_LABELS[y])} & "
            f"{r1['beta']:.4f}{stars(r1['pvalue'])} & "
            f"{r2['beta']:.4f}{stars(r2['pvalue'])} & "
            f"[{r2['ci_lo']:.4f}, {r2['ci_hi']:.4f}] & "
            f"({r3['se']:.4f}) & "
            f"{r4['beta']:.4f}{stars(r4['pvalue'])} & "
            f"{r2['beta_in_pre_sd']:.3f} & {int(r2['n_obs']):,} \\\\"
        )
        t3_lines.append(
            f" & ({r1['se']:.4f}) & ({r2['se']:.4f}) & & [{r3['pvalue']:.3f}] & ({r4['se']:.4f}) & {pct_str} & \\\\"
        )
    t3_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Authors' panel regressions using \texttt{linearmodels} (\texttt{PanelOLS}).",
        r"\par\noindent\textit{Notes:} Each row reports the coefficient $\hat{\beta}$ on $\text{HighRetail}_i \times \text{Post}_t$ with stock and calendar-month fixed effects. Column (1) includes fixed effects only; Column (2) is the pre-specified preferred baseline adding pre-period log market cap, volatility, and 12-month momentum interacted with $\text{Post}_t$; Columns (1), (2), and (4) cluster standard errors two-way by stock and month (in parentheses). Column (3) reports stock-only clustered standard errors [and $p$-value in brackets]. Column (4) additionally interacts pre-period book-to-market with $\text{Post}_t$. $\hat{\beta}/\text{SD}_{\text{pre}}$ expresses the preferred effect in pre-period standard-deviation units (percentage of pre-period mean in parentheses below). $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.10$.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table3_baseline_did.tex").write_text("\n".join(t3_lines))

    # Table 4: Event-study & joint pre-trend tests
    t4_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Dynamic Event-Study Joint Pre-Trend and Post-Event Wald Tests}",
        r"\label{tab:event_study}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lccccccc}",
        r"\toprule",
        r"Outcome & $k=-6$ & $k=-3$ & $k=0$ (Dec 22) & $k=+6$ & Pre-Trend $\chi^2$ & Pre $p$-val & Post $\chi^2$ ($p$-val) \\",
        r"\midrule",
    ]
    for _, row in pt.iterrows():
        y = row["outcome"]
        sub_es = es[es["outcome"] == y].set_index("rel_month")
        vals = []
        for k in [-6, -3, 0, 6]:
            c = sub_es.loc[k, "coef"]
            s = sub_es.loc[k, "se"]
            p = sub_es.loc[k, "pvalue"]
            vals.append(f"{c:.4f}{stars(p)} ({s:.4f})")
        t4_lines.append(
            f"{tex_escape(OUTCOME_LABELS.get(y, y))} & " + " & ".join(vals) +
            f" & {row['pre_wald_chi2']:.2f} & {row['pre_pvalue']:.4f} & {row['post_wald_chi2']:.2f} ({row['post_pvalue']:.4f}) \\\\"
        )
    t4_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Authors' dynamic event-study regressions on the $[-18, +18]$-month window (endpoints binned at $k \le -12$ and $k \ge +12$; $k=-1$, Nov 2022, omitted).",
        r"\par\noindent\textit{Notes:} Standard errors in parentheses are clustered two-way by stock and month. Pre-Trend $\chi^2$ tests the joint null $H_0: \beta_{-12}=\dots=\beta_{-2}=0$ (11 d.f.); Post $\chi^2$ tests $H_0: \beta_{0}=\dots=\beta_{+12}=0$ (13 d.f.). $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.10$.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table4_event_study_pretrends.tex").write_text("\n".join(t4_lines))

    # Table 5: Market-level regressions
    t5_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Market-Level and Group-Gap Interrupted Time-Series Regressions (2017--2026)}",
        r"\label{tab:market_level}",
        
        r"\small",
        r"\begin{tabular}{lccccc}",
        r"\toprule",
        r" & (1) Pairwise & (2) Corr.\ Gap & (3) Return & (4) Disp.\ Gap & (5) Mean \\",
        r"Regressor & Corr.\ (All) & (High $-$ Low) & Disp.\ (All) & (High $-$ Low) & Real.\ Vol. \\",
        r"\midrule",
    ]
    full_m = mkt_reg[mkt_reg["sample"] == "full_2017_2026"]
    cols_m = ["corr_all", "corr_diff", "disp_all", "disp_diff", "vol_all"]
    params_m = [("post", "Post (Dec 2022+)"), ("trend", "Time Trend"), ("post_trend", r"Post $\times$ Rel.\ Month"), ("vixcls", "VIX Index"), ("dgs10", "10Y Treasury Yield"), ("dff", "Effective Fed Funds"), ("t10y2y", "2s10s Term Spread"), ("mkt_rf", "Market Excess Ret.")]
    for pkey, plab in params_m:
        row_c, row_s = [plab], [""]
        for y in cols_m:
            r = full_m[(full_m["outcome"] == y) & (full_m["param"] == pkey)].iloc[0]
            row_c.append(f"{r['coef']:.4f}{stars(r['pvalue'])}")
            row_s.append(f"({r['se']:.4f})")
        t5_lines.append(" & ".join(row_c) + r" \\")
        t5_lines.append(" & ".join(row_s) + r" \\")
    n_m = int(full_m["n_obs"].iloc[0])
    r2s = [f"{full_m[full_m['outcome']==y]['r2'].iloc[0]:.3f}" for y in cols_m]
    t5_lines += [
        r"\midrule",
        f"Observations (Months) & {n_m} & {n_m} & {n_m} & {n_m} & {n_m} \\\\",
        "Adjusted / $R^2$ & " + " & ".join(r2s) + r" \\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Authors' monthly time-series regressions combining S\&P 500 daily/monthly panels with FRED macro series (\texttt{VIXCLS}, \texttt{DGS10}, \texttt{DFF}, \texttt{T10Y2Y}) and Kenneth French \texttt{Mkt-RF}.",
        r"\par\noindent\textit{Notes:} Newey--West HAC standard errors with 6 lags in parentheses. $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.10$.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table5_market_level.tex").write_text("\n".join(t5_lines))

    # Table 6: Part B Strategy Decay & Structural Breaks
    t6_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Part B: Strategy Return Decay, Statistical Power, and Unknown-Break Tests (1990--2026)}",
        r"\label{tab:partB_decay}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lccccccc}",
        r"\toprule",
        r"Strategy & Pre Mean & Post Mean & Post Coef.\ & Post+Macro & 80\% MDE & sup-Wald & BP Break \\",
        r" & (\%/mo) & (\%/mo) & (\%/yr) & (\%/yr) & (\%/yr) & (Break Date) & Date \\",
        r"\midrule",
    ]
    for _, r1 in pb_reg[pb_reg["spec"] == "trend_only"].iterrows():
        s = r1["strategy"]
        r2 = pb_reg[(pb_reg["strategy"] == s) & (pb_reg["spec"] == "trend_macro")].iloc[0]
        bk = pb_brk[pb_brk["strategy"] == s].iloc[0]
        t6_lines.append(
            f"{tex_escape(r1['label'])} & "
            f"{r1['pre_mean_m']*100:.2f} & {r1['post_mean_m']*100:.2f} & "
            f"{r1['post_coef_ann_pct']:.2f}{stars(r1['pvalue'])} & "
            f"{r2['post_coef_ann_pct']:.2f}{stars(r2['pvalue'])} & "
            f"{r1['mde_80_ann_pct']:.2f} & "
            f"{bk['sup_wald']:.2f} ({bk['sup_break_ym']}) & {bk['bp_break1_ym']} \\\\"
        )
    t6_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Kenneth French Data Library (1990--2026) and Open Source Asset Pricing (Chen \& Zimmermann 2022, 1990--Dec 2025).",
        r"\par\noindent\textit{Notes:} Post Coef.\ is the annualised coefficient ($12 \times \hat{b}$) on $\text{Post}_t$ ($\ge$ Dec 2022) controlling for a linear time trend; Post+Macro adds VIX, 10Y yield, and Fed funds rate. Standard errors are Newey--West HAC (6 lags). 80\% MDE reports the minimum detectable annualised shift at 80\% power ($2.802 \times \text{SE} \times 12$). sup-Wald is the Andrews (1993) maximum Wald statistic (15\% trimming; 5\% critical value $= 8.85$); BP Break is the Bai--Perron (1998) single-break date. $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.10$.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table6_partB_decay.tex").write_text("\n".join(t6_lines))

    # Table 7: Part B Heterogeneity
    t7_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Heterogeneity Test: Information-Intensive vs.\ Price-Based Anomalies}",
        r"\label{tab:partB_heterogeneity}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccc}",
        r"\toprule",
        r"Test / Portfolio Comparison & $N$ Signals & Estimate (bps/mo) & SE (bps/mo) & $p$-value \\",
        r"\midrule",
    ]
    for _, r in het.iterrows():
        se_str = f"{r['se']:.2f}" if pd.notna(r["se"]) else "---"
        t7_lines.append(
            f"{tex_escape(r['test'])} & {int(r['n_signals'])} & {r['estimate']:.2f} & {se_str} & {r['pvalue']:.4f} \\\\"
        )
    # Append Small vs Big Momentum from pb_reg
    for s in ["small_mom", "big_mom"]:
        r = pb_reg[(pb_reg["strategy"] == s) & (pb_reg["spec"] == "trend_only")]
        if not r.empty:
            rr = r.iloc[0]
            t7_lines.append(
                f"{tex_escape(rr['label'])} (trend-adjusted Post) & --- & {rr['post_coef_m']*10000:.2f} & {rr['se_m']*10000:.2f} & {rr['pvalue']:.4f} \\\\"
            )
    t7_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Open Source Asset Pricing (212 clear/likely predictors, 1990--2025) and Kenneth French $2\times 3$ Size $\times$ Momentum portfolios.",
        r"\par\noindent\textit{Notes:} Information-intensive anomalies comprise \texttt{Accounting}, \texttt{Analyst}, \texttt{13F}, \texttt{Event}, and \texttt{Other} categories in \texttt{SignalDoc.csv}; price-based anomalies comprise \texttt{Price}, \texttt{Trading}, and \texttt{Options}. The Panel DiD includes signal fixed effects, month fixed effects, post-publication controls, and two-way clustered standard errors.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table7_partB_heterogeneity.tex").write_text("\n".join(t7_lines))

    # Table 8: Robustness & Placebos summary (4 core outcomes across specifications)
    t8_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Part A Robustness Checks, Confounder Exclusions, and Placebo Tests}",
        r"\label{tab:robustness}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{lcccc}",
        r"\toprule",
        r"Specification / Check & Realised Vol. & Abn.\ Turnover & Synchronicity & Abn.\ Return \\",
        r"\midrule",
    ]
    spec_labels = [
        ("baseline_12m", "Baseline ($\\pm 12$m, 2019 proxy)"),
        ("window_6m", "Window: $\\pm 6$ months"),
        ("window_18m", "Window: $\\pm 18$ months"),
        ("window_24m", "Window: $\\pm 24$ months"),
        ("ex_stress_periods_24m", r"Excl.\ COVID/Meme/SVB ($\pm 24$m)"),
        ("ex_svb_12m", r"Excl.\ Mar 2023 SVB ($\pm 12$m)"),
        ("ex_mag7", r"Excl.\ Magnificent 7"),
        ("ex_it_comm_services", r"Excl.\ IT \& Comm.\ Services"),
        ("sector_x_month_fe", "Sector $\\times$ Month FE"),
        ("att_2021H2_window", "2021H2 attention proxy"),
        ("comp_small_mktcap", "Proxy component: Small Cap"),
        ("comp_low_price", "Proxy component: Low Price"),
        ("comp_high_turnover", "Proxy component: High Turnover"),
        ("extended_sp1500", "Extended S\\&P 1500 sample"),
        ("weekly_52w", "Weekly frequency ($\\pm 52$w)"),
        ("milestone_100m_2023_02", "Milestone: 100M Users (Feb 2023)"),
        ("milestone_gpt4_2023_03", "Milestone: GPT-4 (Mar 2023)"),
    ]
    for sp, lbl in spec_labels:
        cells = []
        for y in ["realised_vol", "abn_turnover", "synchronicity", "abn_ret_ff5m"]:
            m = rob[(rob["spec"] == sp) & (rob["outcome"] == y)]
            if m.empty:
                cells.append("---")
            else:
                rr = m.iloc[0]
                cells.append(f"{rr['beta']:.4f}{stars(rr['pvalue'])} ({rr['se']:.4f})")
        t8_lines.append(f"{lbl} & " + " & ".join(cells) + r" \\")

    t8_lines.append(r"\midrule")
    for yr in [2017, 2018, 2019, 2021]:
        cells = []
        for y in ["realised_vol", "abn_turnover", "synchronicity", "abn_ret_ff5m"]:
            m = pl_a[(pl_a["placebo_type"] == f"Nov_{yr}") & (pl_a["outcome"] == y)]
            if m.empty:
                cells.append("---")
            else:
                rr = m.iloc[0]
                cells.append(f"{rr['beta']:.4f}{stars(rr['pvalue'])} ({rr['se']:.4f})")
        t8_lines.append(f"Placebo date: 30 Nov {yr} & " + " & ".join(cells) + r" \\")

    t8_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Authors' robustness regressions using \texttt{linearmodels} (\texttt{PanelOLS}).",
        r"\par\noindent\textit{Notes:} Two-way clustered standard errors by stock and period in parentheses. $^{***}p<0.01$, $^{**}p<0.05$, $^{*}p<0.10$.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "table8_robustness_placebos.tex").write_text("\n".join(t8_lines))

    # Appendix Table: OSAP Classification summary
    cls_sum = sig_cls.groupby(["channel", "Cat.Data"], as_index=False).agg(
        n_signals=("signalname", "count"),
        sample_signals=("signalname", lambda s: ", ".join(sorted(s)[:5])),
    )
    app_lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        r"\caption{Appendix: Classification of Open Source Asset Pricing Predictors}",
        r"\label{tab:anomaly_classification}",
        
        r"\resizebox{\textwidth}{!}{%",
        r"\begin{tabular}{llrl}",
        r"\toprule",
        r"Channel & OSAP \texttt{Cat.Data} & Count & Example Signals \\",
        r"\midrule",
    ]
    for _, r in cls_sum.iterrows():
        app_lines.append(
            f"{tex_escape(r['channel'])} & {tex_escape(r['Cat.Data'])} & {int(r['n_signals'])} & \\texttt{{{tex_escape(r['sample_signals'])}}} \\\\"
        )
    app_lines += [
        r"\bottomrule",
        r"\end{tabular}}",
        r"\par\vspace{4pt}\begin{minipage}{\textwidth}\footnotesize",
        r"\noindent\textit{Source:} Chen \& Zimmermann (2022) \texttt{SignalDoc.csv} (\texttt{1\_clear} and \texttt{2\_likely} predictors).",
        r"\par\noindent\textit{Notes:} Full signal-level list is archived in \texttt{data/processed/osap\_signal\_classification.csv}.",
        r"\end{minipage}",
        
        r"\end{table}",
    ]
    (TAB_DIR / "appendix_anomaly_classification.tex").write_text("\n".join(app_lines))


def write_numbers_tex(sample_info, desc, did, pt, mkt_reg, pb_reg, pb_brk, het, rob, pl_a, ri_a, pl_b, sig_cls):
    macros = {}

    # Sample counts
    macros["nSpRaw"] = f"{sample_info['sp500_pit_raw_count']:,}"
    macros["nSpDualExcl"] = f"{sample_info['sp500_secondary_share_class_excluded']:,}"
    macros["nSpCommon"] = f"{sample_info['sp500_after_dual_class']:,}"
    macros["nSpMissingYf"] = f"{sample_info['sp500_missing_yfinance']:,}"
    macros["nSpData"] = f"{sample_info['sp500_with_yfinance_data']:,}"
    macros["nSpAtt"] = f"{sample_info['sp500_with_2019_attention_proxy']:,}"
    macros["nHighRetail"] = f"{sample_info['sp500_high_retail_tercile']:,}"
    macros["nLowRetail"] = f"{sample_info['sp500_low_retail_tercile']:,}"
    macros["nSpExtended"] = f"{sample_info['sp1500_with_2019_attention_proxy']:,}"

    # Preferred baseline DiD macros
    name_map = {
        "realised_vol": "Vol",
        "ivol_ff5": "Ivol",
        "abn_turnover": "Turnover",
        "synchronicity": "Sync",
        "abn_ret_ff5m": "AbnRet",
        "log_amihud": "Amihud",
    }
    for y, tag in name_map.items():
        r = did[(did["outcome"] == y) & (did["spec"] == "twfe_controls_twoway")].iloc[0]
        macros[f"did{tag}"] = f"{r['beta']:.4f}"
        macros[f"did{tag}Se"] = f"{r['se']:.4f}"
        macros[f"did{tag}P"] = f"{r['pvalue']:.3f}"
        macros[f"did{tag}Sd"] = f"{r['beta_in_pre_sd']:.3f}"
        macros[f"did{tag}Pct"] = f"{r['pct_of_pre_mean']:.1f}"
        macros[f"did{tag}CiLo"] = f"{r['ci_lo']:.4f}"
        macros[f"did{tag}CiHi"] = f"{r['ci_hi']:.4f}"
        macros[f"did{tag}N"] = f"{int(r['n_obs']):,}"

        p_row = pt[pt["outcome"] == y].iloc[0]
        macros[f"preP{tag}"] = f"{p_row['pre_pvalue']:.3f}"
        macros[f"postP{tag}"] = f"{p_row['post_pvalue']:.3f}"

    # RI p-values Part A
    for y, tag in [("abn_turnover", "Turnover"), ("realised_vol", "Vol"), ("synchronicity", "Sync"), ("abn_ret_ff5m", "AbnRet")]:
        sub = ri_a[ri_a["outcome"] == y]
        b_act = float(sub["beta_actual"].iloc[0])
        p_ri = float((np.abs(sub["beta_perm"]) >= abs(b_act)).mean())
        macros[f"riP{tag}"] = f"{p_ri:.3f}"

    # Market-level ITS macros
    fm = mkt_reg[mkt_reg["sample"] == "full_2017_2026"]
    for y, tag in [("corr_all", "MktCorr"), ("corr_diff", "CorrGap"), ("disp_all", "MktDisp"), ("disp_diff", "DispGap")]:
        r = fm[(fm["outcome"] == y) & (fm["param"] == "post")].iloc[0]
        macros[f"its{tag}Post"] = f"{r['coef']:.4f}"
        macros[f"its{tag}P"] = f"{r['pvalue']:.3f}"
    macros["nMktMonths"] = f"{int(fm['n_obs'].iloc[0])}"

    # Part B macros
    for strat, tag in [
        ("hml", "Hml"), ("mom", "Mom"), ("rmw", "Rmw"), ("cma", "Cma"), ("smb", "Smb"),
        ("osap_ew_all", "OsapAll"), ("osap_ew_info", "OsapInfo"), ("osap_ew_price", "OsapPrice"),
        ("small_mom", "SmallMom"), ("big_mom", "BigMom"),
    ]:
        r = pb_reg[(pb_reg["strategy"] == strat) & (pb_reg["spec"] == "trend_only")]
        if not r.empty:
            rr = r.iloc[0]
            macros[f"pb{tag}Ann"] = f"{rr['post_coef_ann_pct']:.2f}"
            macros[f"pb{tag}P"] = f"{rr['pvalue']:.3f}"
            macros[f"pb{tag}Mde"] = f"{rr['mde_80_ann_pct']:.2f}"
        bk = pb_brk[pb_brk["strategy"] == strat]
        if not bk.empty:
            bb = bk.iloc[0]
            macros[f"pb{tag}SupW"] = f"{bb['sup_wald']:.2f}"
            macros[f"pb{tag}BreakYm"] = f"{bb['sup_break_ym']}"
            macros[f"pb{tag}NovPct"] = f"{bb['nov2022_wald_pct']:.1f}"

    macros["nOsapSignals"] = f"{len(sig_cls)}"
    macros["nOsapInfo"] = f"{int((sig_cls['channel']=='Information').sum())}"
    macros["nOsapPrice"] = f"{int((sig_cls['channel']=='Price').sum())}"

    het_panel = het[het["test"].str.contains("Panel DiD")].iloc[0]
    macros["hetPanelBps"] = f"{het_panel['estimate']:.2f}"
    macros["hetPanelP"] = f"{het_panel['pvalue']:.3f}"
    het_info = het[het["test"].str.contains("Info anomalies mean")].iloc[0]
    het_price = het[het["test"].str.contains("Price anomalies mean")].iloc[0]
    het_welch = het[het["test"].str.contains("Welch diff")].iloc[0]
    macros["hetInfoMeanBps"] = f"{het_info['estimate']:.2f}"
    macros["hetInfoMeanP"] = f"{het_info['pvalue']:.3f}"
    macros["hetPriceMeanBps"] = f"{het_price['estimate']:.2f}"
    macros["hetPriceMeanP"] = f"{het_price['pvalue']:.3f}"
    macros["hetWelchBps"] = f"{het_welch['estimate']:.2f}"
    macros["hetWelchP"] = f"{het_welch['pvalue']:.3f}"

    # Part B macro-adjusted OSAP specs
    for strat, tag in [("osap_ew_all", "OsapAllMacro"), ("osap_ew_info", "OsapInfoMacro"), ("osap_ew_price", "OsapPriceMacro")]:
        rm = pb_reg[(pb_reg["strategy"] == strat) & (pb_reg["spec"] == "trend_macro")].iloc[0]
        macros[f"pb{tag}Ann"] = f"{rm['post_coef_ann_pct']:.2f}"
        macros[f"pb{tag}P"] = f"{rm['pvalue']:.3f}"

    # Key Part A robustness & placebo macros
    def add_rob_macro(spec_name, outcome_name, tag):
        r = rob[(rob["spec"] == spec_name) & (rob["outcome"] == outcome_name)].iloc[0]
        macros[f"{tag}"] = f"{r['beta']:.4f}"
        macros[f"{tag}Se"] = f"{r['se']:.4f}"
        macros[f"{tag}P"] = f"{r['pvalue']:.3f}"

    add_rob_macro("ex_mag7", "abn_turnover", "robExMagSevenTurn")
    add_rob_macro("ex_it_comm_services", "abn_ret_ff5m", "robExItAbnRet")
    add_rob_macro("extended_sp1500", "abn_ret_ff5m", "robSpFifteenAbnRet")
    add_rob_macro("sector_x_month_fe", "abn_turnover", "robSecFeTurn")
    add_rob_macro("window_24m", "abn_turnover", "robWinTwentyFourTurn")
    p21 = pl_a[(pl_a["placebo_type"] == "Nov_2021") & (pl_a["outcome"] == "abn_turnover")].iloc[0]
    macros["plNovTwentyOneTurn"] = f"{p21['beta']:.4f}"
    macros["plNovTwentyOneTurnP"] = f"{p21['pvalue']:.3f}"

    # Raw pre/post means for OSAP All
    osap_r = pb_reg[(pb_reg["strategy"] == "osap_ew_all") & (pb_reg["spec"] == "trend_only")].iloc[0]
    macros["osapPreMeanPct"] = f"{osap_r['pre_mean_m']*100:.2f}"
    macros["osapPostMeanPct"] = f"{osap_r['post_mean_m']*100:.2f}"

    # Descriptive Table 2 & Col 1 TWFE & Weekly macros
    def get_desc(grp, per, var):
        return float(desc[(desc["group"] == grp) & (desc["period"] == per) & (desc["variable"] == var)]["mean"].iloc[0])

    macros["descVolPreHigh"] = f"{get_desc('High Retail (T3)', 'Pre (Dec 2021-Nov 2022)', 'realised_vol'):.4f}"
    macros["descVolPreLow"] = f"{get_desc('Low Retail (T1)', 'Pre (Dec 2021-Nov 2022)', 'realised_vol'):.4f}"
    macros["descVolPostHigh"] = f"{get_desc('High Retail (T3)', 'Post (Dec 2022-Nov 2023)', 'realised_vol'):.4f}"
    macros["descVolPostLow"] = f"{get_desc('Low Retail (T1)', 'Post (Dec 2022-Nov 2023)', 'realised_vol'):.4f}"
    macros["descIvolPreHigh"] = f"{get_desc('High Retail (T3)', 'Pre (Dec 2021-Nov 2022)', 'ivol_ff5'):.4f}"
    macros["descIvolPreLow"] = f"{get_desc('Low Retail (T1)', 'Pre (Dec 2021-Nov 2022)', 'ivol_ff5'):.4f}"
    macros["descAbnRetPreHigh"] = f"{get_desc('High Retail (T3)', 'Pre (Dec 2021-Nov 2022)', 'abn_ret_ff5m'):.4f}"
    macros["descAbnRetPreLow"] = f"{get_desc('Low Retail (T1)', 'Pre (Dec 2021-Nov 2022)', 'abn_ret_ff5m'):.4f}"

    r_col1 = did[(did["outcome"] == "realised_vol") & (did["spec"] == "twfe_nocontrols")].iloc[0]
    macros["didVolColOne"] = f"{r_col1['beta']:.4f}"
    macros["didVolColOneP"] = f"{r_col1['pvalue']:.3f}"
    r_turn = did[(did["outcome"] == "abn_turnover") & (did["spec"] == "twfe_controls_twoway")].iloc[0]
    macros["turnRelPct"] = f"{(np.exp(r_turn['beta']) - 1.0) * 100.0:.1f}"
    r_abn = did[(did["outcome"] == "abn_ret_ff5m") & (did["spec"] == "twfe_controls_twoway")].iloc[0]
    macros["abnRetPctMo"] = f"{r_abn['beta'] * 100.0:.2f}"
    pt_turn = pt[pt["outcome"] == "abn_turnover"].iloc[0]
    macros["preWaldTurn"] = f"{pt_turn['pre_wald_chi2']:.2f}"
    macros["nFirmClusters"] = f"{int(pt_turn['n_firms'])}"
    add_rob_macro("weekly_52w", "realised_vol", "robWeeklyVol")
    add_rob_macro("comp_small_mktcap", "abn_turnover", "compSmallTurn")

    lines = ["% Auto-generated by src/11_tables_figures.py — DO NOT EDIT BY HAND"]
    for k, v in sorted(macros.items()):
        lines.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    (OUT_DIR / "numbers.tex").write_text("\n".join(lines) + "\n")


def main():
    logger = get_logger("11_tables_figures")
    sample_info = json.loads((PROC_DIR / "sample_construction.json").read_text())
    pm = pd.read_parquet(PROC_DIR / "panel_monthly.parquet")
    att = pd.read_parquet(PROC_DIR / "retail_attention.parquet")
    mkt = pd.read_parquet(PROC_DIR / "market_level_monthly.parquet")
    desc = pd.read_csv(PROC_DIR / "partA_descriptives.csv")
    did = pd.read_csv(PROC_DIR / "partA_did_results.csv")
    es = pd.read_csv(PROC_DIR / "partA_event_study_coefs.csv")
    pt = pd.read_csv(PROC_DIR / "partA_pretrend_tests.csv")
    mkt_reg = pd.read_csv(PROC_DIR / "partA_market_regressions.csv")
    pb_reg = pd.read_csv(PROC_DIR / "partB_decay_regressions.csv")
    pb_brk = pd.read_csv(PROC_DIR / "partB_structural_breaks.csv")
    sw = pd.read_parquet(PROC_DIR / "partB_supwald_curves.parquet")
    roll = pd.read_parquet(PROC_DIR / "partB_rolling_stats.parquet")
    kf = pd.read_parquet(PROC_DIR / "partB_strategy_returns.parquet")
    het = pd.read_csv(PROC_DIR / "partB_heterogeneity_summary.csv")
    rob = pd.read_csv(PROC_DIR / "partA_robustness_summary.csv")
    pl_a = pd.read_csv(PROC_DIR / "partA_placebo_dates.csv")
    ri_a = pd.read_parquet(PROC_DIR / "partA_ri_permutations.parquet")
    pl_b = pd.read_csv(PROC_DIR / "partB_placebo_dates.csv")
    sig_cls = pd.read_csv(PROC_DIR / "osap_signal_classification.csv")

    make_fig0_conceptual()
    make_fig1_market_dynamics(mkt)
    make_fig2_event_study(es, pt)
    make_fig3_raw_trends(pm, att, mkt)
    make_fig4_partB_rolling(roll, kf)
    make_fig5_sup_wald(sw)
    make_fig6_placebo_ri(ri_a, pl_b)
    make_fig7_ai_adoption()

    write_tables(sample_info, desc, did, pt, es, mkt_reg, pb_reg, pb_brk, het, rob, pl_a, sig_cls)
    write_numbers_tex(sample_info, desc, did, pt, mkt_reg, pb_reg, pb_brk, het, rob, pl_a, ri_a, pl_b, sig_cls)
    logger.info("Generated all vector PDF figures, LaTeX tables, and output/numbers.tex.")


if __name__ == "__main__":
    main()
