/* ==========================================================================
   AutoResidual Lab · 全流程在线 Python 代码实验室数据集与分册代码
   全部代码可在浏览器 Pyodide WebAssembly 中基于真实挂载数据直接运行
   ========================================================================== */

window.LAB_NOTEBOOKS = [
  {
    id: '01',
    shortTitle: '01 爬虫与入库',
    title: '阶段一：分层网络爬虫解析与 SQLite 数据库入库',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段一：网络爬虫页面解析与 SQLite 存储
本节演示项目如何通过 **24 桶分层采集架构**（3 类动力类型 $\\times$ 8 个车龄年式）构造请求队列，并使用 \`BeautifulSoup + lxml\` 从真实挂牌 HTML 页面中提取结构化字段，最后写入 SQLite 数据库 \`/home/pyodide/used_cars_lab.db\`。

> 真实数据快照 \`/home/pyodide/data/sample_listing_page.html\` 已自动挂载至浏览器虚拟磁盘，可直接点击 **▶ 运行** 体验完整解析流程。`
      },
      {
        type: 'code',
        source: `import re
from bs4 import BeautifulSoup

# 1. 分层采集队列规划（3 类动力 FUEL=1/3/4 × 8 个年式 2018-2025 = 24 桶）
BASE_URL = "https://www.carsensor.net/usedcar/search.php"
STRATIFIED_PLAN = [
    (1, "ICE", "汽油燃油", 24),
    (3, "HEV_PHEV", "混动/插混", 22),
    (4, "BEV", "纯电动", 32),
]
TARGET_YEARS = [2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018]

task_urls = [
    f"{BASE_URL}?STID=CS210610&FUEL={fc}&YMIN={yr}&YMAX={yr}&PAGE=1"
    for fc, _, _, _ in STRATIFIED_PLAN
    for yr in TARGET_YEARS
]
print(f"已规划分层采集任务桶: {len(task_urls)} 个 (预计覆盖 >= 15,000 条车源)")
print("示例入口 URL:", task_urls[0])

# 2. 解析真实挂载的 CarSensor HTML 页面快照
with open("/home/pyodide/data/sample_listing_page.html", "r", encoding="utf-8") as f:
    html = f.read()

soup = BeautifulSoup(html, "lxml")
parsed_records = []

for wrap in soup.select(".cassetteWrap"):
    main = wrap.select_one(".cassetteMain")
    title_a = main.select_one(".cassetteMain__title a")
    m_id = re.search(r"/detail/([A-Z0-9]+)/", title_a.get("href", ""))
    listing_id = m_id.group(1) if m_id else "UNKNOWN"
    brand_jp = main.select_one(".cassetteMain__carInfoContainer > p").get_text(strip=True)
    model_jp = title_a.get_text().split("\\xa0")[0].strip()

    base_txt = main.select_one(".basePrice__content").get_text(strip=True)
    base_price = float(re.search(r"([\\d.]+)", base_txt).group(1))

    specs = {
        dt.get_text(strip=True): dd.get_text(strip=True)
        for dt, dd in zip(main.select(".specList__title"), main.select(".specList__data"))
    }
    year = int(re.search(r"(20\\d{2})", specs.get("年式", "2023")).group(1))
    mileage = float(re.search(r"([\\d.]+)", specs.get("走行距離", "0")).group(1))
    repair = specs.get("修復歴", "なし")
    area = wrap.select_one(".cassetteSub__area p").get_text(strip=True)

    parsed_records.append((listing_id, brand_jp, model_jp, year, mileage, base_price, repair, area))

print(f"\\n成功解析真实车源卡片: {len(parsed_records)} 条")
for rec in parsed_records:
    print(f"  [{rec[0]}] {rec[1]} {rec[2]} | {rec[3]}年 | {rec[4]}万km | {rec[5]}万JPY | 修复历:{rec[6]} | {rec[7]}")`
      },
      {
        type: 'code',
        source: `import sqlite3
import pandas as pd

# 3. 创建 SQLite 关系型数据库并批量导入真实爬虫样本（幂等去重）
db_path = "/home/pyodide/used_cars_lab.db"
conn = sqlite3.connect(db_path)

conn.execute("""
CREATE TABLE IF NOT EXISTS raw_listings (
    listing_id TEXT PRIMARY KEY,
    fuel_code INTEGER,
    energy_type TEXT,
    energy_sub TEXT,
    brand_jp TEXT,
    brand_cn TEXT,
    model_jp TEXT,
    model_year INTEGER,
    car_age_years INTEGER,
    mileage_wan_km REAL,
    base_price_jpy_wan REAL,
    total_price_jpy_wan REAL,
    repair_history TEXT,
    prefecture TEXT
)
""")
conn.execute("CREATE INDEX IF NOT EXISTS idx_energy_year ON raw_listings(energy_type, model_year)")

df_raw = pd.read_csv("/home/pyodide/data/lab_raw_cars.csv")
conn.executemany(
    "INSERT OR IGNORE INTO raw_listings VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
    df_raw.values.tolist()
)
conn.commit()

summary = pd.read_sql_query("""
SELECT energy_type AS 动力类型,
       COUNT(*) AS 原始样本量,
       ROUND(AVG(car_age_years), 2) AS 平均车龄,
       ROUND(AVG(mileage_wan_km), 2) AS 平均里程_万km,
       SUM(CASE WHEN repair_history = 'あり' THEN 1 ELSE 0 END) AS 含事故修复车
FROM raw_listings
GROUP BY energy_type
ORDER BY 原始样本量 DESC
""", conn)
conn.close()

print("SQLite 入库与分组聚合统计完成 (可在右上角 虚拟文件 中预览 used_cars_lab.db):")
print(summary.to_string(index=False))`
      }
    ]
  },
  {
    id: '02',
    shortTitle: '02 清洗与特征',
    title: '阶段二：Pandas 五步清洗漏斗、官方指导价对齐与分组 IQR 去离群',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段二：数据清洗、官方新车指导价匹配与特征工程
本节复现项目核心清洗逻辑：
1. 主键去重与字段合法范围过滤；
2. 依据平台披露的事故标记（\`修復歴 == 'あり'\`）剔除结构性事故修复车；
3. 将二手车挂牌价与爬虫获取的 **1,711 条官方新车指导价目录** 对齐，计算核心指标 $R_i = \\frac{P_i^{\\text{used}}}{P_i^{\\text{msrp}}} \\times 100\\%$；
4. 按「动力类型 $\\times$ 车龄」分组实施矢量化 IQR 异常值过滤（$[Q_1 - 1.5\\,\\mathrm{IQR},\\; Q_3 + 1.5\\,\\mathrm{IQR}]$）。`
      },
      {
        type: 'code',
        source: `import re, unicodedata
import numpy as np
import pandas as pd

df_raw = pd.read_csv("/home/pyodide/data/lab_raw_cars.csv")
df_cat = pd.read_csv("/home/pyodide/data/lab_catalog_msrp.csv")
print(f"[Step 0] 原始挂牌样本: {len(df_raw):,} 条 | 官方指导价目录: {len(df_cat):,} 条")

# Step 1: 去重 + 基础数值边界过滤
df = df_raw.drop_duplicates(subset=["listing_id"]).copy()
df = df[
    df["model_year"].between(2018, 2025)
    & df["base_price_jpy_wan"].between(15.0, 3500.0)
    & df["mileage_wan_km"].notna()
    & df["mileage_wan_km"].between(0.01, 35.0)
].copy()
print(f"[Step 1] 字段完整性过滤后: {len(df):,} 条")

# Step 2: 剔除事故修复车
n_acc = int((df["repair_history"] == "あり").sum())
df = df[df["repair_history"] != "あり"].copy()
print(f"[Step 2] 剔除事故修复车 ({n_acc} 条) 后: {len(df):,} 条")

# Step 3: 官方新车指导价对齐 (规范化精确匹配 + 模糊匹配 + 直销电动参考表)
def norm_key(s):
    return re.sub(r"[\\s・\\-_/()（）]+", "", unicodedata.normalize("NFKC", str(s)).upper())

exact_map = {
    (norm_key(r["brand_cn"]), norm_key(r["model_jp"])): float(r["msrp_mid_jpy_wan"])
    for _, r in df_cat.dropna(subset=["msrp_mid_jpy_wan"]).iterrows()
    if float(r["msrp_mid_jpy_wan"]) > 50
}
supp_ev = {
    norm_key(k): v for k, v in {
        "モデル3": 565.0, "モデルY": 585.0, "サクラ": 265.0, "リーフ": 425.0,
        "アリア": 665.0, "bZ4X": 575.0, "タイカン": 1480.0, "i3": 575.0,
        "EQA": 771.0, "EQB": 811.0, "ID.4": 580.0, "UX": 540.0
    }.items()
}

def lookup_msrp(brand_cn, model_jp):
    bk, mk = norm_key(brand_cn), norm_key(model_jp)
    if (bk, mk) in exact_map:
        return exact_map[(bk, mk)]
    for (cb, cm), val in exact_map.items():
        if cb == bk and len(mk) >= 2 and (mk in cm or cm in mk):
            return val
    return supp_ev.get(mk, np.nan)

df["msrp_jpy_wan"] = [lookup_msrp(b, m) for b, m in zip(df["brand_cn"], df["model_jp"])]
df = df[df["msrp_jpy_wan"].notna() & (df["msrp_jpy_wan"] >= 80.0)].copy()
df["retention_rate_pct"] = (df["base_price_jpy_wan"] / df["msrp_jpy_wan"] * 100.0).round(2)
df = df[df["retention_rate_pct"].between(10.0, 112.0)].copy()
print(f"[Step 3] 官方指导价对齐并计算保值率后: {len(df):,} 条")

# Step 4: 分组矢量化 IQR 异常值过滤
grp_key = ["energy_type", "car_age_years"]
q1 = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.25))
q3 = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.75))
iqr = q3 - q1
before_iqr = len(df)
df = df[df["retention_rate_pct"].between(np.maximum(10.0, q1 - 1.5 * iqr), np.minimum(110.0, q3 + 1.5 * iqr))].copy()
print(f"[Step 4] 分组 IQR 剔除离群点 ({before_iqr - len(df)} 条) 后最终有效样本: {len(df):,} 条")

# Step 5: 特征工程并导出至虚拟盘
df["msrp_cny_wan"] = (df["msrp_jpy_wan"] * 0.0465).round(2)
df["annual_mileage"] = (df["mileage_wan_km"] / df["car_age_years"].clip(lower=1)).round(2)
df.to_csv("/home/pyodide/clean_cars_out.csv", index=False)

stats_tbl = df.groupby("energy_type")["retention_rate_pct"].agg(["count", "mean", "median", "std"]).round(2)
print("\\n清洗后各动力类型保值率描述统计 (%):")
print(stats_tbl)`
      }
    ]
  },
  {
    id: '03',
    shortTitle: '03 衰减拟合',
    title: '阶段三：SciPy 非线性指数衰减拟合、半衰期测算与 Matplotlib 科研绘图',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段三：非线性指数衰减拟合与残值半衰期解析推导
使用 SciPy 约束非线性最小二乘法拟合三参数衰减曲线 $R(t) = a\\,e^{-bt} + c$，对比**指数模型**、**幂函数模型**与**二次多项式模型**的拟合优度 $R^2$ 与 $\\mathrm{RMSE}$，并解析推导 $50\\%$ 残值半衰期：
$$t_{0.5} = -\\frac{1}{b}\\ln\\left(\\frac{50 - c}{a}\\right)$$
同时绘制内嵌 Matplotlib 科研配色衰减曲线图（含 IQR 四分位阴影带与 3 年油电剪刀差标注）。`
      },
      {
        type: 'code',
        source: `import math
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
AGES = np.arange(1, 9, dtype=float)

def exp_decay(t, a, b, c):
    return a * np.exp(-b * t) + c

def power_decay(t, a, b):
    return a * np.power(t, -b)

fit_results = {}
print(f"{'动力类型':10s} | {'指数拟合方程':30s} | {'Exp R²':7s} | {'RMSE':5s} | {'半衰期':7s} | {'Pow R²':7s}")
print("-" * 82)

for et, cn in [("ICE", "燃油车 ICE"), ("HEV_PHEV", "混动/插混"), ("BEV", "纯电车 BEV")]:
    grp = df[df["energy_type"] == et].groupby("car_age_years")["retention_rate_pct"]
    means = grp.mean().reindex(AGES).values
    q25 = grp.quantile(0.25).reindex(AGES).values
    q75 = grp.quantile(0.75).reindex(AGES).values

    popt, _ = curve_fit(exp_decay, AGES, means, p0=[80.0, 0.15, 10.0], bounds=([5.0, 0.015, 0.0], [125.0, 0.95, 55.0]), maxfev=15000)
    a, b, c = popt
    y_exp = exp_decay(AGES, a, b, c)
    r2_exp = 1.0 - np.sum((means - y_exp) ** 2) / np.sum((means - np.mean(means)) ** 2)
    rmse_exp = float(np.sqrt(np.mean((means - y_exp) ** 2)))
    hl = -math.log((50.0 - c) / a) / b if (50.0 > c and (50.0 - c) < a) else float("nan")

    p_opt, _ = curve_fit(power_decay, AGES, means, p0=[85.0, 0.3], bounds=([20.0, 0.01], [130.0, 2.0]))
    y_pow = power_decay(AGES, *p_opt)
    r2_pow = 1.0 - np.sum((means - y_pow) ** 2) / np.sum((means - np.mean(means)) ** 2)

    fit_results[et] = {"means": means, "q25": q25, "q75": q75, "popt": popt, "r2": r2_exp, "hl": hl}
    eq = f"R(t) = {a/100:.3f}*exp(-{b:.3f}t) + {c/100:.3f}"
    print(f"{cn:10s} | {eq:30s} | {r2_exp:7.4f} | {rmse_exp:5.2f} | {hl:5.2f} yr | {r2_pow:7.4f}")

gap3 = fit_results["ICE"]["means"][2] - fit_results["BEV"]["means"][2]
print(f"\\n>>> 3 年车龄实证油电剪刀差 (ICE - BEV) = {gap3:+.2f} pp")`
      },
      {
        type: 'code',
        source: `import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import curve_fit

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
AGES = np.arange(1, 9, dtype=float)
t_smooth = np.linspace(1.0, 8.0, 160)

def exp_decay(t, a, b, c):
    return a * np.exp(-b * t) + c

PAL = {"ICE": "#1E40AF", "HEV_PHEV": "#6D28D9", "BEV": "#0D9488", "GAP": "#C2410C"}
fig, ax = plt.subplots(figsize=(9.2, 5.0), dpi=130)

means_cache = {}
for et, lbl, mk, ls in [
    ("ICE", "ICE (Gasoline)", "o", "-"),
    ("HEV_PHEV", "HEV / PHEV", "D", ":"),
    ("BEV", "BEV (Pure Electric)", "s", "--"),
]:
    grp = df[df["energy_type"] == et].groupby("car_age_years")["retention_rate_pct"]
    m = grp.mean().reindex(AGES).values
    q25 = grp.quantile(0.25).reindex(AGES).values
    q75 = grp.quantile(0.75).reindex(AGES).values
    means_cache[et] = m

    popt, _ = curve_fit(exp_decay, AGES, m, p0=[80.0, 0.15, 10.0], bounds=([5.0, 0.015, 0.0], [125.0, 0.95, 55.0]))
    y_fit = exp_decay(t_smooth, *popt)
    r2 = 1.0 - np.sum((m - exp_decay(AGES, *popt)) ** 2) / np.sum((m - np.mean(m)) ** 2)

    if et in ("ICE", "BEV"):
        ax.fill_between(AGES, q25, q75, color=PAL[et], alpha=0.09)
    ax.plot(t_smooth, y_fit, color=PAL[et], linestyle=ls, linewidth=2.4, label=f"{lbl}  (R2={r2:.3f})")
    ax.scatter(AGES, m, color=PAL[et], marker=mk, s=48, edgecolor="white", linewidth=1.2, zorder=5)

ax.axhline(50, color="#64748B", linestyle="-.", linewidth=1.0, alpha=0.75)
ax.text(7.95, 51.2, "50% Residual Half-Life", ha="right", fontsize=8.5, color="#475569")

ice3, bev3 = means_cache["ICE"][2], means_cache["BEV"][2]
ax.annotate("", xy=(3.08, bev3), xytext=(3.08, ice3), arrowprops=dict(arrowstyle="<->", color=PAL["GAP"], lw=1.8))
ax.text(3.22, (ice3 + bev3) / 2, f"3Y Gap\\n+{ice3-bev3:.1f} pp", fontsize=9, fontweight="bold", color=PAL["GAP"], va="center")

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.grid(True, linestyle="--", alpha=0.5)
ax.set_xlim(0.75, 8.25)
ax.set_ylim(15, 100)
ax.set_xticks(AGES)
ax.set_xticklabels([f"Y{int(a)}" for a in AGES])
ax.set_xlabel("Vehicle Age (Years)")
ax.set_ylabel("Residual Retention Rate (%)")
ax.set_title(f"ICE vs. NEV 1-8 Year Depreciation Curves & Exponential Fit (n = {len(df):,})", fontweight="bold")
ax.legend(loc="upper right", frameon=True, facecolor="white")
plt.tight_layout()
plt.show()`
      }
    ]
  },
  {
    id: '04',
    shortTitle: '04 检验与归因',
    title: '阶段四：Welch t 检验、双因素 ANOVA、HC3-OLS 与随机森林归因',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段四：假设检验、双因素方差分析与多因子计量归因
本节依次执行：
- **独立样本 Welch $t$ 检验、Mann-Whitney $U$ 检验与 Cohen's $d$ 效应量**；
- **Statsmodels 双因素方差分析**（\`energy_type × price_tier\`）与 **异方差稳健多元线性回归（HC3-OLS）**；
- **Scikit-learn 随机森林 5 折打乱交叉验证**与特征相对重要性可视化。`
      },
      {
        type: 'code',
        source: `import math
import numpy as np
import pandas as pd
from scipy import stats

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")

print(f"{'检验分段':12s} | {'燃油均值':8s} | {'纯电均值':8s} | {'差值(pp)':8s} | {'Welch t':8s} | {'p值':10s} | {'Cohen d':7s}")
print("-" * 78)

for lbl, sub in [("全样本(1-8年)", df)] + [(f"{y}年车龄", df[df["car_age_years"] == y]) for y in [1, 3, 5, 7]]:
    g_ice = sub[sub["energy_type"] == "ICE"]["retention_rate_pct"]
    g_bev = sub[sub["energy_type"] == "BEV"]["retention_rate_pct"]
    t_val, p_val = stats.ttest_ind(g_ice, g_bev, equal_var=False)
    pooled_sd = math.sqrt(((len(g_ice)-1)*g_ice.var(ddof=1) + (len(g_bev)-1)*g_bev.var(ddof=1)) / (len(g_ice)+len(g_bev)-2))
    d_val = (g_ice.mean() - g_bev.mean()) / pooled_sd
    print(f"{lbl:12s} | {g_ice.mean():6.2f}% | {g_bev.mean():6.2f}% | {g_ice.mean()-g_bev.mean():+7.2f} | {t_val:8.2f} | {p_val:10.2e} | {d_val:7.2f}")`
      },
      {
        type: 'code',
        source: `import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
df["log_msrp"] = np.log(df["msrp_cny_wan"].clip(lower=1.0))

# 1. 双因素方差分析 (动力类型 × 价格带)
anova_model = smf.ols("retention_rate_pct ~ C(energy_type) * C(price_tier)", data=df).fit()
print("=== 双因素方差分析 (Two-Way ANOVA: 动力类型 × 价格带) ===")
print(anova_lm(anova_model, typ=2).round(3))

# 2. 异方差稳健多元线性回归 (HC3-OLS)
formula = (
    "retention_rate_pct ~ car_age_years + mileage_wan_km + log_msrp "
    "+ C(energy_type, Treatment(reference='ICE')) "
    "+ C(brand_camp, Treatment(reference='日系主流'))"
)
ols_res = smf.ols(formula, data=df).fit(cov_type="HC3")
print(f"\\n=== HC3-OLS 多元回归 (n={int(ols_res.nobs):,}, R²={ols_res.rsquared:.4f}, F={ols_res.fvalue:.1f}) ===")
summary_df = pd.DataFrame({
    "coef": ols_res.params.round(3),
    "std_err": ols_res.bse.round(3),
    "t_stat": ols_res.tvalues.round(2),
    "p_value": ols_res.pvalues.map(lambda x: f"{x:.2e}")
})
print(summary_df.to_string())`
      },
      {
        type: 'code',
        source: `import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import KFold, cross_val_score

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")

X = pd.DataFrame({
    "Vehicle Age (yr)": df["car_age_years"],
    "Mileage (10k km)": df["mileage_wan_km"],
    "New Car MSRP": df["msrp_cny_wan"],
    "Is BEV": (df["energy_type"] == "BEV").astype(int),
    "Is HEV/PHEV": (df["energy_type"] == "HEV_PHEV").astype(int),
    "German Luxury": (df["brand_camp"] == "德系与欧陆豪华").astype(int),
    "Japanese Brand": (df["brand_camp"] == "日系主流").astype(int),
})
y = df["retention_rate_pct"].values

rf = RandomForestRegressor(n_estimators=100, max_depth=12, min_samples_leaf=4, random_state=42)
kf = KFold(n_splits=5, shuffle=True, random_state=42)
cv_r2 = cross_val_score(rf, X, y, cv=kf, scoring="r2")
cv_mae = -cross_val_score(rf, X, y, cv=kf, scoring="neg_mean_absolute_error")
rf.fit(X, y)

print(f"Random Forest 5-Fold Shuffled CV -> R² = {cv_r2.mean():.4f} (±{cv_r2.std():.4f}), MAE = {cv_mae.mean():.2f} pp")

imps = pd.Series(rf.feature_importances_ * 100.0, index=X.columns).sort_values()
fig, ax = plt.subplots(figsize=(8.6, 4.2), dpi=130)
cols = ["#64748B"] * (len(imps) - 2) + ["#0D9488", "#1E40AF"]
bars = ax.barh(imps.index, imps.values, color=cols, height=0.58)
for b, v in zip(bars, imps.values):
    ax.text(v + 0.7, b.get_y() + b.get_height()/2, f"{v:.1f}%", va="center", fontsize=9, fontweight="bold")
ax.set_xlim(0, imps.max() * 1.18)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.grid(True, axis="x", linestyle="--", alpha=0.5)
ax.set_xlabel("Relative Feature Importance (%)")
ax.set_title(f"Random Forest Feature Attribution (5-Fold CV R2 = {cv_r2.mean():.3f}, MAE = {cv_mae.mean():.2f} pp)", fontweight="bold")
plt.tight_layout()
plt.show()`
      }
    ]
  },
  {
    id: '05',
    shortTitle: '05 热力与TCO决策',
    title: '阶段五：车龄-里程联合衰减热力曲面与可交互 TCO 拐点模拟',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段五：二维联合衰减热力图与 TCO 成本拐点模拟器
本节支持您直接修改 Python 代码中的 **预算、年均里程与油电单价参数**，点击 **▶ 运行** 实时观察燃油车、混动车与纯电车的 1–8 年累计净持有成本（折旧 + 补能）交叉拐点！`
      },
      {
        type: 'code',
        source: `import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
bins = [0, 2.0, 5.0, 8.0, 12.0, 50.0]
labels = ["0-2w km", "2-5w km", "5-8w km", "8-12w km", "12w+ km"]
df["m_bin"] = pd.cut(df["mileage_wan_km"], bins=bins, labels=labels)
ages = list(range(1, 9))

fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2), dpi=130, sharey=True)
for ax, et, title, cmap in [
    (axes[0], "ICE", "ICE (Gasoline): Age x Mileage (%)", "YlGnBu"),
    (axes[1], "BEV", "BEV (Electric): Age x Mileage (%)", "PuBuGn"),
]:
    sub = df[df["energy_type"] == et]
    piv = sub.pivot_table(index="m_bin", columns="car_age_years", values="retention_rate_pct", aggfunc="mean", observed=False).reindex(index=labels, columns=ages)
    mat = piv.values
    im = ax.imshow(mat, cmap=cmap, vmin=20, vmax=88, aspect="auto")
    for r in range(mat.shape[0]):
        for c in range(mat.shape[1]):
            if not np.isnan(mat[r, c]):
                val = mat[r, c]
                ax.text(c, r, f"{val:.0f}%", ha="center", va="center", fontsize=8,
                        color="white" if val >= 55 else "#0F172A", fontweight="bold")
    ax.set_xticks(range(len(ages)))
    ax.set_xticklabels([f"Y{a}" for a in ages])
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_xlabel("Vehicle Age")
    ax.set_title(title, fontweight="bold")

fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.86, label="Retention Rate (%)")
plt.show()`
      },
      {
        type: 'code',
        source: `import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# === 欢迎直接修改下方情景参数后按 Shift+Enter 重新运行 ===
BUDGET_WAN = 22.0      # 新车购置预算 (万元)
ANNUAL_WAN_KM = 2.5    # 年均行驶里程 (万公里/年，调高至 3.0 可观察纯电反超燃油)
OIL_COST_PER_KM = 0.62 # 燃油成本 (元/km)
HEV_COST_PER_KM = 0.34 # 混动成本 (元/km)
BEV_COST_PER_KM = 0.14 # 纯电成本 (元/km)
# ============================================================

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
ages = np.arange(1, 9)

curves = {}
for et in ["ICE", "HEV_PHEV", "BEV"]:
    curves[et] = df[df["energy_type"] == et].groupby("car_age_years")["retention_rate_pct"].mean().reindex(ages).values

def calc_tco(et, cost_km, mile_factor):
    delta_km = (ANNUAL_WAN_KM - 1.2) * ages
    adj = np.clip(delta_km * 1.84 * 0.65 * mile_factor, -6.0, 18.0)
    rates = np.clip(curves[et] - adj, 12.0, 95.0)
    dep = BUDGET_WAN * (1.0 - rates / 100.0)
    energy = ANNUAL_WAN_KM * ages * cost_km
    return dep + energy, dep, energy

tot_ice, dep_ice, en_ice = calc_tco("ICE", OIL_COST_PER_KM, 0.92)
tot_hev, dep_hev, en_hev = calc_tco("HEV_PHEV", HEV_COST_PER_KM, 0.95)
tot_bev, dep_bev, en_bev = calc_tco("BEV", BEV_COST_PER_KM, 1.10)

print(f"情景：预算 {BUDGET_WAN}万 | 年行 {ANNUAL_WAN_KM}万km | 油{OIL_COST_PER_KM}/混{HEV_COST_PER_KM}/电{BEV_COST_PER_KM} 元/km")
print(f"{'持有年限':6s} | {'燃油净成本':10s} | {'混动净成本':10s} | {'纯电净成本':10s} | 最优推荐")
print("-" * 62)
for i, y in enumerate(ages):
    best = min([("燃油 ICE", tot_ice[i]), ("混动/插混", tot_hev[i]), ("纯电 BEV", tot_bev[i])], key=lambda x: x[1])[0]
    print(f"第 {y} 年  | {tot_ice[i]:8.2f} 万 | {tot_hev[i]:8.2f} 万 | {tot_bev[i]:8.2f} 万 | {best}")

fig, ax = plt.subplots(figsize=(8.8, 4.4), dpi=130)
ax.plot(ages, tot_ice, "o-", color="#1E40AF", lw=2.5, label="ICE Net TCO")
ax.plot(ages, tot_hev, "D:", color="#6D28D9", lw=2.3, label="HEV/PHEV Net TCO")
ax.plot(ages, tot_bev, "s--", color="#0D9488", lw=2.5, label="BEV Net TCO")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.grid(True, linestyle="--", alpha=0.5)
ax.set_xticks(ages)
ax.set_xticklabels([f"Y{y}" for y in ages])
ax.set_xlabel("Ownership Horizon (Years)")
ax.set_ylabel("Cumulative Net Cost: Dep + Energy (10k CNY)")
ax.set_title(f"1-8 Year Cumulative Net TCO Crossover (Budget={BUDGET_WAN}w, {ANNUAL_WAN_KM}w km/yr)", fontweight="bold")
ax.legend(loc="upper left")
plt.tight_layout()
plt.show()`
      }
    ]
  },
  {
    id: '06',
    shortTitle: '06 结果导出',
    title: '阶段六：品牌残值榜单汇总与结构化结果导出（JSON / CSV）',
    cells: [
      {
        type: 'markdown',
        source: `## 阶段六：品牌榜单聚合与结构化成果导出
运行下方代码可聚合主流品牌 2–4 年核心车龄保值率与稳定性指数，并将结果导出为 \`/home/pyodide/brand_ranking.csv\` 与 \`/home/pyodide/pipeline_summary.json\`。运行完成后，点击输出栏的文件芯片或右上角 **📂 虚拟文件** 即可在线预览与下载至本地电脑。`
      },
      {
        type: 'code',
        source: `import json
import pandas as pd

df = pd.read_csv("/home/pyodide/data/lab_clean_cars.csv")
sub = df[df["car_age_years"].between(2, 4)]

brand_rows = []
for brand, grp in sub.groupby("brand_cn"):
    if len(grp) < 12:
        continue
    mean_r = float(grp["retention_rate_pct"].mean())
    std_r = float(grp["retention_rate_pct"].std(ddof=1))
    stability = round(max(40.0, min(96.0, 102.0 - std_r * 2.1)), 1)
    brand_rows.append({
        "品牌": brand,
        "2-4年样本量": int(len(grp)),
        "平均保值率(%)": round(mean_r, 2),
        "标准差": round(std_r, 2),
        "稳定性指数": stability,
        "纯电占比(%)": round(float((grp["energy_type"] == "BEV").mean() * 100), 1)
    })

rank_df = pd.DataFrame(brand_rows).sort_values("平均保值率(%)", ascending=False).reset_index(drop=True)
rank_df.to_csv("/home/pyodide/brand_ranking.csv", index=False, encoding="utf-8-sig")

summary_obj = {
    "sample_rows_in_lab": int(len(df)),
    "energy_means_pct": df.groupby("energy_type")["retention_rate_pct"].mean().round(2).to_dict(),
    "top5_brands_by_retention": rank_df.head(5).to_dict(orient="records"),
}
with open("/home/pyodide/pipeline_summary.json", "w", encoding="utf-8") as f:
    json.dump(summary_obj, f, ensure_ascii=False, indent=2)

print("主流品牌 2–4 年核心车龄保值率排行榜 (Top 12):")
print(rank_df.head(12).to_string(index=False))`
      }
    ]
  }
];
