-- =============================================================================
-- 燃油车与新能源车二手保值率衰减曲线对比数据分析项目
-- SQLite 数据库结构定义 (data/used_cars.db)
-- =============================================================================

CREATE TABLE IF NOT EXISTS catalog_msrp (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_slug        TEXT NOT NULL,
    brand_jp          TEXT NOT NULL,
    brand_cn          TEXT NOT NULL,
    model_jp          TEXT NOT NULL,
    model_cn          TEXT,
    msrp_min_jpy_wan  REAL,
    msrp_max_jpy_wan  REAL,
    msrp_mid_jpy_wan  REAL,
    used_avg_jpy_wan  REAL,
    catalog_url       TEXT,
    crawled_at        TEXT NOT NULL,
    UNIQUE(brand_jp, model_jp)
);

CREATE TABLE IF NOT EXISTS raw_listings (
    listing_id         TEXT PRIMARY KEY,
    source_platform    TEXT NOT NULL DEFAULT 'CarSensor',
    fuel_code          INTEGER NOT NULL,
    energy_type        TEXT NOT NULL,     -- ICE / BEV / PHEV_HEV
    energy_sub         TEXT,              -- 汽油 / 纯电 / 油电混动 / 插电混动
    brand_jp           TEXT NOT NULL,
    brand_cn           TEXT NOT NULL,
    model_jp           TEXT NOT NULL,
    full_title         TEXT NOT NULL,
    model_year         INTEGER,
    car_age_years      INTEGER,
    mileage_wan_km     REAL,
    base_price_jpy_wan REAL,
    total_price_jpy_wan REAL,
    repair_history     TEXT,              -- なし / あり
    displacement_cc    INTEGER,
    transmission       TEXT,
    prefecture         TEXT,
    city               TEXT,
    detail_url         TEXT,
    crawled_at         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_raw_energy_year ON raw_listings(energy_type, model_year);
CREATE INDEX IF NOT EXISTS idx_raw_brand_model ON raw_listings(brand_jp, model_jp);

CREATE TABLE IF NOT EXISTS clean_listings (
    listing_id         TEXT PRIMARY KEY,
    source_platform    TEXT NOT NULL,
    energy_type        TEXT NOT NULL,     -- ICE / BEV / HEV_PHEV
    energy_label_cn    TEXT NOT NULL,     -- 燃油车 / 纯电车 / 混动插混
    brand_jp           TEXT NOT NULL,
    brand_cn           TEXT NOT NULL,
    brand_camp         TEXT NOT NULL,     -- 日系主流 / 德系豪华 / 美欧及新兴电动 / 其他品牌
    model_jp           TEXT NOT NULL,
    model_display      TEXT NOT NULL,
    full_title         TEXT NOT NULL,
    model_year         INTEGER NOT NULL,
    car_age_years      INTEGER NOT NULL,
    mileage_wan_km     REAL NOT NULL,
    annual_mileage     REAL NOT NULL,
    base_price_jpy_wan REAL NOT NULL,
    total_price_jpy_wan REAL,
    msrp_jpy_wan       REAL NOT NULL,
    price_cny_wan      REAL NOT NULL,
    msrp_cny_wan       REAL NOT NULL,
    retention_rate_pct REAL NOT NULL,     -- 保值率 (%) = base_price / msrp * 100
    price_tier         TEXT NOT NULL,     -- 经济代步(<15万) / 中端主流(15-30万) / 豪华高端(30万+)
    repair_history     TEXT NOT NULL,
    prefecture         TEXT,
    city               TEXT,
    detail_url         TEXT
);

CREATE INDEX IF NOT EXISTS idx_clean_energy_age ON clean_listings(energy_type, car_age_years);
CREATE INDEX IF NOT EXISTS idx_clean_tier ON clean_listings(price_tier);
CREATE INDEX IF NOT EXISTS idx_clean_brand ON clean_listings(brand_cn);
