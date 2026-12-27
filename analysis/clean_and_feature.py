# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段二：数据清洗、官方新车指导价对齐与特征工程 (clean_and_feature.py)

流程：
1. 读取 SQLite raw_listings 与 catalog_msrp 官方指导价目录
2. 完整记录清洗漏斗：去重 -> 缺失/越界过滤 -> 剔除事故修复车 -> 新车指导价对齐 -> 保值率计算 -> 分组 IQR 离群点过滤
3. 构造分析特征：保值率(%)、车龄、年均里程、人民币参考价格带、品牌阵营、中文化展示车型名
4. 写入 SQLite clean_listings 表，导出 data/clean_used_cars.csv 与 data/cleaning_audit.json
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "used_cars.db"

# 汇率参考基准（用于页面与报告的人民币价格带分组；核心指标“保值率”为同币种比值，不受汇率波动影响）
JPY_TO_CNY_RATE = 0.0465  # 100 日元 ≈ 4.65 人民币

# 针对直销/目录未标“新車時価格”的典型纯电/热门车型的官方发布参考指导价（万円，透明留档）
SUPPLEMENTARY_MSRP_JPY_WAN: Dict[str, float] = {
    "モデル3": 565.0,
    "モデルY": 585.0,
    "モデルS": 1296.0,
    "モデルX": 1446.0,
    "サクラ": 265.0,
    "リーフ": 425.0,
    "アリア": 665.0,
    "eKクロスEV": 262.0,
    "ミニキャブ・ミーブ": 248.0,
    "ミニキャブEV": 245.0,
    "bZ4X": 575.0,
    "ソルテラ": 627.0,
    "UX": 540.0,
    "RZ": 880.0,
    "Honda e": 495.0,
    "N-VAN e:": 265.0,
    "MX-30": 451.0,
    "ID.4": 580.0,
    "ID.Buzz": 890.0,
    "タイカン": 1480.0,
    "マカン": 980.0,
    "EQA": 771.0,
    "EQB": 811.0,
    "EQC": 990.0,
    "EQE": 1250.0,
    "EQS": 1580.0,
    "i3": 575.0,
    "i4": 815.0,
    "iX": 1150.0,
    "iX1": 668.0,
    "iX2": 742.0,
    "iX3": 862.0,
    "i5": 998.0,
    "i7": 1670.0,
    "e-tron": 980.0,
    "Q4 e-tron": 710.0,
    "Q4スポーツバックe-tron": 738.0,
    "Q8 e-tron": 1150.0,
    "EX30": 559.0,
    "XC40": 620.0,
    "C40": 699.0,
    "アイオニック5": 545.0,
    "コナ": 450.0,
    "インスター": 320.0,
    "BYDドルフィン": 363.0,
    "ドルフィン": 363.0,
    "BYD ATTO 3": 450.0,
    "ATTO 3": 450.0,
    "BYDシール": 528.0,
    "シール": 528.0,
    "BYDシーライオン7": 510.0,
    "500e": 465.0,
    "アバルト500e": 615.0,
    "e-208": 445.0,
    "e-2008": 485.0,
    "e-C4": 485.0,
    "アベンジャー": 580.0,
    "Iペイス": 1050.0,
    "ミニ": 445.0,
    "ミニクロスオーバー": 510.0,
    "カントリーマン": 595.0,
    "エースマン": 515.0,
    "プリウス": 345.0,
    "プリウスPHV": 395.0,
    "プリウスα": 305.0,
    "アクア": 235.0,
    "ヤリス": 215.0,
    "ヤリスクロス": 260.0,
    "カローラ": 255.0,
    "カローラツーリング": 265.0,
    "カローラクロス": 295.0,
    "カローラスポーツ": 268.0,
    "カムリ": 415.0,
    "クラウン": 585.0,
    "ハリアー": 420.0,
    "RAV4": 395.0,
    "アルファード": 585.0,
    "ヴェルファイア": 625.0,
    "ノア": 340.0,
    "ヴォクシー": 355.0,
    "シエンタ": 255.0,
    "C-HR": 295.0,
    "ルーミー": 185.0,
    "ライズ": 205.0,
    "ランドクルーザープラド": 455.0,
    "ランドクルーザー": 685.0,
    "ハイエースバン": 325.0,
    "N-BOX": 185.0,
    "N-BOXカスタム": 205.0,
    "N-WGN": 158.0,
    "N-ONE": 182.0,
    "フィット": 215.0,
    "フリード": 275.0,
    "ヴェゼル": 305.0,
    "ステップワゴン": 345.0,
    "シビック": 365.0,
    "オデッセイ": 435.0,
    "ZR-V": 385.0,
    "ノート": 245.0,
    "ノートオーラ": 290.0,
    "セレナ": 345.0,
    "エクストレイル": 405.0,
    "キックス": 305.0,
    "ルークス": 195.0,
    "デイズ": 168.0,
    "アウトランダーPHEV": 545.0,
    "エクリプスクロス": 385.0,
    "デリカD：5": 435.0,
    "スイフト": 195.0,
    "ハスラー": 168.0,
    "スペーシア": 178.0,
    "スペーシアカスタム": 202.0,
    "ジムニー": 190.0,
    "ジムニーシエラ": 215.0,
    "ソリオ": 208.0,
    "ワゴンR": 148.0,
    "タント": 178.0,
    "ムーヴキャンバス": 175.0,
    "タフト": 162.0,
    "ロッキー": 205.0,
    "CX-5": 355.0,
    "CX-30": 305.0,
    "CX-60": 455.0,
    "MAZDA3ファストバック": 295.0,
    "MAZDA2": 195.0,
    "ロードスター": 335.0,
    "フォレスター": 365.0,
    "レヴォーグ": 395.0,
    "インプレッサスポーツ": 255.0,
    "クロストレック": 325.0,
    "3シリーズ": 665.0,
    "5シリーズ": 850.0,
    "1シリーズ": 465.0,
    "X1": 560.0,
    "X3": 765.0,
    "Cクラス": 695.0,
    "Eクラス": 885.0,
    "Aクラス": 495.0,
    "CLAクラス": 575.0,
    "GLAクラス": 585.0,
    "GLB": 645.0,
    "GLC": 815.0,
    "A3スポーツバック": 435.0,
    "A4": 625.0,
    "Q2": 455.0,
    "Q3": 545.0,
    "Q5": 745.0,
    "ゴルフ": 415.0,
    "ポロ": 345.0,
    "T-Cross": 355.0,
    "T-Roc": 445.0,
    "ティグアン": 515.0,
    "NX": 565.0,
    "RX": 735.0,
    "IS": 545.0,
    "ES": 625.0,
    "LBX": 480.0,
}

# 高频日文车型名 -> 中文标准展示名（兼顾可读性与原车型识别）
MODEL_CN_MAP: Dict[str, str] = {
    "リーフ": "聆风 Leaf",
    "サクラ": "樱花 Sakura EV",
    "アリア": "艾睿雅 Ariya",
    "モデル3": "Model 3",
    "モデルY": "Model Y",
    "モデルS": "Model S",
    "モデルX": "Model X",
    "BYDドルフィン": "海豚 Dolphin",
    "ドルフィン": "海豚 Dolphin",
    "BYD ATTO 3": "元PLUS (ATTO 3)",
    "ATTO 3": "元PLUS (ATTO 3)",
    "BYDシール": "海豹 Seal",
    "シール": "海豹 Seal",
    "bZ4X": "bZ4X",
    "ソルテラ": "Solterra EV",
    "eKクロスEV": "eK Cross EV",
    "プリウス": "普锐斯 Prius",
    "プリウスPHV": "普锐斯 PHEV",
    "アクア": "Aqua 混动",
    "ヤリス": "雅力士 Yaris",
    "ヤリスクロス": "雅力士 Cross",
    "カローラ": "卡罗拉 Corolla",
    "カローラクロス": "卡罗拉锐放",
    "カローラツーリング": "卡罗拉旅行版",
    "カムリ": "凯美瑞 Camry",
    "クラウン": "皇冠 Crown",
    "ハリアー": "凌放 Harrier",
    "RAV4": "荣放 RAV4",
    "アルファード": "埃尔法 Alphard",
    "ヴェルファイア": "威尔法 Vellfire",
    "ノア": "Noah MPV",
    "ヴォクシー": "Voxy MPV",
    "シエンタ": "Sienta",
    "ランドクルーザープラド": "普拉多 Prado",
    "フィット": "飞度 Fit",
    "フリード": "Freed",
    "ヴェゼル": "缤智 Vezel",
    "ステップワゴン": "Stepwgn",
    "シビック": "思域 Civic",
    "オデッセイ": "奥德赛 Odyssey",
    "N-BOX": "N-BOX",
    "ノート": "Note 混动",
    "ノートオーラ": "Note Aura",
    "セレナ": "Serena",
    "エクストレイル": "奇骏 X-Trail",
    "キックス": "劲客 Kicks",
    "アウトランダーPHEV": "欧蓝德 PHEV",
    "スイフト": "雨燕 Swift",
    "ジムニー": "吉姆尼 Jimny",
    "フォレスター": "森林人 Forester",
    "レヴォーグ": "力狮旅行 Levorg",
    "CX-5": "马自达 CX-5",
    "CX-30": "马自达 CX-30",
    "3シリーズ": "宝马 3系",
    "5シリーズ": "宝马 5系",
    "1シリーズ": "宝马 1系",
    "X1": "宝马 X1",
    "X3": "宝马 X3",
    "i3": "宝马 i3",
    "i4": "宝马 i4",
    "iX": "宝马 iX",
    "iX1": "宝马 iX1",
    "iX3": "宝马 iX3",
    "Cクラス": "奔驰 C级",
    "Eクラス": "奔驰 E级",
    "Aクラス": "奔驰 A级",
    "GLAクラス": "奔驰 GLA",
    "GLB": "奔驰 GLB",
    "GLC": "奔驰 GLC",
    "EQA": "奔驰 EQA",
    "EQB": "奔驰 EQB",
    "EQE": "奔驰 EQE",
    "EQS": "奔驰 EQS",
    "A3スポーツバック": "奥迪 A3",
    "A4": "奥迪 A4",
    "Q3": "奥迪 Q3",
    "Q4 e-tron": "奥迪 Q4 e-tron",
    "e-tron": "奥迪 e-tron",
    "タイカン": "保时捷 Taycan",
    "マカン": "保时捷 Macan",
    "ゴルフ": "大众 高尔夫",
    "ポロ": "大众 Polo",
    "ID.4": "大众 ID.4",
    "XC40": "沃尔沃 XC40",
    "EX30": "沃尔沃 EX30",
    "C40": "沃尔沃 C40",
    "UX": "雷克萨斯 UX",
    "NX": "雷克萨斯 NX",
    "RX": "雷克萨斯 RX",
    "アイオニック5": "现代 IONIQ 5",
    "500e": "菲亚特 500e",
    "e-208": "标致 e-208",
    "e-2008": "标致 e-2008",
    "ミニ": "MINI 电动/燃油",
}

JAPANESE_BRANDS = {"丰田", "日产", "本田", "雷克萨斯", "马自达", "斯巴鲁", "三菱", "铃木", "大发"}
GERMAN_LUXURY = {"奔驰", "宝马", "奥迪", "保时捷", "大众", "MINI", "smart"}
NEV_PIONEERS = {"特斯拉", "比亚迪", "现代"}


def norm_key(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", str(text)).upper()
    s = re.sub(r"[\s・\-_/()（）]+", "", s)
    return s


def build_msrp_lookup(df_cat: pd.DataFrame) -> Tuple[Dict[Tuple[str, str], float], Dict[str, float]]:
    exact_map: Dict[Tuple[str, str], float] = {}
    model_only_map: Dict[str, float] = {}

    valid_cat = df_cat.dropna(subset=["msrp_mid_jpy_wan"]).copy()
    for _, row in valid_cat.iterrows():
        b_key = norm_key(row["brand_cn"])
        m_key = norm_key(row["model_jp"])
        val = float(row["msrp_mid_jpy_wan"])
        if val <= 50:
            continue
        exact_map[(b_key, m_key)] = val
        if m_key not in model_only_map:
            model_only_map[m_key] = val

    return exact_map, model_only_map


def match_msrp(
    brand_cn: str,
    model_jp: str,
    exact_map: Dict[Tuple[str, str], float],
    model_only_map: Dict[str, float],
    supp_norm: Dict[str, float],
) -> Tuple[Optional[float], str]:
    bk = norm_key(brand_cn)
    mk = norm_key(model_jp)

    # 1) 精确匹配爬虫采集的官方目录 (brand + model)
    if (bk, mk) in exact_map:
        return exact_map[(bk, mk)], "catalog_exact"

    # 2) 目录车型名前缀/包含模糊匹配（同品牌优先）
    if len(mk) >= 2:
        candidates = []
        for (cb, cm), val in exact_map.items():
            if cb == bk and (mk in cm or cm in mk):
                candidates.append((abs(len(cm) - len(mk)), val))
        if candidates:
            candidates.sort(key=lambda x: x[0])
            return candidates[0][1], "catalog_fuzzy"

    # 3) 目录跨品牌精确车型名匹配
    if mk in model_only_map:
        return model_only_map[mk], "catalog_model"

    # 4) 官方公布直销/补充指导价表（主要用于特斯拉等目录页不标价车型）
    if mk in supp_norm:
        return supp_norm[mk], "official_supp"
    for sk, sval in supp_norm.items():
        if len(sk) >= 3 and (sk in mk or mk in sk):
            return sval, "official_supp"

    return None, "unmatched"


def classify_brand_camp(brand_cn: str) -> str:
    if brand_cn in JAPANESE_BRANDS:
        return "日系主流"
    if brand_cn in GERMAN_LUXURY:
        return "德系与欧陆豪华"
    if brand_cn in NEV_PIONEERS:
        return "纯电先驱与新势力"
    return "欧美及其他"


def classify_price_tier(msrp_cny_wan: float) -> str:
    if msrp_cny_wan < 15.0:
        return "经济代步 (<15万)"
    if msrp_cny_wan <= 30.0:
        return "中端主流 (15-30万)"
    return "豪华高端 (30万+)"


def get_model_display(brand_cn: str, model_jp: str) -> str:
    if model_jp in MODEL_CN_MAP:
        cn = MODEL_CN_MAP[model_jp]
        return cn if cn.startswith(brand_cn) else f"{brand_cn} {cn}"
    return f"{brand_cn} {model_jp}"


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    df_raw = pd.read_sql_query("SELECT * FROM raw_listings", conn)
    df_cat = pd.read_sql_query("SELECT * FROM catalog_msrp", conn)

    audit: Dict[str, object] = {
        "catalog_models_crawled": int(len(df_cat)),
        "catalog_with_msrp": int(df_cat["msrp_mid_jpy_wan"].notna().sum()),
        "step0_raw_crawled": int(len(df_raw)),
    }

    print(f"[Clean] 原始爬虫记录总数: {len(df_raw):,} 条 | 官方指导价目录: {len(df_cat):,} 个车系")

    # Step 1: 去重 + 基础有效性过滤
    df = df_raw.drop_duplicates(subset=["listing_id"]).copy()
    df = df[
        df["model_year"].between(2018, 2025)
        & df["base_price_jpy_wan"].between(15.0, 3500.0)
        & df["mileage_wan_km"].notna()
        & df["mileage_wan_km"].between(0.01, 35.0)
    ].copy()
    audit["step1_valid_fields"] = int(len(df))
    print(f"  -> Step 1 基础字段有效过滤后: {len(df):,} 条")

    # Step 2: 剔除事故修复车 (修復歴 == 'あり')
    n_repair = int((df["repair_history"] == "あり").sum())
    df = df[df["repair_history"] != "あり"].copy()
    audit["step2_removed_accident_cars"] = n_repair
    audit["step2_after_no_accident"] = int(len(df))
    print(f"  -> Step 2 剔除事故修复车 ({n_repair} 条) 后: {len(df):,} 条")

    # Step 3: 官方新车指导价对齐
    exact_map, model_only_map = build_msrp_lookup(df_cat)
    supp_norm = {norm_key(k): v for k, v in SUPPLEMENTARY_MSRP_JPY_WAN.items()}

    matched_prices = []
    matched_sources = []
    for b_cn, m_jp in zip(df["brand_cn"], df["model_jp"]):
        val, src = match_msrp(b_cn, m_jp, exact_map, model_only_map, supp_norm)
        matched_prices.append(val)
        matched_sources.append(src)

    df["msrp_jpy_wan"] = matched_prices
    df["msrp_source"] = matched_sources
    msrp_src_counts = df["msrp_source"].value_counts().to_dict()
    audit["msrp_match_breakdown"] = {k: int(v) for k, v in msrp_src_counts.items()}

    df = df[df["msrp_jpy_wan"].notna() & (df["msrp_jpy_wan"] >= 80.0)].copy()
    audit["step3_after_msrp_match"] = int(len(df))
    print(f"  -> Step 3 官方指导价对齐后: {len(df):,} 条 (匹配来源: {msrp_src_counts})")

    # Step 4: 计算核心指标：保值率 (%) = 二手车辆本体价 / 新车官方指导价 × 100%
    df["retention_rate_pct"] = (df["base_price_jpy_wan"] / df["msrp_jpy_wan"] * 100.0).round(2)
    df = df[df["retention_rate_pct"].between(10.0, 112.0)].copy()
    audit["step4_after_ratio_bounds"] = int(len(df))

    # Step 5: 分组 IQR 异常值过滤（按 energy_type × car_age_years，矢量化实现）
    before_iqr = len(df)
    grp_key = ["energy_type", "car_age_years"]
    q1_s = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.25))
    q3_s = df.groupby(grp_key)["retention_rate_pct"].transform(lambda s: s.quantile(0.75))
    iqr_s = q3_s - q1_s
    low_s = np.maximum(10.0, q1_s - 1.5 * iqr_s)
    high_s = np.minimum(110.0, q3_s + 1.5 * iqr_s)
    df = df[df["retention_rate_pct"].between(low_s, high_s)].reset_index(drop=True)
    audit["step5_iqr_removed"] = int(before_iqr - len(df))
    audit["step5_final_clean"] = int(len(df))
    print(f"  -> Step 5 分组 IQR 离群点剔除 ({before_iqr - len(df)} 条) 后最终样本: {len(df):,} 条")

    # Step 6: 特征工程
    label_map = {"ICE": "燃油车", "HEV_PHEV": "混动/插混", "BEV": "纯电车"}
    df["energy_label_cn"] = df["energy_type"].map(label_map)
    df["brand_camp"] = df["brand_cn"].map(classify_brand_camp)
    df["model_display"] = [get_model_display(b, m) for b, m in zip(df["brand_cn"], df["model_jp"])]
    df["annual_mileage"] = (df["mileage_wan_km"] / df["car_age_years"].clip(lower=1)).round(3)
    df["price_cny_wan"] = (df["base_price_jpy_wan"] * JPY_TO_CNY_RATE).round(2)
    df["msrp_cny_wan"] = (df["msrp_jpy_wan"] * JPY_TO_CNY_RATE).round(2)
    df["price_tier"] = df["msrp_cny_wan"].map(classify_price_tier)

    cols = [
        "listing_id", "source_platform", "energy_type", "energy_label_cn",
        "brand_jp", "brand_cn", "brand_camp", "model_jp", "model_display", "full_title",
        "model_year", "car_age_years", "mileage_wan_km", "annual_mileage",
        "base_price_jpy_wan", "total_price_jpy_wan", "msrp_jpy_wan",
        "price_cny_wan", "msrp_cny_wan", "retention_rate_pct", "price_tier",
        "repair_history", "prefecture", "city", "detail_url"
    ]
    df_clean = df[cols].copy()

    # 写入 SQLite clean_listings 表 + 导出 CSV
    conn.execute("DELETE FROM clean_listings")
    df_clean.to_sql("clean_listings", conn, if_exists="append", index=False)
    conn.commit()
    conn.close()

    df_clean.to_csv(DATA_DIR / "clean_used_cars.csv", index=False, encoding="utf-8-sig")

    audit["energy_counts_clean"] = {k: int(v) for k, v in df_clean["energy_type"].value_counts().items()}
    audit["age_counts_clean"] = {str(k): int(v) for k, v in df_clean["car_age_years"].value_counts().sort_index().items()}
    audit["tier_counts_clean"] = {k: int(v) for k, v in df_clean["price_tier"].value_counts().items()}
    audit["fx_rate_100jpy_to_cny"] = round(JPY_TO_CNY_RATE * 100, 2)

    (DATA_DIR / "cleaning_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ 阶段二清洗完成汇总 ================")
    print(f"最终高质量清洗样本: {len(df_clean):,} 条")
    print("能源类型分布:\n" + df_clean["energy_label_cn"].value_counts().to_string())
    print("\n价格带分布:\n" + df_clean["price_tier"].value_counts().to_string())
    print("\n各能源平均保值率 (%):\n" + df_clean.groupby("energy_label_cn")["retention_rate_pct"].agg(["count", "mean", "median", "std"]).round(2).to_string())
    print("====================================================")


if __name__ == "__main__":
    main()
