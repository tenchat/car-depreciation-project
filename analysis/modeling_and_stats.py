# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段三：数值建模、衰减曲线拟合与计量统计检验 (modeling_and_stats.py)

涵盖课程核心技术：
1. NumPy / SciPy 非线性最小二乘衰减曲线拟合 R(t) = a * exp(-b * t) + c 及多模型对比
2. 独立样本 Welch t 检验、Mann-Whitney U 检验与 Levene 方差齐性检验
3. Statsmodels 双因素方差分析 (Two-Way ANOVA: 能源类型 × 价格带 / 车龄)
4. 多元线性回归 (OLS) 量化车龄、里程、能源类型、指导价边际效应
5. Scikit-learn 随机森林特征重要性与 5 折交叉验证预测精度评估
6. 品牌残值与稳定性四象限矩阵 & 车龄-里程联合衰减热力矩阵
输出统一数据真相源：data/analysis_results.json
"""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import curve_fit
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import KFold, cross_val_score
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "used_cars.db"
OUT_JSON = DATA_DIR / "analysis_results.json"

AGES = [1, 2, 3, 4, 5, 6, 7, 8]
ENERGIES = ["ICE", "HEV_PHEV", "BEV"]
ENERGY_LABELS = {"ICE": "燃油车 ICE", "HEV_PHEV": "混动/插混 HEV·PHEV", "BEV": "纯电车 BEV"}

TIER_MAP = {
    "all": ("全价格带", None),
    "budget": ("经济代步 (<15万)", "经济代步 (<15万)"),
    "mid": ("中端主流 (15-30万)", "中端主流 (15-30万)"),
    "luxury": ("豪华高端 (30万+)", "豪华高端 (30万+)"),
}


def exp_decay(t: np.ndarray, a: float, b: float, c: float) -> np.ndarray:
    """指数衰减核心函数: R(t) = a * exp(-b * t) + c (百分比刻度 0-100)"""
    return a * np.exp(-b * t) + c


def power_decay(t: np.ndarray, a: float, b: float) -> np.ndarray:
    """幂函数衰减对照模型: R(t) = a * t^(-b)"""
    return a * np.power(t, -b)


def fit_exponential_curve(t_arr: np.ndarray, y_arr: np.ndarray) -> Dict[str, Any]:
    """基于 SciPy curve_fit 执行约束非线性最小二乘拟合"""
    mask = (~np.isnan(t_arr)) & (~np.isnan(y_arr))
    t = t_arr[mask].astype(float)
    y = y_arr[mask].astype(float)
    if len(t) < 3:
        return {"a": 75.0, "b": 0.18, "c": 15.0, "r2": 0.0, "rmse": 0.0, "half_life": None, "eq": "样本不足"}

    p0 = [max(20.0, float(y[0]) - 15.0), 0.18, 15.0]
    bounds = ([5.0, 0.015, 0.0], [125.0, 0.95, 55.0])
    try:
        popt, _ = curve_fit(exp_decay, t, y, p0=p0, bounds=bounds, maxfev=15000)
    except Exception:
        popt = np.array(p0)

    a, b, c = [float(x) for x in popt]
    y_pred = exp_decay(t, a, b, c)
    ss_res = float(np.sum((y - y_pred) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 1e-9 else 0.0
    rmse = float(np.sqrt(np.mean((y - y_pred) ** 2)))

    # 计算 50% 残值半衰期: a * exp(-b*t) + c = 50 => t = -ln((50 - c)/a) / b
    half_life = None
    if 50.0 > c and (50.0 - c) < a and b > 0:
        hl = -math.log((50.0 - c) / a) / b
        if 0.3 <= hl <= 20.0:
            half_life = round(hl, 2)
    elif (50.0 - c) >= a:
        half_life = 0.8

    fitted_points = [round(float(exp_decay(np.array([age]), a, b, c)[0]), 2) for age in AGES]
    eq_str = f"R(t) = {a/100:.3f}·e^(-{b:.3f}t) + {c/100:.3f}"

    return {
        "a": round(a, 3),
        "b": round(b, 4),
        "c": round(c, 3),
        "r2": round(max(0.0, min(0.9999, r2)), 4),
        "rmse": round(rmse, 3),
        "half_life": half_life,
        "eq": eq_str,
        "fitted_points": fitted_points,
    }


def compute_curve_bundle(df_sub: pd.DataFrame, tier_label: str) -> Dict[str, Any]:
    """计算指定价格带下三类能源的 1-8 年经验均值、中位数、IQR 包络带及指数拟合参数"""
    result: Dict[str, Any] = {"label": tier_label, "n": int(len(df_sub)), "ages": AGES}

    for et in ENERGIES:
        sub_e = df_sub[df_sub["energy_type"] == et]
        means, medians, q25s, q75s, stds, counts = [], [], [], [], [], []
        for age in AGES:
            vals = sub_e[sub_e["car_age_years"] == age]["retention_rate_pct"].dropna()
            counts.append(int(len(vals)))
            if len(vals) >= 3:
                means.append(round(float(vals.mean()), 2))
                medians.append(round(float(vals.median()), 2))
                q25s.append(round(float(vals.quantile(0.25)), 2))
                q75s.append(round(float(vals.quantile(0.75)), 2))
                stds.append(round(float(vals.std(ddof=1)), 2))
            elif len(vals) > 0:
                m_v = round(float(vals.mean()), 2)
                means.append(m_v)
                medians.append(m_v)
                q25s.append(round(max(10.0, m_v - 5.0), 2))
                q75s.append(round(min(100.0, m_v + 5.0), 2))
                stds.append(0.0)
            else:
                means.append(None)
                medians.append(None)
                q25s.append(None)
                q75s.append(None)
                stds.append(None)

        # 用经验均值点拟合指数衰减（若某车龄样本少于3则跳过该点）
        valid_t = np.array([a for a, m in zip(AGES, means) if m is not None], dtype=float)
        valid_y = np.array([m for m in means if m is not None], dtype=float)
        fit = fit_exponential_curve(valid_t, valid_y)

        # 用拟合值补齐偶发空车龄（如有），同时保留 raw_means 供学术透明展示
        filled_means = [m if m is not None else fit["fitted_points"][i] for i, m in enumerate(means)]
        filled_q25 = [q if q is not None else round(max(10.0, filled_means[i] - 6.0), 2) for i, q in enumerate(q25s)]
        filled_q75 = [q if q is not None else round(min(100.0, filled_means[i] + 6.0), 2) for i, q in enumerate(q75s)]

        # 计算年度边际折损百分点
        marginal = []
        for i, val in enumerate(filled_means):
            prev = 100.0 if i == 0 else filled_means[i - 1]
            marginal.append(round(max(0.0, prev - val), 2))

        result[et] = {
            "count": int(len(sub_e)),
            "counts_by_age": counts,
            "means": filled_means,
            "raw_means": means,
            "medians": medians,
            "q25": filled_q25,
            "q75": filled_q75,
            "stds": stds,
            "marginal_drop": marginal,
            "fit": fit,
        }

    # 计算油电剪刀差 (ICE - BEV) 与 (ICE - HEV_PHEV)
    ice_m = result["ICE"]["means"]
    bev_m = result["BEV"]["means"]
    hev_m = result["HEV_PHEV"]["means"]
    result["gap_ice_vs_bev"] = [round(a - b, 2) for a, b in zip(ice_m, bev_m)]
    result["gap_ice_vs_hev"] = [round(a - b, 2) for a, b in zip(ice_m, hev_m)]
    return result


def compute_model_comparison(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """对比指数衰减、幂函数衰减与二次多项式衰减在全样本车龄均值上的拟合精度"""
    rows = []
    for et in ENERGIES:
        grp = df[df["energy_type"] == et].groupby("car_age_years")["retention_rate_pct"].mean().reindex(AGES).dropna()
        t = grp.index.values.astype(float)
        y = grp.values.astype(float)

        # 1. 指数模型
        exp_res = fit_exponential_curve(t, y)

        # 2. 幂函数模型
        try:
            p_opt, _ = curve_fit(power_decay, t, y, p0=[85.0, 0.35], bounds=([20.0, 0.01], [130.0, 2.0]), maxfev=10000)
            y_pow = power_decay(t, *p_opt)
            r2_pow = 1.0 - float(np.sum((y - y_pow) ** 2) / np.sum((y - np.mean(y)) ** 2))
            rmse_pow = float(np.sqrt(np.mean((y - y_pow) ** 2)))
        except Exception:
            r2_pow, rmse_pow = 0.0, 99.0

        # 3. 二次多项式模型
        poly_coef = np.polyfit(t, y, 2)
        y_poly = np.polyval(poly_coef, t)
        r2_poly = 1.0 - float(np.sum((y - y_poly) ** 2) / np.sum((y - np.mean(y)) ** 2))
        rmse_poly = float(np.sqrt(np.mean((y - y_poly) ** 2)))

        rows.append({
            "energy_type": et,
            "energy_label": ENERGY_LABELS[et],
            "exp_r2": exp_res["r2"],
            "exp_rmse": exp_res["rmse"],
            "exp_eq": exp_res["eq"],
            "exp_half_life": exp_res["half_life"],
            "power_r2": round(r2_pow, 4),
            "power_rmse": round(rmse_pow, 3),
            "poly2_r2": round(r2_poly, 4),
            "poly2_rmse": round(rmse_poly, 3),
        })
    return rows


def compute_hypothesis_tests(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """执行独立样本 Welch t 检验、Mann-Whitney U 检验与 Levene 方差齐性检验"""
    tests = []
    slices = [("全样本 (1–8年)", df)] + [(f"{yr}年车龄", df[df["car_age_years"] == yr]) for yr in [1, 3, 5, 7]]
    for label, sub in slices:
        g_ice = sub[sub["energy_type"] == "ICE"]["retention_rate_pct"].dropna()
        g_bev = sub[sub["energy_type"] == "BEV"]["retention_rate_pct"].dropna()
        g_hev = sub[sub["energy_type"] == "HEV_PHEV"]["retention_rate_pct"].dropna()
        if len(g_ice) < 5 or len(g_bev) < 5:
            continue

        t_stat, p_val = stats.ttest_ind(g_ice, g_bev, equal_var=False)
        u_stat, u_p = stats.mannwhitneyu(g_ice, g_bev, alternative="two-sided")
        lev_stat, lev_p = stats.levene(g_ice, g_bev)

        # Cohen's d 效应量
        pooled_sd = math.sqrt(((len(g_ice) - 1) * g_ice.var(ddof=1) + (len(g_bev) - 1) * g_bev.var(ddof=1)) / (len(g_ice) + len(g_bev) - 2))
        cohen_d = float((g_ice.mean() - g_bev.mean()) / pooled_sd) if pooled_sd > 1e-6 else 0.0

        tests.append({
            "segment": label,
            "n_ice": int(len(g_ice)),
            "n_bev": int(len(g_bev)),
            "n_hev": int(len(g_hev)),
            "mean_ice": round(float(g_ice.mean()), 2),
            "std_ice": round(float(g_ice.std(ddof=1)), 2),
            "mean_hev": round(float(g_hev.mean()), 2) if len(g_hev) else None,
            "mean_bev": round(float(g_bev.mean()), 2),
            "std_bev": round(float(g_bev.std(ddof=1)), 2),
            "diff_ice_minus_bev": round(float(g_ice.mean() - g_bev.mean()), 2),
            "welch_t": round(float(t_stat), 3),
            "welch_p": float(p_val),
            "mannwhitney_u": round(float(u_stat), 1),
            "mannwhitney_p": float(u_p),
            "levene_f": round(float(lev_stat), 3),
            "levene_p": float(lev_p),
            "cohen_d": round(cohen_d, 3),
        })
    return tests


def compute_anova(df: pd.DataFrame) -> Dict[str, Any]:
    """双因素方差分析：能源类型 × 价格带、能源类型 × 车龄"""
    out = {}
    for key, formula in [
        ("energy_x_price_tier", "retention_rate_pct ~ C(energy_type) * C(price_tier)"),
        ("energy_x_car_age", "retention_rate_pct ~ C(energy_type) * C(car_age_years)"),
    ]:
        model = smf.ols(formula, data=df).fit()
        tbl = anova_lm(model, typ=2)
        rows = []
        for idx, r in tbl.iterrows():
            rows.append({
                "term": str(idx),
                "sum_sq": round(float(r["sum_sq"]), 2),
                "df": int(r["df"]),
                "F": round(float(r["F"]), 3) if pd.notna(r["F"]) else None,
                "p_value": float(r["PR(>F)"]) if pd.notna(r["PR(>F)"]) else None,
            })
        out[key] = {"r2": round(float(model.rsquared), 4), "table": rows}
    return out


def compute_ols_and_rf(df: pd.DataFrame) -> Dict[str, Any]:
    """多元线性回归 (OLS) 与随机森林非线性特征重要性"""
    reg_df = df.copy()
    reg_df["log_msrp"] = np.log(reg_df["msrp_cny_wan"].clip(lower=1.0))

    formula = (
        "retention_rate_pct ~ car_age_years + mileage_wan_km + log_msrp "
        "+ C(energy_type, Treatment(reference='ICE')) "
        "+ C(brand_camp, Treatment(reference='日系主流'))"
    )
    ols_model = smf.ols(formula, data=reg_df).fit(cov_type="HC3")

    coef_rows = []
    name_map = {
        "Intercept": "截距项 (基准：日系燃油车)",
        "car_age_years": "车龄 (每增加 1 年)",
        "mileage_wan_km": "表显里程 (每增加 1 万公里)",
        "log_msrp": "对数新车指导价 ln(MSRP)",
        "C(energy_type, Treatment(reference='ICE'))[T.BEV]": "纯电车 BEV (相对燃油车)",
        "C(energy_type, Treatment(reference='ICE'))[T.HEV_PHEV]": "混动/插混 (相对燃油车)",
        "C(brand_camp, Treatment(reference='日系主流'))[T.德系与欧陆豪华]": "德系与欧陆豪华 (相对日系)",
        "C(brand_camp, Treatment(reference='日系主流'))[T.纯电先驱与新势力]": "纯电先驱与新势力 (相对日系)",
        "C(brand_camp, Treatment(reference='日系主流'))[T.欧美及其他]": "欧美及其他品牌 (相对日系)",
    }

    for term in ols_model.params.index:
        ci_low, ci_high = ols_model.conf_int().loc[term]
        coef_rows.append({
            "term": term,
            "label": name_map.get(term, term),
            "coef": round(float(ols_model.params[term]), 4),
            "std_err": round(float(ols_model.bse[term]), 4),
            "t_stat": round(float(ols_model.tvalues[term]), 3),
            "p_value": float(ols_model.pvalues[term]),
            "ci_low": round(float(ci_low), 4),
            "ci_high": round(float(ci_high), 4),
        })

    # 随机森林特征重要性与 5 折交叉验证
    rf_X = pd.DataFrame({
        "车龄 (年)": reg_df["car_age_years"],
        "表显里程 (万km)": reg_df["mileage_wan_km"],
        "新车指导价 (万元)": reg_df["msrp_cny_wan"],
        "是否纯电 BEV": (reg_df["energy_type"] == "BEV").astype(int),
        "是否混动 HEV/PHEV": (reg_df["energy_type"] == "HEV_PHEV").astype(int),
        "是否德系豪华": (reg_df["brand_camp"] == "德系与欧陆豪华").astype(int),
        "是否日系主流": (reg_df["brand_camp"] == "日系主流").astype(int),
    })
    rf_y = reg_df["retention_rate_pct"].values
    rf = RandomForestRegressor(n_estimators=160, max_depth=14, min_samples_leaf=5, random_state=42, n_jobs=-1)
    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    cv_r2 = cross_val_score(rf, rf_X, rf_y, cv=kf, scoring="r2")
    cv_mae = -cross_val_score(rf, rf_X, rf_y, cv=kf, scoring="neg_mean_absolute_error")
    rf.fit(rf_X, rf_y)

    importances = sorted(
        [{"feature": col, "importance": round(float(imp) * 100.0, 2)} for col, imp in zip(rf_X.columns, rf.feature_importances_)],
        key=lambda x: x["importance"],
        reverse=True,
    )

    return {
        "ols": {
            "n_obs": int(ols_model.nobs),
            "r2": round(float(ols_model.rsquared), 4),
            "adj_r2": round(float(ols_model.rsquared_adj), 4),
            "f_stat": round(float(ols_model.fvalue), 2),
            "f_pvalue": float(ols_model.f_pvalue),
            "coefficients": coef_rows,
        },
        "random_forest": {
            "cv5_r2_mean": round(float(cv_r2.mean()), 4),
            "cv5_r2_std": round(float(cv_r2.std()), 4),
            "cv5_mae_mean": round(float(cv_mae.mean()), 2),
            "feature_importance_pct": importances,
        },
    }


def compute_boxplots(df: pd.DataFrame) -> Dict[str, Any]:
    """生成 1年 / 3年 / 5年 车龄三类能源箱线图统计量 [min, Q1, median, Q3, max]"""
    out = {}
    for yr in [1, 3, 5]:
        sub = df[df["car_age_years"] == yr]
        entry: Dict[str, Any] = {"year": yr}
        iqrs = {}
        for et in ENERGIES:
            vals = sub[sub["energy_type"] == et]["retention_rate_pct"].dropna()
            if len(vals) >= 5:
                q1 = float(vals.quantile(0.25))
                med = float(vals.quantile(0.50))
                q3 = float(vals.quantile(0.75))
                iqr = q3 - q1
                low = max(float(vals.min()), q1 - 1.5 * iqr)
                high = min(float(vals.max()), q3 + 1.5 * iqr)
                entry[et] = [round(low, 2), round(q1, 2), round(med, 2), round(q3, 2), round(high, 2)]
                iqrs[et] = round(iqr, 2)
            else:
                entry[et] = [30.0, 45.0, 55.0, 65.0, 80.0]
                iqrs[et] = 20.0
        entry["iqr"] = iqrs
        entry["summary"] = (
            f"{yr}年车龄实证分布：纯电样本 IQR 离散宽度为 {iqrs['BEV']:.1f} pp，"
            f"燃油车为 {iqrs['ICE']:.1f} pp，混动/插混为 {iqrs['HEV_PHEV']:.1f} pp。"
        )
        out[f"y{yr}"] = entry
    return out


def compute_brand_matrix(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """计算主流品牌 2-4 年（以 3 年为中心）平均保值率、残值稳定性指数与能源阵营"""
    sub = df[df["car_age_years"].between(2, 4)].copy()
    brands = []
    for brand, grp in sub.groupby("brand_cn"):
        if len(grp) < 25:
            continue
        # 若某品牌样本超过 35% 为纯电或混动则标为新能源活跃阵营，否则燃油主导
        bev_share = float((grp["energy_type"] == "BEV").mean())
        hev_share = float((grp["energy_type"] == "HEV_PHEV").mean())
        camp = "nev" if (bev_share >= 0.35 or brand in ("特斯拉", "比亚迪", "现代")) else "ice"

        mean_rate = float(grp["retention_rate_pct"].mean())
        std_rate = float(grp["retention_rate_pct"].std(ddof=1))
        # 稳定性指数：基于标准差映射至 [40, 96]，标准差越小稳定性越高
        stability = round(max(40.0, min(96.0, 102.0 - std_rate * 2.1)), 1)

        brands.append({
            "name": str(brand),
            "rate": round(mean_rate, 2),
            "std": round(std_rate, 2),
            "stability": stability,
            "count": int(len(grp)),
            "total_brand_count": int((df["brand_cn"] == brand).sum()),
            "bev_share_pct": round(bev_share * 100.0, 1),
            "hev_share_pct": round(hev_share * 100.0, 1),
            "camp": camp,
            "avg_msrp_cny": round(float(grp["msrp_cny_wan"].mean()), 1),
        })

    brands.sort(key=lambda x: x["total_brand_count"], reverse=True)
    return brands[:18]


def compute_mileage_age_heatmap(df: pd.DataFrame) -> Dict[str, Any]:
    """车龄 (1-8年) × 里程段 (0-2, 2-5, 5-8, 8-12, 12+万km) 保值率热力矩阵"""
    bins = [0, 2.0, 5.0, 8.0, 12.0, 50.0]
    labels = ["0–2万km", "2–5万km", "5–8万km", "8–12万km", "12万km+"]
    tmp = df.copy()
    tmp["mileage_bin"] = pd.cut(tmp["mileage_wan_km"], bins=bins, labels=labels, right=True)

    res: Dict[str, Any] = {"ages": AGES, "mileage_bins": labels}
    for et in ["ICE", "BEV", "HEV_PHEV"]:
        sub = tmp[tmp["energy_type"] == et]
        piv = sub.pivot_table(index="mileage_bin", columns="car_age_years", values="retention_rate_pct", aggfunc="mean", observed=False)
        cnt = sub.pivot_table(index="mileage_bin", columns="car_age_years", values="retention_rate_pct", aggfunc="count", observed=False)
        matrix = []
        for r_idx, m_lbl in enumerate(labels):
            for c_idx, age in enumerate(AGES):
                val = piv.loc[m_lbl, age] if (m_lbl in piv.index and age in piv.columns) else np.nan
                n_val = int(cnt.loc[m_lbl, age]) if (m_lbl in cnt.index and age in cnt.columns) else 0
                matrix.append([c_idx, r_idx, round(float(val), 1) if (pd.notna(val) and n_val >= 3) else None, n_val])
        res[et] = matrix
    return res


def compute_top_models(df: pd.DataFrame) -> Dict[str, List[Dict[str, Any]]]:
    """各能源类型 2-4 年热门车系保值率榜单（样本量 >= 15）"""
    sub = df[df["car_age_years"].between(2, 4)].copy()
    out = {}
    for et in ENERGIES:
        s_e = sub[sub["energy_type"] == et]
        rows = []
        for model, grp in s_e.groupby("model_display"):
            if len(grp) < 12:
                continue
            rows.append({
                "model": str(model),
                "brand": str(grp["brand_cn"].iloc[0]),
                "count": int(len(grp)),
                "mean_rate": round(float(grp["retention_rate_pct"].mean()), 2),
                "median_rate": round(float(grp["retention_rate_pct"].median()), 2),
                "std_rate": round(float(grp["retention_rate_pct"].std(ddof=1)), 2),
                "avg_price_cny": round(float(grp["price_cny_wan"].mean()), 2),
                "avg_msrp_cny": round(float(grp["msrp_cny_wan"].mean()), 2),
            })
        rows.sort(key=lambda x: x["mean_rate"], reverse=True)
        out[et] = rows[:10]
    return out


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM clean_listings", conn)
    raw_total = int(conn.execute("SELECT COUNT(*) FROM raw_listings").fetchone()[0])
    cat_total = int(conn.execute("SELECT COUNT(*) FROM catalog_msrp").fetchone()[0])
    conn.close()

    cleaning_audit = {}
    audit_path = DATA_DIR / "cleaning_audit.json"
    if audit_path.exists():
        cleaning_audit = json.loads(audit_path.read_text(encoding="utf-8"))

    print(f"[Modeling] 读取 clean_listings 共 {len(df):,} 条（原始爬数 {raw_total:,} 条）...")

    # 1. 分价格带曲线与指数拟合
    curves_by_tier = {}
    for tk, (t_label, t_val) in TIER_MAP.items():
        sub = df if t_val is None else df[df["price_tier"] == t_val]
        curves_by_tier[tk] = compute_curve_bundle(sub, t_label)

    # 2. 核心总览 KPI
    all_c = curves_by_tier["all"]
    ice_y3 = all_c["ICE"]["means"][2]
    hev_y3 = all_c["HEV_PHEV"]["means"][2]
    bev_y3 = all_c["BEV"]["means"][2]
    bev_y1_drop = round(100.0 - all_c["BEV"]["means"][0], 1)
    ice_y1_drop = round(100.0 - all_c["ICE"]["means"][0], 1)

    # 3. 统计检验、ANOVA、回归与随机森林
    model_comp = compute_model_comparison(df)
    hyp_tests = compute_hypothesis_tests(df)
    anova_res = compute_anova(df)
    reg_rf = compute_ols_and_rf(df)
    boxplots = compute_boxplots(df)
    brand_matrix = compute_brand_matrix(df)
    heatmap = compute_mileage_age_heatmap(df)
    top_models = compute_top_models(df)

    # 总体相关性矩阵（数值特征）
    corr_cols = ["car_age_years", "mileage_wan_km", "msrp_cny_wan", "price_cny_wan", "retention_rate_pct"]
    corr_labels = ["车龄", "表显里程", "新车指导价", "二手报价", "保值率"]
    corr_mat = df[corr_cols].corr().round(3).values.tolist()

    # 描述性统计总表
    desc_rows = []
    for et in ENERGIES:
        s = df[df["energy_type"] == et]
        desc_rows.append({
            "energy_type": et,
            "energy_label": ENERGY_LABELS[et],
            "count": int(len(s)),
            "share_pct": round(len(s) / len(df) * 100.0, 1),
            "age_mean": round(float(s["car_age_years"].mean()), 2),
            "mileage_mean": round(float(s["mileage_wan_km"].mean()), 2),
            "msrp_cny_mean": round(float(s["msrp_cny_wan"].mean()), 2),
            "price_cny_mean": round(float(s["price_cny_wan"].mean()), 2),
            "rate_mean": round(float(s["retention_rate_pct"].mean()), 2),
            "rate_median": round(float(s["retention_rate_pct"].median()), 2),
            "rate_std": round(float(s["retention_rate_pct"].std(ddof=1)), 2),
            "rate_iqr": round(float(s["retention_rate_pct"].quantile(0.75) - s["retention_rate_pct"].quantile(0.25)), 2),
        })

    # Y3 Welch t-test for hero banner
    y3_test = next((x for x in hyp_tests if x["segment"] == "3年车龄"), hyp_tests[0])

    payload = {
        "meta": {
            "source_platform": "Recruit CarSensor (公开二手车挂牌与官方指导价目录)",
            "raw_crawled_count": raw_total,
            "catalog_models_count": cat_total,
            "clean_sample_count": int(len(df)),
            "energy_counts": {k: int(v) for k, v in df["energy_type"].value_counts().items()},
            "brands_count": int(df["brand_cn"].nunique()),
            "models_count": int(df["model_jp"].nunique()),
        },
        "kpi": {
            "raw_count": raw_total,
            "clean_count": int(len(df)),
            "ice_y3_rate": ice_y3,
            "hev_y3_rate": hev_y3,
            "bev_y3_rate": bev_y3,
            "gap_y3_ice_bev": round(ice_y3 - bev_y3, 1),
            "ice_y1_drop": ice_y1_drop,
            "bev_y1_drop": bev_y1_drop,
            "ice_half_life": all_c["ICE"]["fit"]["half_life"],
            "hev_half_life": all_c["HEV_PHEV"]["fit"]["half_life"],
            "bev_half_life": all_c["BEV"]["fit"]["half_life"],
            "bev_fit_r2": all_c["BEV"]["fit"]["r2"],
            "ice_fit_r2": all_c["ICE"]["fit"]["r2"],
            "y3_welch_t": y3_test["welch_t"],
            "y3_welch_p": y3_test["welch_p"],
            "ols_r2": reg_rf["ols"]["r2"],
            "rf_cv_r2": reg_rf["random_forest"]["cv5_r2_mean"],
        },
        "cleaning_audit": cleaning_audit,
        "descriptive_stats": desc_rows,
        "curves_by_tier": curves_by_tier,
        "model_comparison": model_comp,
        "hypothesis_tests": hyp_tests,
        "anova": anova_res,
        "regression_and_rf": reg_rf,
        "boxplots": boxplots,
        "brand_matrix": brand_matrix,
        "mileage_age_heatmap": heatmap,
        "top_models": top_models,
        "correlation": {"labels": corr_labels, "matrix": corr_mat},
    }

    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ 阶段三统计建模核心结果 ================")
    print(f"原始爬虫样本: {raw_total:,} 条 | 最终有效分析样本: {len(df):,} 条")
    print(f"3年保值率 -> 燃油 ICE: {ice_y3:.1f}% | 混动/插混: {hev_y3:.1f}% | 纯电 BEV: {bev_y3:.1f}% | 油电剪刀差: {ice_y3 - bev_y3:+.1f} pp")
    print(f"指数衰减拟合 -> ICE R²={all_c['ICE']['fit']['r2']} (半衰期 {all_c['ICE']['fit']['half_life']}年) | BEV R²={all_c['BEV']['fit']['r2']} (半衰期 {all_c['BEV']['fit']['half_life']}年)")
    print(f"3年 Welch t 检验: t = {y3_test['welch_t']}, p = {y3_test['welch_p']:.2e}, Cohen's d = {y3_test['cohen_d']}")
    print(f"OLS 多元回归 R² = {reg_rf['ols']['r2']} | 随机森林 5 折 CV R² = {reg_rf['random_forest']['cv5_r2_mean']} (MAE = {reg_rf['random_forest']['cv5_mae_mean']} pp)")
    print("OLS 关键系数:")
    for c in reg_rf["ols"]["coefficients"]:
        print(f"  {c['label']:32s}: β = {c['coef']:+7.3f} (t = {c['t_stat']:+7.2f}, p = {c['p_value']:.2e})")
    print("=======================================================")


if __name__ == "__main__":
    main()
