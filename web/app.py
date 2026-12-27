# -*- coding: utf-8 -*-
"""
燃油车与新能源车二手保值率衰减曲线对比数据分析项目
阶段四(B)：Flask 数据分析 Web 服务后端 (web/app.py)

提供接口：
- GET /                         科研风前端主界面
- GET /api/analysis             全量实证统计、衰减曲线、ANOVA/OLS/RF 与品牌矩阵 JSON
- GET /api/samples              SQLite 13,000+ 真实清洗车源实时分页、多维筛选与排序查询
- GET /api/export/clean.csv     一键导出清洗后完整实证数据集
- GET /figures/<path>           访问 300 DPI Matplotlib 科研图集与 PyEcharts 交互页面
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
FIG_DIR = PROJECT_ROOT / "figures"
STATIC_DIR = Path(__file__).resolve().parent / "static"
DB_PATH = DATA_DIR / "used_cars.db"
ANALYSIS_JSON = DATA_DIR / "analysis_results.json"

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")

_ANALYSIS_CACHE = None


def get_analysis_data() -> dict:
    global _ANALYSIS_CACHE
    if _ANALYSIS_CACHE is None:
        _ANALYSIS_CACHE = json.loads(ANALYSIS_JSON.read_text(encoding="utf-8"))
    return _ANALYSIS_CACHE


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/api/analysis")
def api_analysis():
    return jsonify(get_analysis_data())


@app.route("/api/samples")
def api_samples():
    energy = request.args.get("energy", "all").strip()
    tier = request.args.get("tier", "all").strip()
    q = request.args.get("q", "").strip()
    sort_key = request.args.get("sort", "retention_rate_pct").strip()
    sort_dir = request.args.get("dir", "desc").strip().lower()
    page = max(1, int(request.args.get("page", 1)))
    page_size = min(50, max(5, int(request.args.get("page_size", 15))))

    allowed_sort = {
        "car_age_years": "car_age_years",
        "mileage_wan_km": "mileage_wan_km",
        "price_cny_wan": "price_cny_wan",
        "msrp_cny_wan": "msrp_cny_wan",
        "retention_rate_pct": "retention_rate_pct",
    }
    order_col = allowed_sort.get(sort_key, "retention_rate_pct")
    order_dir = "ASC" if sort_dir == "asc" else "DESC"

    where_clauses = []
    params = []

    if energy in ("ICE", "HEV_PHEV", "BEV"):
        where_clauses.append("energy_type = ?")
        params.append(energy)

    tier_map = {
        "budget": "经济代步 (<15万)",
        "mid": "中端主流 (15-30万)",
        "luxury": "豪华高端 (30万+)",
    }
    if tier in tier_map:
        where_clauses.append("price_tier = ?")
        params.append(tier_map[tier])

    if q:
        like_q = f"%{q}%"
        where_clauses.append("(brand_cn LIKE ? OR model_display LIKE ? OR full_title LIKE ? OR prefecture LIKE ?)")
        params.extend([like_q, like_q, like_q, like_q])

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    conn = get_db()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM clean_listings {where_sql}", params).fetchone()[0]
        offset = (page - 1) * page_size
        rows = conn.execute(
            f"""
            SELECT listing_id, energy_type, energy_label_cn, brand_cn, model_display,
                   model_year, car_age_years, mileage_wan_km, base_price_jpy_wan, msrp_jpy_wan,
                   price_cny_wan, msrp_cny_wan, retention_rate_pct, price_tier, prefecture, detail_url
            FROM clean_listings
            {where_sql}
            ORDER BY {order_col} {order_dir}
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

        return jsonify({
            "total": int(total),
            "page": page,
            "page_size": page_size,
            "total_pages": max(1, (int(total) + page_size - 1) // page_size),
            "items": [dict(r) for r in rows],
        })
    finally:
        conn.close()


@app.route("/api/brands_list")
def api_brands_list():
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT brand_cn, COUNT(*) AS cnt, ROUND(AVG(retention_rate_pct), 1) AS avg_rate
            FROM clean_listings
            GROUP BY brand_cn
            HAVING cnt >= 30
            ORDER BY cnt DESC
            """
        ).fetchall()
        return jsonify([dict(r) for r in rows])
    finally:
        conn.close()


@app.route("/api/brand_compare")
def api_brand_compare():
    brand_a = request.args.get("a", "丰田").strip()
    brand_b = request.args.get("b", "日产").strip()
    conn = get_db()
    try:
        def fetch_brand(name: str) -> dict:
            summary = conn.execute(
                """
                SELECT COUNT(*) AS cnt,
                       ROUND(AVG(retention_rate_pct), 1) AS avg_rate,
                       ROUND(AVG(msrp_cny_wan), 1) AS avg_msrp,
                       ROUND(AVG(mileage_wan_km), 2) AS avg_mileage,
                       ROUND(SUM(CASE WHEN energy_type='BEV' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS bev_pct
                FROM clean_listings
                WHERE brand_cn = ?
                """,
                (name,),
            ).fetchone()
            curve_rows = conn.execute(
                """
                SELECT car_age_years, ROUND(AVG(retention_rate_pct), 1) AS avg_rate, COUNT(*) AS cnt
                FROM clean_listings
                WHERE brand_cn = ?
                GROUP BY car_age_years
                ORDER BY car_age_years
                """,
                (name,),
            ).fetchall()
            by_age = {int(r["car_age_years"]): (float(r["avg_rate"]), int(r["cnt"])) for r in curve_rows}
            curve = [by_age[yr][0] if (yr in by_age and by_age[yr][1] >= 2) else None for yr in range(1, 9)]
            counts = [by_age[yr][1] if yr in by_age else 0 for yr in range(1, 9)]
            return {
                "name": name,
                "count": int(summary["cnt"] or 0),
                "avg_rate": float(summary["avg_rate"] or 0),
                "avg_msrp": float(summary["avg_msrp"] or 0),
                "avg_mileage": float(summary["avg_mileage"] or 0),
                "bev_pct": float(summary["bev_pct"] or 0),
                "curve": curve,
                "counts": counts,
            }

        return jsonify({"a": fetch_brand(brand_a), "b": fetch_brand(brand_b)})
    finally:
        conn.close()


@app.route("/api/export/clean.csv")
def api_export_csv():
    return send_from_directory(DATA_DIR, "clean_used_cars.csv", as_attachment=True)


@app.route("/figures/<path:filename>")
def serve_figures(filename: str):
    return send_from_directory(FIG_DIR, filename)


if __name__ == "__main__":
    print(f"[Web] AutoResidual Scientific Analytics Server 启动于 http://127.0.0.1:5050")
    app.run(host="127.0.0.1", port=5050, debug=False)
