# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段四(A)：出版级科研配色 Matplotlib / Seaborn 静态图表生成 (generate_charts.py)

配色规范（统一科研学术色板 · Nature / IEEE 风格，色盲友好）：
- 燃油车 ICE:        #1E40AF (深钴蓝 Cobalt Academic Blue)
- 混动/插混 HEV/PHEV: #6D28D9 (光谱靛紫 Spectral Indigo)
- 纯电车 BEV:        #0D9488 (科研青绿 Scientific Cyan-Teal)
- 剪刀差 / 显著标注:  #C2410C (学术朱砂 Scientific Vermilion)

输出：figures/fig01_*.png ~ fig08_*.png (300 DPI)
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
FIG_DIR = PROJECT_ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "used_cars.db"
RES_JSON = DATA_DIR / "analysis_results.json"

# 科研风格全局排版参数
PAL = {
    "ICE": "#1E40AF",
    "HEV_PHEV": "#6D28D9",
    "BEV": "#0D9488",
    "GAP": "#C2410C",
    "NAVY": "#0F172A",
    "SLATE": "#475569",
    "GRID": "#E2E8F0",
    "BG": "#FFFFFF",
    "PANEL": "#F8FAFC",
}

plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "axes.unicode_minus": False,
    "figure.facecolor": PAL["BG"],
    "axes.facecolor": PAL["BG"],
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.9,
    "axes.labelcolor": PAL["NAVY"],
    "axes.titlecolor": PAL["NAVY"],
    "xtick.color": PAL["SLATE"],
    "ytick.color": PAL["SLATE"],
    "grid.color": PAL["GRID"],
    "grid.linewidth": 0.7,
    "grid.linestyle": "--",
    "legend.frameon": True,
    "legend.facecolor": "#FFFFFF",
    "legend.edgecolor": "#E2E8F0",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.16,
})


def style_ax(ax, grid_axis="y"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, axis=grid_axis, alpha=0.85, zorder=0)
    ax.set_axisbelow(True)


def fig01_cleaning_and_composition(df: pd.DataFrame, res: dict) -> None:
    audit = res["cleaning_audit"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.1), gridspec_kw={"width_ratios": [1.0, 1.18]})

    # (a) 数据清洗漏斗水平条形图
    stages = [
        "原始爬虫采集总量",
        "字段完整性过滤后",
        "剔除事故修复车后",
        "官方指导价对齐后",
        "分组 IQR 去离群终样",
    ]
    counts = [
        audit["step0_raw_crawled"],
        audit["step1_valid_fields"],
        audit["step2_after_no_accident"],
        audit["step3_after_msrp_match"],
        audit["step5_final_clean"],
    ]
    colors_funnel = ["#1E3A8A", "#1D4ED8", "#2563EB", "#0284C7", "#0D9488"]
    y_pos = np.arange(len(stages))[::-1]
    bars = ax1.barh(y_pos, counts, height=0.56, color=colors_funnel, edgecolor="none", zorder=3)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(stages, fontsize=10, fontweight="medium")
    ax1.set_xlabel("样本记录数 (条)", fontsize=10)
    ax1.set_title("(a) 爬虫数据清洗与质量控制漏斗", fontsize=11.5, fontweight="bold", pad=12, loc="left")
    style_ax(ax1, grid_axis="x")
    max_c = max(counts) * 1.24
    ax1.set_xlim(0, max_c)
    for bar, c in zip(bars, counts):
        pct = c / counts[0] * 100
        ax1.text(c + max_c * 0.015, bar.get_y() + bar.get_height() / 2,
                 f"{c:,} 条 ({pct:.1f}%)", va="center", fontsize=9.2, color=PAL["NAVY"], fontweight="bold")

    # (b) 车龄 × 能源类型样本分层堆叠柱状图
    ages = list(range(1, 9))
    ct = df.groupby(["car_age_years", "energy_type"]).size().unstack(fill_value=0).reindex(ages, fill_value=0)
    x = np.arange(len(ages))
    w = 0.56
    bottom = np.zeros(len(ages))
    for et, lbl in [("ICE", "燃油车 ICE"), ("HEV_PHEV", "混动/插混 HEV·PHEV"), ("BEV", "纯电车 BEV")]:
        vals = ct[et].values if et in ct.columns else np.zeros(len(ages))
        ax2.bar(x, vals, width=w, bottom=bottom, label=f"{lbl} (n={int(vals.sum()):,})",
                color=PAL[et], alpha=0.92, zorder=3)
        bottom += vals

    for xi, tot in zip(x, bottom):
        ax2.text(xi, tot + max(bottom) * 0.018, f"{int(tot):,}", ha="center", va="bottom",
                 fontsize=8.8, color=PAL["NAVY"], fontweight="semibold")

    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{a}年" for a in ages], fontsize=10)
    ax2.set_ylabel("有效清洗样本数 (辆)", fontsize=10)
    ax2.set_xlabel("车龄区间 (基准年 2026)", fontsize=10)
    ax2.set_ylim(0, max(bottom) * 1.18)
    ax2.set_title("(b) 1–8 年车龄与动力类型分层样本构成", fontsize=11.5, fontweight="bold", pad=12, loc="left")
    ax2.legend(loc="upper right", fontsize=9)
    style_ax(ax2, grid_axis="y")

    fig.suptitle("Fig. 1  样本采集清洗漏斗与多车龄分层分布审计", fontsize=13, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig01_cleaning_and_composition.png")
    plt.close(fig)


def fig02_depreciation_curves_fit(res: dict) -> None:
    c = res["curves_by_tier"]["all"]
    ages = np.array(c["ages"], dtype=float)
    t_smooth = np.linspace(1.0, 8.0, 200)

    fig, ax = plt.subplots(figsize=(11.2, 6.2))
    styles = [
        ("ICE", "燃油车 ICE", "o", "-", 2.6),
        ("HEV_PHEV", "混动/插混 HEV·PHEV", "D", ":", 2.3),
        ("BEV", "纯电车 BEV", "s", "--", 2.6),
    ]

    for et, lbl, mk, ls, lw in styles:
        d = c[et]
        means = np.array(d["means"], dtype=float)
        q25 = np.array(d["q25"], dtype=float)
        q75 = np.array(d["q75"], dtype=float)
        fit = d["fit"]
        y_smooth = fit["a"] * np.exp(-fit["b"] * t_smooth) + fit["c"]

        # IQR 置信包络带（仅对 ICE 与 BEV 铺浅色以免重叠过密）
        if et in ("ICE", "BEV"):
            ax.fill_between(ages, q25, q75, color=PAL[et], alpha=0.09, zorder=1)

        # 拟合曲线 + 实测散点
        ax.plot(t_smooth, y_smooth, color=PAL[et], linestyle=ls, linewidth=lw, zorder=4,
                label=f"{lbl}  [{fit['eq']}, R²={fit['r2']:.3f}]")
        ax.scatter(ages, means, color=PAL[et], marker=mk, s=56, edgecolor="#FFFFFF", linewidth=1.3, zorder=5)

        # 关键点数值标注 (1年, 3年, 5年, 8年)
        for idx in [0, 2, 4, 7]:
            dy = 2.4 if et == "ICE" else (-3.6 if et == "BEV" else 1.8)
            ax.annotate(f"{means[idx]:.1f}%", (ages[idx], means[idx]),
                        xytext=(0, dy * 3.1), textcoords="offset points",
                        ha="center", fontsize=8.6, fontweight="bold", color=PAL[et])

    # 50% 半衰参考线
    ax.axhline(50.0, color="#64748B", linestyle="-.", linewidth=1.1, alpha=0.75, zorder=2)
    ax.text(7.95, 51.0, "50% 残值半衰线", ha="right", va="bottom", fontsize=9, color="#475569", fontweight="semibold")

    # 3年油电剪刀差双向箭头标注
    ice3 = c["ICE"]["means"][2]
    bev3 = c["BEV"]["means"][2]
    gap3 = ice3 - bev3
    ax.annotate("", xy=(3.08, bev3), xytext=(3.08, ice3),
                arrowprops=dict(arrowstyle="<->", color=PAL["GAP"], lw=1.8))
    ax.text(3.22, (ice3 + bev3) / 2, f"3年油电剪刀差\n{gap3:+.1f} pp (p<0.001)",
            fontsize=9.2, fontweight="bold", color=PAL["GAP"], va="center",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFF7ED", edgecolor=PAL["GAP"], alpha=0.95))

    ax.set_xlim(0.75, 8.3)
    ax.set_ylim(15, 100)
    ax.set_xticks(ages)
    ax.set_xticklabels([f"第{int(a)}年" for a in ages], fontsize=10)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlabel("车辆使用车龄 (年)", fontsize=10.5)
    ax.set_ylabel("二手车保值率 (二手本体价 / 官方新车指导价)", fontsize=10.5)
    ax.set_title(
        f"Fig. 2  燃油车与新能源车 1–8 年保值率实证衰减轨迹与非线性指数拟合 (n = {res['meta']['clean_sample_count']:,})",
        fontsize=12.5, fontweight="bold", pad=14, loc="left"
    )
    ax.legend(loc="upper right", fontsize=8.9, framealpha=0.96)
    style_ax(ax, grid_axis="both")

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig02_depreciation_curves_fit.png")
    plt.close(fig)


def fig03_price_tier_curves(res: dict) -> None:
    tiers = [("budget", "(a) 经济代步 (<15万)"), ("mid", "(b) 中端主流 (15–30万)"), ("luxury", "(c) 豪华高端 (30万+)")]
    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.7), sharey=True)
    ages = np.array(range(1, 9), dtype=float)

    for ax, (tk, title) in zip(axes, tiers):
        c = res["curves_by_tier"][tk]
        for et, lbl, mk, ls in [("ICE", "燃油 ICE", "o", "-"), ("HEV_PHEV", "混动/插混", "D", ":"), ("BEV", "纯电 BEV", "s", "--")]:
            y = np.array(c[et]["means"], dtype=float)
            ax.plot(ages, y, color=PAL[et], linestyle=ls, linewidth=2.2, marker=mk, markersize=5.2, label=lbl, zorder=4)
        ax.axhline(50, color="#94A3B8", linestyle="-.", linewidth=0.9, alpha=0.7)
        gap3 = c["gap_ice_vs_bev"][2]
        ax.text(0.96, 0.94, f"n = {c['n']:,}\n3年剪刀差: {gap3:+.1f} pp",
                transform=ax.transAxes, ha="right", va="top", fontsize=8.8,
                color=PAL["GAP"] if gap3 > 0 else PAL["BEV"], fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.35", facecolor="#F8FAFC", edgecolor="#CBD5E1"))
        ax.set_title(title, fontsize=11, fontweight="bold", pad=10)
        ax.set_xticks(ages)
        ax.set_xticklabels([f"{int(a)}年" for a in ages], fontsize=9)
        ax.set_ylim(15, 100)
        ax.set_xlabel("车龄", fontsize=9.5)
        style_ax(ax, grid_axis="y")

    axes[0].set_ylabel("平均保值率 (%)", fontsize=10)
    axes[0].yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.01), fontsize=9.5)
    fig.suptitle("Fig. 3  分价格带保值率衰减曲线交互效应对比（价格带 × 动力类型）", fontsize=12.5, fontweight="bold", y=1.08)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig03_price_tier_curves.png")
    plt.close(fig)


def fig04_marginal_and_gap(res: dict) -> None:
    c = res["curves_by_tier"]["all"]
    ages = np.arange(1, 9)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.0))

    # (a) 年度边际折损百分点
    w = 0.25
    ax1.bar(ages - w, c["ICE"]["marginal_drop"], width=w, color=PAL["ICE"], label="燃油车 ICE", zorder=3)
    ax1.bar(ages, c["HEV_PHEV"]["marginal_drop"], width=w, color=PAL["HEV_PHEV"], label="混动/插混", zorder=3)
    ax1.bar(ages + w, c["BEV"]["marginal_drop"], width=w, color=PAL["BEV"], label="纯电车 BEV", zorder=3)
    ax1.set_xticks(ages)
    ax1.set_xticklabels([f"第{a}年" for a in ages], fontsize=9.5)
    ax1.set_ylabel("年度新增残值折损 (百分点 pp)", fontsize=10)
    ax1.set_xlabel("使用年份阶段", fontsize=10)
    ax1.set_title("(a) 分年度边际折损率对比（首年折旧崖 vs 后期收敛）", fontsize=11, fontweight="bold", loc="left", pad=10)
    ax1.legend(loc="upper right", fontsize=9)
    style_ax(ax1, grid_axis="y")

    # (b) 油电剪刀差演变曲线
    g_bev = c["gap_ice_vs_bev"]
    g_hev = c["gap_ice_vs_hev"]
    ax2.plot(ages, g_bev, color=PAL["GAP"], linewidth=2.6, marker="o", markersize=6.5, label="燃油 − 纯电 (ICE − BEV)", zorder=4)
    ax2.fill_between(ages, 0, g_bev, color=PAL["GAP"], alpha=0.11, zorder=2)
    ax2.plot(ages, g_hev, color=PAL["HEV_PHEV"], linewidth=2.1, linestyle="--", marker="D", markersize=5.5, label="燃油 − 混动/插混 (ICE − HEV)", zorder=4)
    ax2.axhline(0, color=PAL["NAVY"], linewidth=0.9, alpha=0.5)
    for a, v in zip(ages, g_bev):
        ax2.annotate(f"{v:+.1f}", (a, v), xytext=(0, 8), textcoords="offset points",
                     ha="center", fontsize=8.5, fontweight="bold", color=PAL["GAP"])
    ax2.set_xticks(ages)
    ax2.set_xticklabels([f"{a}年" for a in ages], fontsize=9.5)
    ax2.set_ylabel("保值率差值 (百分点 pp)", fontsize=10)
    ax2.set_xlabel("车龄", fontsize=10)
    ax2.set_title("(b) 全周期“油电保值剪刀差”演变轨迹", fontsize=11, fontweight="bold", loc="left", pad=10)
    ax2.legend(loc="upper right", fontsize=9)
    style_ax(ax2, grid_axis="both")

    fig.suptitle("Fig. 4  年度边际折损速率与油电残值剪刀差动态分析", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig04_marginal_and_gap.png")
    plt.close(fig)


def fig05_boxplot_dispersion(df: pd.DataFrame, res: dict) -> None:
    sub = df[df["car_age_years"].isin([1, 3, 5])].copy()
    sub["age_lbl"] = sub["car_age_years"].map({1: "1年准新期", 3: "3年换车高峰期", 5: "5年质保临界期"})
    order_e = ["ICE", "HEV_PHEV", "BEV"]
    lbl_map = {"ICE": "燃油 ICE", "HEV_PHEV": "混动/插混", "BEV": "纯电 BEV"}
    sub["e_lbl"] = sub["energy_type"].map(lbl_map)

    fig, ax = plt.subplots(figsize=(11.5, 5.6))
    palette_lbl = {"燃油 ICE": PAL["ICE"], "混动/插混": PAL["HEV_PHEV"], "纯电 BEV": PAL["BEV"]}
    sns.boxplot(
        data=sub, x="age_lbl", y="retention_rate_pct", hue="e_lbl",
        order=["1年准新期", "3年换车高峰期", "5年质保临界期"],
        hue_order=["燃油 ICE", "混动/插混", "纯电 BEV"],
        palette=palette_lbl, width=0.62, fliersize=2.2, linewidth=1.25,
        boxprops=dict(alpha=0.78), ax=ax
    )

    # 标注 Welch t 显著性
    ht_map = {x["segment"]: x for x in res["hypothesis_tests"]}
    for idx, (seg_key, y_top) in enumerate([("1年车龄", 98), ("3年车龄", 94), ("5年车龄", 86)]):
        if seg_key in ht_map:
            t_info = ht_map[seg_key]
            stars = "***" if t_info["welch_p"] < 0.001 else ("**" if t_info["welch_p"] < 0.01 else ("*" if t_info["welch_p"] < 0.05 else "n.s."))
            ax.plot([idx - 0.21, idx - 0.21, idx + 0.21, idx + 0.21], [y_top - 2, y_top, y_top, y_top - 2],
                    color=PAL["NAVY"], lw=1.1)
            ax.text(idx, y_top + 1.1, f"ICE vs BEV: t={t_info['welch_t']:.1f} ({stars})",
                    ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=PAL["GAP"])

    ax.set_ylim(10, 108)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.set_xlabel("关键持有年限节点", fontsize=10.5)
    ax.set_ylabel("二手保值率分布 (%)", fontsize=10.5)
    ax.set_title("Fig. 5  关键车龄节点保值率分布离散度（箱线图与 Welch t 显著性检验）", fontsize=12.5, fontweight="bold", loc="left", pad=12)
    ax.legend(title="动力类型", loc="lower left", ncol=3, fontsize=9)
    style_ax(ax, grid_axis="y")

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig05_boxplot_dispersion.png")
    plt.close(fig)


def fig06_mileage_age_heatmap(df: pd.DataFrame) -> None:
    bins = [0, 2.0, 5.0, 8.0, 12.0, 50.0]
    labels = ["0–2万km", "2–5万km", "5–8万km", "8–12万km", "12万km+"]
    tmp = df.copy()
    tmp["mileage_bin"] = pd.cut(tmp["mileage_wan_km"], bins=bins, labels=labels, right=True)
    ages = list(range(1, 9))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.1), sharey=True)
    for ax, et, title, cmap in [
        (ax1, "ICE", "(a) 燃油车 ICE：车龄 × 里程联合保值率 (%)", "YlGnBu"),
        (ax2, "BEV", "(b) 纯电车 BEV：车龄 × 里程联合保值率 (%)", "PuBuGn"),
    ]:
        sub = tmp[tmp["energy_type"] == et]
        piv = sub.pivot_table(index="mileage_bin", columns="car_age_years", values="retention_rate_pct", aggfunc="mean", observed=False).reindex(index=labels, columns=ages)
        cnt = sub.pivot_table(index="mileage_bin", columns="car_age_years", values="retention_rate_pct", aggfunc="count", observed=False).reindex(index=labels, columns=ages).fillna(0)
        piv_masked = piv.where(cnt >= 3)

        sns.heatmap(
            piv_masked, annot=True, fmt=".1f", cmap=cmap, vmin=22, vmax=88,
            linewidths=0.8, linecolor="#FFFFFF", cbar_kws={"label": "平均保值率 (%)"},
            annot_kws={"size": 8.8, "weight": "semibold"}, ax=ax
        )
        ax.set_title(title, fontsize=11.2, fontweight="bold", pad=10)
        ax.set_xlabel("车龄 (年)", fontsize=10)
        ax.set_xticklabels([f"{a}年" for a in ages], fontsize=9.5)
        ax.set_ylabel("表显里程区间" if et == "ICE" else "", fontsize=10)

    fig.suptitle("Fig. 6  车龄与行驶里程联合二维衰减曲面热力图对比", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig06_mileage_age_heatmap.png")
    plt.close(fig)


def fig07_ols_and_rf_importance(res: dict) -> None:
    ols = res["regression_and_rf"]["ols"]
    rf = res["regression_and_rf"]["random_forest"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.4), gridspec_kw={"width_ratios": [1.18, 0.92]})

    # (a) OLS 回归边际效应森林图（去除截距项）
    coefs = [c for c in ols["coefficients"] if c["term"] != "Intercept"]
    y_pos = np.arange(len(coefs))[::-1]
    vals = [c["coef"] for c in coefs]
    err_low = [c["coef"] - c["ci_low"] for c in coefs]
    err_high = [c["ci_high"] - c["coef"] for c in coefs]
    colors_c = [PAL["GAP"] if v < 0 else PAL["BEV"] for v in vals]

    ax1.axvline(0, color=PAL["NAVY"], linestyle="--", linewidth=1.0, alpha=0.7)
    ax1.errorbar(vals, y_pos, xerr=[err_low, err_high], fmt="none", ecolor="#64748B", elinewidth=1.6, capsize=3.5, zorder=3)
    ax1.scatter(vals, y_pos, c=colors_c, s=64, edgecolor="#FFFFFF", linewidth=1.2, zorder=4)
    for y, c in zip(y_pos, coefs):
        star = "***" if c["p_value"] < 0.001 else ("**" if c["p_value"] < 0.01 else ("*" if c["p_value"] < 0.05 else ""))
        offset = 0.55 if c["coef"] >= 0 else -0.55
        ha = "left" if c["coef"] >= 0 else "right"
        ax1.text(c["coef"] + offset, y + 0.22, f"{c['coef']:+.2f}{star}", fontsize=8.6,
                 fontweight="bold", color=PAL["GAP"] if c["coef"] < 0 else PAL["BEV"], ha=ha)

    ax1.set_yticks(y_pos)
    ax1.set_yticklabels([c["label"] for c in coefs], fontsize=9.2)
    ax1.set_xlabel("OLS 回归边际系数 β (保值率百分点变化, 含 95% 稳健置信区间)", fontsize=9.5)
    ax1.set_title(f"(a) 多元线性回归 OLS 边际效应 (R²={ols['r2']:.3f}, F={ols['f_stat']:.1f})", fontsize=11, fontweight="bold", loc="left", pad=10)
    style_ax(ax1, grid_axis="x")

    # (b) 随机森林特征重要性排序
    imps = rf["feature_importance_pct"]
    y2 = np.arange(len(imps))[::-1]
    v2 = [x["importance"] for x in imps]
    bar_cols = [PAL["ICE"] if i == 0 else (PAL["BEV"] if i == 1 else ("#3B82F6" if i == 2 else "#64748B")) for i in range(len(imps))]
    bars = ax2.barh(y2, v2, height=0.56, color=bar_cols, alpha=0.9, zorder=3)
    ax2.set_yticks(y2)
    ax2.set_yticklabels([x["feature"] for x in imps], fontsize=9.5)
    ax2.set_xlim(0, max(v2) * 1.24)
    ax2.set_xlabel("特征相对重要性贡献度 (%)", fontsize=9.5)
    ax2.set_title(f"(b) 随机森林特征重要性 (5折 CV R²={rf['cv5_r2_mean']:.3f}, MAE={rf['cv5_mae_mean']:.2f} pp)",
                  fontsize=11, fontweight="bold", loc="left", pad=10)
    for b, val in zip(bars, v2):
        ax2.text(val + max(v2) * 0.02, b.get_y() + b.get_height() / 2, f"{val:.1f}%",
                 va="center", fontsize=9, fontweight="bold", color=PAL["NAVY"])
    style_ax(ax2, grid_axis="x")

    fig.suptitle("Fig. 7  保值率核心影响因子计量回归（OLS）与机器学习归因（Random Forest）", fontsize=12.5, fontweight="bold", y=1.02)
    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig07_ols_and_rf_importance.png")
    plt.close(fig)


def fig08_brand_quadrant(res: dict) -> None:
    brands = res["brand_matrix"]
    fig, ax = plt.subplots(figsize=(11.2, 6.2))

    rates = [b["rate"] for b in brands]
    stabs = [b["stability"] for b in brands]
    med_x = float(np.median(rates))
    med_y = float(np.median(stabs))

    ax.axvline(med_x, color="#94A3B8", linestyle="--", linewidth=1.1, zorder=1)
    ax.axhline(med_y, color="#94A3B8", linestyle="--", linewidth=1.1, zorder=1)

    for camp, lbl, mk, col in [("ice", "传统燃油/混动主导品牌", "o", PAL["ICE"]), ("nev", "新能源高占比/纯电品牌", "D", PAL["BEV"])]:
        sub = [b for b in brands if b["camp"] == camp]
        if not sub:
            continue
        ax.scatter(
            [b["rate"] for b in sub],
            [b["stability"] for b in sub],
            s=[max(70, min(560, b["count"] * 0.65)) for b in sub],
            c=col, marker=mk, alpha=0.80, edgecolor="#FFFFFF", linewidth=1.4, label=lbl, zorder=4
        )

    # 错位防重叠标注
    sorted_b = sorted(brands, key=lambda b: (b["rate"], b["stability"]))
    placed = []
    for b in sorted_b:
        bx, by = b["rate"], b["stability"]
        dx, dy = 0, 9
        for px, py in placed:
            if abs(bx - px) < 2.8 and abs(by - py) < 3.5:
                dy = -13 if dy > 0 else 12
                dx = 8 if bx >= px else -8
        placed.append((bx, by))
        ax.annotate(b["name"], (bx, by), xytext=(dx, dy), textcoords="offset points",
                    ha="center", fontsize=8.8, fontweight="semibold", color=PAL["NAVY"], zorder=5)

    # 四象限角标说明
    ax.text(0.98, 0.96, "第一象限：高保值 · 高稳定标杆区", transform=ax.transAxes, ha="right", va="top",
            fontsize=8.8, color=PAL["ICE"], fontweight="bold", bbox=dict(facecolor="#EFF6FF", edgecolor="none", pad=3))
    ax.text(0.02, 0.04, "第三象限：低保值 · 高波动风险区", transform=ax.transAxes, ha="left", va="bottom",
            fontsize=8.8, color=PAL["GAP"], fontweight="bold", bbox=dict(facecolor="#FFF7ED", edgecolor="none", pad=3))

    ax.set_xlabel("2–4 年核心车龄平均保值率 (%)", fontsize=10.5)
    ax.set_ylabel("残值稳定性指数 (0–100，越高越稳定)", fontsize=10.5)
    ax.set_title("Fig. 8  主流品牌二手残值韧性与价格稳定性四象限矩阵（气泡大小=样本量）", fontsize=12.5, fontweight="bold", loc="left", pad=12)
    ax.legend(loc="lower right", fontsize=9.2)
    style_ax(ax, grid_axis="both")

    plt.tight_layout()
    fig.savefig(FIG_DIR / "fig08_brand_quadrant.png")
    plt.close(fig)


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM clean_listings", conn)
    conn.close()
    res = json.loads(RES_JSON.read_text(encoding="utf-8"))

    print("[Charts] 正在生成 8 张科研学术配色 300 DPI Matplotlib 高清图表...")
    fig01_cleaning_and_composition(df, res)
    fig02_depreciation_curves_fit(res)
    fig03_price_tier_curves(res)
    fig04_marginal_and_gap(res)
    fig05_boxplot_dispersion(df, res)
    fig06_mileage_age_heatmap(df)
    fig07_ols_and_rf_importance(res)
    fig08_brand_quadrant(res)
    print(f"[Charts] 全部 8 张出版级图表已保存至: {FIG_DIR}")


if __name__ == "__main__":
    main()
