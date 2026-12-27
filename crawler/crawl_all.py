# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段一：网络爬虫采集模块 (crawl_all.py)

功能：
1. 采集 Recruit CarSensor 官方车型目录（/catalog/<brand>/），获取各品牌车系的官方新车指导价（新車時価格）
2. 按「动力类型 (FUEL=1 燃油 / FUEL=3 混动插混 / FUEL=4 纯电) × 车龄年式 (2018-2025, 对应 1-8 年车龄)」
   分层分页采集 >= 15,000 条真实在售二手车挂牌记录
3. 礼貌限速、断点续爬、自动去重写入 SQLite (data/used_cars.db) 并同步导出 CSV
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import random
import re
import sqlite3
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
from bs4 import BeautifulSoup

# 确保 Windows 终端 UTF-8 输出不乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "used_cars.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
CHECKPOINT_PATH = DATA_DIR / "crawl_checkpoint.json"

BASE_URL = "https://www.carsensor.net"
CURRENT_YEAR = 2026  # 数据采集基准年（对应 2025=1年车龄 ... 2018=8年车龄）

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
]

# 主要在售品牌目录（涵盖燃油、混动/插混、纯电全生态）
CATALOG_BRANDS: List[Tuple[str, str]] = [
    ("toyota", "丰田"),
    ("nissan", "日产"),
    ("honda", "本田"),
    ("lexus", "雷克萨斯"),
    ("mazda", "马自达"),
    ("subaru", "斯巴鲁"),
    ("mitsubishi", "三菱"),
    ("suzuki", "铃木"),
    ("daihatsu", "大发"),
    ("mercedes-benz", "奔驰"),
    ("bmw", "宝马"),
    ("audi", "奥迪"),
    ("volkswagen", "大众"),
    ("porsche", "保时捷"),
    ("volvo", "沃尔沃"),
    ("mini", "MINI"),
    ("tesla", "特斯拉"),
    ("byd", "比亚迪"),
    ("hyundai", "现代"),
    ("peugeot", "标致"),
    ("renault", "雷诺"),
    ("citroen", "雪铁龙"),
    ("fiat", "菲亚特"),
    ("abarth", "阿巴斯"),
    ("alfa_romeo", "阿尔法·罗密欧"),
    ("jeep", "Jeep"),
    ("landrover", "路虎"),
    ("jaguar", "捷豹"),
    ("smart", "smart"),
    ("mercedes-amg", "奔驰AMG"),
    ("mercedes-eq", "奔驰EQ"),
    ("bmw_i", "宝马i"),
]

# 日文品牌名 -> 标准中文品牌名映射表
BRAND_JP_TO_CN: Dict[str, str] = {
    "トヨタ": "丰田",
    "日産": "日产",
    "ホンダ": "本田",
    "レクサス": "雷克萨斯",
    "マツダ": "马自达",
    "スバル": "斯巴鲁",
    "三菱": "三菱",
    "スズキ": "铃木",
    "ダイハツ": "大发",
    "メルセデス・ベンツ": "奔驰",
    "メルセデスＡＭＧ": "奔驰",
    "メルセデスAMG": "奔驰",
    "メルセデス・マイバッハ": "奔驰",
    "メルセデスＥＱ": "奔驰",
    "ＢＭＷ": "宝马",
    "BMW": "宝马",
    "ＢＭＷアルピナ": "宝马",
    "アウディ": "奥迪",
    "フォルクスワーゲン": "大众",
    "ポルシェ": "保时捷",
    "ボルボ": "沃尔沃",
    "ミニ": "MINI",
    "テスラ": "特斯拉",
    "ＢＹＤ": "比亚迪",
    "BYD": "比亚迪",
    "ヒョンデ": "现代",
    "ヒュンダイ": "现代",
    "プジョー": "标致",
    "ルノー": "雷诺",
    "シトロエン": "雪铁龙",
    "フィアット": "菲亚特",
    "アバルト": "阿巴斯",
    "アルファ　ロメオ": "阿尔法·罗密欧",
    "アルファロメオ": "阿尔法·罗密欧",
    "ジープ": "Jeep",
    "ランドローバー": "路虎",
    "ジャガー": "捷豹",
    "スマート": "smart",
    "光岡自動車": "光冈",
    "いすゞ": "五十铃",
    "ＤＳオートモビル": "DS",
    "マセラティ": "玛莎拉蒂",
    "フェラーリ": "法拉利",
    "ランボルギーニ": "兰博基ニ",
    "ベントレー": "宾利",
    "ロールスロイス": "劳斯莱斯",
    "アストンマーティン": "阿斯顿·马丁",
    "キャデラック": "凯迪拉克",
    "シボレー": "雪佛兰",
    "フォード": "福特",
    "ダッジ": "道奇",
    "クライスラー": "克莱斯勒",
    "リンカーン": "林肯",
    "テスラモーターズ": "特斯拉",
}

# 分层采集计划: (fuel_code, energy_type, energy_sub, max_pages_per_year)
# 8 个车龄年份 (2018-2025):
# - FUEL=1 (汽油 ICE): 8 * 24 页 * 30 = ~5,760 条
# - FUEL=3 (混动/插混 HEV/PHEV): 8 * 22 页 * 30 = ~5,280 条
# - FUEL=4 (纯电 BEV): 8 * 最多 32 页 * 30 = ~5,200+ 条 (全量覆盖 2018-2025 存量纯电)
STRATIFIED_PLAN = [
    (1, "ICE", "汽油燃油", 24),
    (3, "HEV_PHEV", "混动/插混", 22),
    (4, "BEV", "纯电动", 32),
]

TARGET_YEARS = [2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018]

db_lock = threading.Lock()
ckpt_lock = threading.Lock()
local_session = threading.local()


def get_session() -> requests.Session:
    if not hasattr(local_session, "session"):
        s = requests.Session()
        s.headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "ja,zh-CN;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        })
        local_session.session = s
    return local_session.session


def fetch_html(url: str, retries: int = 3) -> Optional[str]:
    sess = get_session()
    for attempt in range(retries):
        try:
            headers = {"User-Agent": random.choice(USER_AGENTS)}
            resp = sess.get(url, headers=headers, timeout=14)
            if resp.status_code == 404:
                return None
            if resp.status_code == 200:
                resp.encoding = "utf-8"
                return resp.text
            time.sleep(1.2 * (attempt + 1))
        except Exception:
            time.sleep(1.5 * (attempt + 1))
    return None


def init_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.commit()
    return conn


def load_checkpoint() -> dict:
    if CHECKPOINT_PATH.exists():
        try:
            return json.loads(CHECKPOINT_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"catalog_done": False, "completed_tasks": []}


def save_checkpoint(ckpt: dict) -> None:
    with ckpt_lock:
        CHECKPOINT_PATH.write_text(json.dumps(ckpt, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_brand_cn(brand_jp: str) -> str:
    b = brand_jp.strip()
    if b in BRAND_JP_TO_CN:
        return BRAND_JP_TO_CN[b]
    b_clean = b.replace("\u3000", " ").replace("・", "").strip()
    for k, v in BRAND_JP_TO_CN.items():
        if k.replace("・", "") == b_clean:
            return v
    return b


def parse_price_wan(text: str) -> Optional[float]:
    if not text:
        return None
    cleaned = re.sub(r"\s+", "", text).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*万", cleaned)
    if m:
        return float(m.group(1))
    return None


def parse_mileage_wan(text: str) -> Optional[float]:
    if not text:
        return None
    cleaned = re.sub(r"\s+", "", text).replace(",", "")
    m_wan = re.search(r"(\d+(?:\.\d+)?)\s*万\s*km", cleaned, re.I)
    if m_wan:
        return float(m_wan.group(1))
    m_km = re.search(r"(\d+(?:\.\d+)?)\s*km", cleaned, re.I)
    if m_km:
        return round(float(m_km.group(1)) / 10000.0, 4)
    return None


def parse_year(text: str) -> Optional[int]:
    m = re.search(r"(20\d{2}|19\d{2})", text or "")
    return int(m.group(1)) if m else None


def parse_displacement(text: str) -> Optional[int]:
    m = re.search(r"(\d{3,4})\s*CC", text or "", re.I)
    return int(m.group(1)) if m else None


# =============================================================================
# Part A: 采集官方新车指导价目录 (/catalog/<brand>/)
# =============================================================================
def crawl_brand_catalog(brand_slug: str, brand_cn: str) -> List[tuple]:
    rows: List[tuple] = []
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for page in range(1, 16):
        url = f"{BASE_URL}/catalog/{brand_slug}/" if page == 1 else f"{BASE_URL}/catalog/{brand_slug}/page{page}/"
        html = fetch_html(url)
        if not html:
            break
        soup = BeautifulSoup(html, "lxml")
        items = soup.select(".shashuListItem")
        if not items:
            break

        found_on_page = 0
        for item in items:
            # 车型名与链接
            a_tag = item.select_one("a[href*='/catalog/']")
            href = a_tag.get("href", "") if a_tag else ""
            if href and not href.startswith("http"):
                href = BASE_URL + href

            tokens = [t.strip() for t in item.stripped_strings if t.strip()]
            if len(tokens) < 3:
                continue

            brand_jp = tokens[0]
            # 跳过“現行”等状态标签，定位车型名
            model_jp = tokens[2] if tokens[1] in ("現行", "生産終了", "新型") else tokens[1]

            # 解析“中古車平均価格”和“新車時価格”
            full_str = " ".join(tokens)
            used_avg = None
            m_used = re.search(r"中古車平均価格\s*(\d+(?:\.\d+)?)\s*万円", full_str)
            if m_used:
                used_avg = float(m_used.group(1))

            msrp_min = msrp_max = msrp_mid = None
            m_range = re.search(r"新車時価格\s*(\d+(?:\.\d+)?)\s*万円\s*[-～~]\s*(\d+(?:\.\d+)?)\s*万円", full_str)
            if m_range:
                msrp_min = float(m_range.group(1))
                msrp_max = float(m_range.group(2))
                msrp_mid = round((msrp_min + msrp_max) / 2.0, 2)
            else:
                m_single = re.search(r"新車時価格\s*(\d+(?:\.\d+)?)\s*万円", full_str)
                if m_single:
                    msrp_min = msrp_max = msrp_mid = float(m_single.group(1))

            rows.append((
                brand_slug, brand_jp, brand_cn, model_jp, None,
                msrp_min, msrp_max, msrp_mid, used_avg, href, now_str
            ))
            found_on_page += 1

        # 检查是否存在下一页
        next_pat = f"/catalog/{brand_slug}/page{page + 1}/"
        if next_pat not in html or found_on_page == 0:
            break
        time.sleep(random.uniform(0.25, 0.55))

    return rows


def run_catalog_crawl(conn: sqlite3.Connection, ckpt: dict) -> None:
    if ckpt.get("catalog_done"):
        cnt = conn.execute("SELECT COUNT(*) FROM catalog_msrp").fetchone()[0]
        print(f"[Catalog] 已跳过（断点记录已完成，库内现有 {cnt} 条官方指导价目录）")
        return

    print(f"[Catalog] 开始采集 {len(CATALOG_BRANDS)} 个品牌官方新车指导价目录...")
    total_inserted = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(crawl_brand_catalog, slug, cn): (slug, cn)
            for slug, cn in CATALOG_BRANDS
        }
        for fut in concurrent.futures.as_completed(futures):
            slug, cn = futures[fut]
            try:
                rows = fut.result()
                if rows:
                    with db_lock:
                        conn.executemany(
                            """
                            INSERT OR REPLACE INTO catalog_msrp
                            (brand_slug, brand_jp, brand_cn, model_jp, model_cn,
                             msrp_min_jpy_wan, msrp_max_jpy_wan, msrp_mid_jpy_wan,
                             used_avg_jpy_wan, catalog_url, crawled_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            rows,
                        )
                        conn.commit()
                    valid_msrp = sum(1 for r in rows if r[7] is not None)
                    total_inserted += len(rows)
                    print(f"  ✓ [{cn:6s} / {slug:14s}] 目录车系 {len(rows):3d} 个 (含新車指導价 {valid_msrp:3d} 个)")
            except Exception as e:
                print(f"  ✗ [{cn}] 采集异常: {e}")

    ckpt["catalog_done"] = True
    save_checkpoint(ckpt)
    print(f"[Catalog] 官方指导价目录采集完成，累计入库 {total_inserted} 个车系。")


# =============================================================================
# Part B: 分层采集真实在售二手车挂牌数据 (>= 15,000 条)
# =============================================================================
def parse_listing_page(html: str, fuel_code: int, energy_type: str, energy_sub: str) -> List[tuple]:
    soup = BeautifulSoup(html, "lxml")
    wraps = soup.select(".cassetteWrap")
    if not wraps:
        wraps = soup.select(".cassetteMain")
    rows: List[tuple] = []
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for wrap in wraps:
        main = wrap.select_one(".cassetteMain") or wrap
        title_a = main.select_one(".cassetteMain__title a")
        if not title_a:
            continue
        href = title_a.get("href", "")
        m_id = re.search(r"/detail/([A-Z0-9]+)/", href)
        if not m_id:
            continue
        listing_id = m_id.group(1)
        detail_url = (BASE_URL + href) if href.startswith("/") else href

        full_title = re.sub(r"\s+", " ", title_a.get_text(" ", strip=True)).strip()
        # 品牌（cassetteMain__carInfoContainer 第一个 <p>）
        brand_el = main.select_one(".cassetteMain__carInfoContainer > p")
        brand_jp = brand_el.get_text(strip=True) if brand_el else ""
        if not brand_jp:
            continue
        brand_cn = normalize_brand_cn(brand_jp)

        # 车型名称（取标题第一个连续词段，CarSensor 以 \xa0 分隔 车型 + グレード + 卖点）
        raw_title = title_a.get_text()
        parts_nbsp = [p.strip() for p in raw_title.split("\xa0") if p.strip()]
        model_jp = parts_nbsp[0] if parts_nbsp else full_title.split(" ")[0]
        # 去掉前缀品牌重复
        if model_jp.startswith(brand_jp) and len(model_jp) > len(brand_jp):
            model_jp = model_jp[len(brand_jp):].strip()

        # 价格解析（本体价格 + 支付总额）
        base_el = main.select_one(".basePrice__content") or main.select_one(".basePrice")
        total_el = main.select_one(".totalPrice__content") or main.select_one(".totalPrice")
        base_price = parse_price_wan(base_el.get_text(" ", strip=True) if base_el else "")
        total_price = parse_price_wan(total_el.get_text(" ", strip=True) if total_el else "")
        if base_price is None and total_price is not None:
            base_price = round(total_price * 0.94, 2)
        if base_price is None:
            continue

        # 规格字典解析
        spec_map: Dict[str, str] = {}
        for dt, dd in zip(main.select(".specList__title"), main.select(".specList__data")):
            spec_map[dt.get_text(strip=True)] = dd.get_text(" ", strip=True)

        model_year = parse_year(spec_map.get("年式", ""))
        car_age = (CURRENT_YEAR - model_year) if model_year else None
        mileage_wan = parse_mileage_wan(spec_map.get("走行距離", ""))
        repair_history = spec_map.get("修復歴", "不明")
        displacement_cc = parse_displacement(spec_map.get("排気量", ""))
        transmission = spec_map.get("ミッション", "")

        # 地区解析
        area_el = wrap.select_one(".cassetteSub__area")
        prefecture = city = ""
        if area_el:
            area_parts = [p.strip() for p in area_el.stripped_strings if p.strip()]
            if len(area_parts) >= 1:
                prefecture = area_parts[0]
            if len(area_parts) >= 2:
                city = area_parts[1]

        # 细化能源子类型（区分油电混动 HEV 与插电混动 PHEV/PHV）
        sub = energy_sub
        if fuel_code == 3:
            up_title = full_title.upper()
            if any(k in up_title for k in ("PHEV", "PHV", "プラグイン", "PLUG-IN", "PRIME", "E-HYBRID", "330E", "530E", "T8", "RECHARGE")):
                sub = "插电混动"
            else:
                sub = "油电混动"

        rows.append((
            listing_id, "CarSensor", fuel_code, energy_type, sub,
            brand_jp, brand_cn, model_jp, full_title[:240],
            model_year, car_age, mileage_wan, base_price, total_price,
            repair_history, displacement_cc, transmission, prefecture, city,
            detail_url, now_str
        ))

    return rows


def crawl_year_fuel_bucket(
    conn: sqlite3.Connection,
    fuel_code: int,
    energy_type: str,
    energy_sub: str,
    year: int,
    max_pages: int,
) -> Tuple[str, int, int]:
    task_key = f"FUEL{fuel_code}_Y{year}"
    bucket_rows = 0
    pages_fetched = 0
    seen_first_ids = set()

    for page in range(1, max_pages + 1):
        url = (
            f"{BASE_URL}/usedcar/search.php?"
            f"STID=CS210610&FUEL={fuel_code}&YMIN={year}&YMAX={year}&PAGE={page}"
        )
        html = fetch_html(url)
        if not html:
            break

        rows = parse_listing_page(html, fuel_code, energy_type, energy_sub)
        if not rows:
            break

        # 防止越界后循环返回首页
        first_id = rows[0][0]
        if first_id in seen_first_ids:
            break
        seen_first_ids.add(first_id)

        with db_lock:
            conn.executemany(
                """
                INSERT OR IGNORE INTO raw_listings
                (listing_id, source_platform, fuel_code, energy_type, energy_sub,
                 brand_jp, brand_cn, model_jp, full_title,
                 model_year, car_age_years, mileage_wan_km, base_price_jpy_wan, total_price_jpy_wan,
                 repair_history, displacement_cc, transmission, prefecture, city,
                 detail_url, crawled_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()

        bucket_rows += len(rows)
        pages_fetched += 1

        # 如果本页不足 25 条，说明已是该年该能源最后一页
        if len(rows) < 25:
            break

        time.sleep(random.uniform(0.30, 0.65))

    return task_key, pages_fetched, bucket_rows


def run_listings_crawl(conn: sqlite3.Connection, ckpt: dict) -> None:
    completed = set(ckpt.get("completed_tasks", []))
    tasks = []
    for fuel_code, energy_type, energy_sub, max_pages in STRATIFIED_PLAN:
        for year in TARGET_YEARS:
            key = f"FUEL{fuel_code}_Y{year}"
            if key not in completed:
                tasks.append((fuel_code, energy_type, energy_sub, year, max_pages))

    if not tasks:
        cnt = conn.execute("SELECT COUNT(*) FROM raw_listings").fetchone()[0]
        print(f"[Listings] 所有分层采集任务均已完成，数据库现有 {cnt:,} 条唯一原始车源。")
        return

    print(f"[Listings] 启动分层并发采集：共 {len(tasks)} 个「动力类型 × 年式」桶，4 线程礼貌限速...")
    t0 = time.time()

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {
            executor.submit(crawl_year_fuel_bucket, conn, fc, et, es, yr, mp): (fc, et, yr)
            for fc, et, es, yr, mp in tasks
        }
        for fut in concurrent.futures.as_completed(futures):
            fc, et, yr = futures[fut]
            try:
                task_key, pgs, n_rows = fut.result()
                completed.add(task_key)
                ckpt["completed_tasks"] = sorted(completed)
                save_checkpoint(ckpt)
                with db_lock:
                    total_now = conn.execute("SELECT COUNT(*) FROM raw_listings").fetchone()[0]
                elapsed = time.time() - t0
                print(
                    f"  ✓ [{task_key:11s}] {pgs:2d} 页 -> +{n_rows:4d} 条 | "
                    f"库内唯一总量: {total_now:6,} 条 | 耗时 {elapsed:5.1f}s"
                )
            except Exception as e:
                print(f"  ✗ [FUEL{fc}_Y{yr}] 异常: {e}")


def export_csv(conn: sqlite3.Connection) -> None:
    df_raw = pd.read_sql_query("SELECT * FROM raw_listings", conn)
    df_cat = pd.read_sql_query("SELECT * FROM catalog_msrp", conn)
    df_raw.to_csv(DATA_DIR / "raw_used_cars.csv", index=False, encoding="utf-8-sig")
    df_cat.to_csv(DATA_DIR / "catalog_msrp.csv", index=False, encoding="utf-8-sig")
    print("\n================ 阶段一采数完成汇总 ================")
    print(f"官方新车指导价目录 (catalog_msrp): {len(df_cat):,} 条")
    print(f"真实二手车原始样本 (raw_listings): {len(df_raw):,} 条")
    print("按能源类型分布:")
    print(df_raw["energy_type"].value_counts().to_string())
    print("\n按车龄年式分布:")
    print(df_raw["model_year"].value_counts().sort_index(ascending=False).to_string())
    print("====================================================")


def main() -> None:
    conn = init_db()
    ckpt = load_checkpoint()
    try:
        run_catalog_crawl(conn, ckpt)
        run_listings_crawl(conn, ckpt)
        export_csv(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
