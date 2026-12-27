# -*- coding: utf-8 -*-
"""
为在线 Pyodide 代码实验室及静态托管准备真实数据快照与本地 CodeMirror 资源 (web/prepare_lab_assets.py)
"""

from __future__ import annotations

import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
STATIC_DIR = PROJECT_ROOT / "web" / "static"
STATIC_DATA_DIR = STATIC_DIR / "data"
CM_DIR = STATIC_DIR / "assets" / "codemirror"
STATIC_DATA_DIR.mkdir(parents=True, exist_ok=True)
CM_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "used_cars.db"


def export_static_data() -> None:
    conn = sqlite3.connect(DB_PATH)
    df_raw = pd.read_sql_query("SELECT * FROM raw_listings", conn)
    df_clean = pd.read_sql_query("SELECT * FROM clean_listings", conn)
    df_cat = pd.read_sql_query("SELECT brand_jp, brand_cn, model_jp, msrp_min_jpy_wan, msrp_max_jpy_wan, msrp_mid_jpy_wan FROM catalog_msrp", conn)
    conn.close()

    # 1. 供 Pyodide 实验室使用的分层真实原始样本（2,400 条，覆盖 3 能源 × 8 车龄 + 保留真实事故车以便清洗演示）
    raw_clean_sample = (
        df_raw.groupby(["energy_type", "model_year"], group_keys=False)
        .apply(lambda g: g.sample(n=min(len(g), 100), random_state=42), include_groups=False)
    )
    # 恢复分组列（兼容 pandas 2.2）
    sampled_idx = []
    for (_, _), grp in df_raw.groupby(["energy_type", "model_year"]):
        sampled_idx.extend(grp.sample(n=min(len(grp), 100), random_state=42).index.tolist())
    # 确保包含至少 30 条真实事故车 (修復歴 == 'あり')
    acc_idx = df_raw[df_raw["repair_history"] == "あり"].head(40).index.tolist()
    final_raw_idx = sorted(set(sampled_idx + acc_idx))
    lab_raw = df_raw.loc[final_raw_idx, [
        "listing_id", "fuel_code", "energy_type", "energy_sub", "brand_jp", "brand_cn",
        "model_jp", "model_year", "car_age_years", "mileage_wan_km",
        "base_price_jpy_wan", "total_price_jpy_wan", "repair_history", "prefecture"
    ]].copy()
    lab_raw.to_csv(STATIC_DATA_DIR / "lab_raw_cars.csv", index=False, encoding="utf-8")

    # 2. 官方新车指导价目录（全量 1,711 条，仅 ~75 KB）
    df_cat.to_csv(STATIC_DATA_DIR / "lab_catalog_msrp.csv", index=False, encoding="utf-8")

    # 3. 供 Pyodide 统计建模和画图直接使用的清洗终样分层抽样（3,000 条，~260 KB，精度高度逼近全量 13,775 条）
    clean_idx = []
    for (_, _), grp in df_clean.groupby(["energy_type", "car_age_years"]):
        clean_idx.extend(grp.sample(n=min(len(grp), 135), random_state=42).index.tolist())
    lab_clean = df_clean.loc[sorted(set(clean_idx)), [
        "listing_id", "energy_type", "energy_label_cn", "brand_cn", "brand_camp",
        "model_display", "model_year", "car_age_years", "mileage_wan_km", "annual_mileage",
        "base_price_jpy_wan", "msrp_jpy_wan", "price_cny_wan", "msrp_cny_wan",
        "retention_rate_pct", "price_tier", "prefecture"
    ]].copy()
    lab_clean.to_csv(STATIC_DATA_DIR / "lab_clean_cars.csv", index=False, encoding="utf-8")

    # 4. 供 HTML 解析教学 Cell 使用的真实结构 HTML 片段（取自真实爬取的 6 条代表车源）
    demo_rows = df_raw.dropna(subset=["mileage_wan_km", "base_price_jpy_wan"]).groupby("energy_type").head(2)
    html_cards = []
    for _, r in demo_rows.iterrows():
        html_cards.append(f"""
        <div class="cassetteWrap">
          <div class="cassetteMain">
            <div class="cassetteMain__carInfoContainer">
              <p>{r['brand_jp']}</p>
              <h3 class="cassetteMain__title"><a href="/usedcar/detail/{r['listing_id']}/index.html">{r['model_jp']}\xa0{r['full_title'][:42]}</a></h3>
            </div>
            <div class="basePrice"><span class="basePrice__content">{r['base_price_jpy_wan']} 万円</span></div>
            <div class="totalPrice"><span class="totalPrice__content">{r['total_price_jpy_wan']} 万円</span></div>
            <dl class="specList">
              <dt class="specList__title">年式</dt><dd class="specList__data">{int(r['model_year'])}</dd>
              <dt class="specList__title">走行距離</dt><dd class="specList__data">{r['mileage_wan_km']}万km</dd>
              <dt class="specList__title">修復歴</dt><dd class="specList__data">{r['repair_history']}</dd>
            </dl>
          </div>
          <div class="cassetteSub__area"><p>{r['prefecture'] or '東京都'}</p><p>{r['city'] or '中央区'}</p></div>
        </div>""")
    sample_html = "<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>\n" + "\n".join(html_cards) + "\n</body></html>"
    (STATIC_DATA_DIR / "sample_listing_page.html").write_text(sample_html, encoding="utf-8")

    # 5. 静态回退 JSON（用于 GitHub Pages 无 Flask 后端时的完整看板运行）
    analysis_data = json.loads((DATA_DIR / "analysis_results.json").read_text(encoding="utf-8"))
    (STATIC_DATA_DIR / "analysis_results.json").write_text(json.dumps(analysis_data, ensure_ascii=False), encoding="utf-8")

    # 品牌列表 + 1-8年品牌实证曲线全表（供静态双品牌 PK）
    brands_meta = []
    brand_curves = {}
    for brand, grp in df_clean.groupby("brand_cn"):
        if len(grp) < 30:
            continue
        by_age = grp.groupby("car_age_years")["retention_rate_pct"].agg(["mean", "count"])
        curve = [round(float(by_age.loc[y, "mean"]), 1) if (y in by_age.index and by_age.loc[y, "count"] >= 2) else None for y in range(1, 9)]
        counts = [int(by_age.loc[y, "count"]) if y in by_age.index else 0 for y in range(1, 9)]
        brands_meta.append({"brand_cn": str(brand), "cnt": int(len(grp)), "avg_rate": round(float(grp["retention_rate_pct"].mean()), 1)})
        brand_curves[str(brand)] = {
            "name": str(brand),
            "count": int(len(grp)),
            "avg_rate": round(float(grp["retention_rate_pct"].mean()), 1),
            "avg_msrp": round(float(grp["msrp_cny_wan"].mean()), 1),
            "avg_mileage": round(float(grp["mileage_wan_km"].mean()), 2),
            "bev_pct": round(float((grp["energy_type"] == "BEV").mean() * 100.0), 1),
            "curve": curve,
            "counts": counts,
        }
    brands_meta.sort(key=lambda x: x["cnt"], reverse=True)
    (STATIC_DATA_DIR / "brands_static.json").write_text(
        json.dumps({"list": brands_meta, "curves": brand_curves}, ensure_ascii=False), encoding="utf-8"
    )

    # 精选 600 条代表样本供 GitHub Pages 静态车源表检索
    stat_samples = (
        df_clean.groupby(["energy_type", "price_tier"], group_keys=False)
        .apply(lambda g: g.sample(n=min(len(g), 70), random_state=42))
        .reset_index(drop=True)
    )
    sample_cols = [
        "listing_id", "energy_type", "energy_label_cn", "brand_cn", "model_display",
        "model_year", "car_age_years", "mileage_wan_km", "base_price_jpy_wan", "msrp_jpy_wan",
        "price_cny_wan", "msrp_cny_wan", "retention_rate_pct", "price_tier", "prefecture", "detail_url"
    ]
    (STATIC_DATA_DIR / "samples_static.json").write_text(
        json.dumps(stat_samples[sample_cols].to_dict(orient="records"), ensure_ascii=False), encoding="utf-8"
    )

    print(f"[Lab Assets] lab_raw_cars.csv: {len(lab_raw):,} rows | lab_clean_cars.csv: {len(lab_clean):,} rows | lab_catalog_msrp.csv: {len(df_cat):,} rows")


def download_codemirror() -> None:
    base = "https://cdn.jsdelivr.net/npm/codemirror@5.65.18/"
    files = {
        "codemirror.min.css": "lib/codemirror.min.css",
        "codemirror.min.js": "lib/codemirror.min.js",
        "python.min.js": "mode/python/python.min.js",
        "matchbrackets.min.js": "addon/edit/matchbrackets.min.js",
    }
    for local_name, remote_rel in files.items():
        dst = CM_DIR / local_name
        if not dst.exists():
            urllib.request.urlretrieve(base + remote_rel, dst)
    print("[Lab Assets] Local CodeMirror 5 bundle ready:", [p.name for p in sorted(CM_DIR.iterdir())])


if __name__ == "__main__":
    export_static_data()
    download_codemirror()
