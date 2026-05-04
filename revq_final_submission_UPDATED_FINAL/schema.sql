
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS canonical_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_key TEXT NOT NULL UNIQUE,
    brand TEXT NOT NULL,
    canonical_name TEXT NOT NULL,
    category TEXT,
    pack_size INTEGER DEFAULT 1,
    unit_size_value REAL,
    unit_size_unit TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS platform_listings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_product_id INTEGER NOT NULL,
    platform TEXT NOT NULL,
    platform_product_id TEXT NOT NULL,
    platform_name TEXT NOT NULL,
    platform_category TEXT,
    image_url TEXT,
    match_confidence TEXT DEFAULT 'rule_based',
    match_notes TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (canonical_product_id) REFERENCES canonical_products(id),
    UNIQUE(platform, platform_product_id)
);

CREATE TABLE IF NOT EXISTS price_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_listing_id INTEGER NOT NULL,
    scraped_at TEXT NOT NULL,
    mrp REAL,
    selling_price REAL,
    discount_percent REAL,
    currency TEXT DEFAULT 'INR',
    FOREIGN KEY (platform_listing_id) REFERENCES platform_listings(id)
);

CREATE TABLE IF NOT EXISTS availability_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_listing_id INTEGER NOT NULL,
    scraped_at TEXT NOT NULL,
    pincode TEXT NOT NULL,
    in_stock INTEGER NOT NULL,
    available_qty INTEGER,
    FOREIGN KEY (platform_listing_id) REFERENCES platform_listings(id),
    UNIQUE(platform_listing_id, scraped_at, pincode)
);

CREATE INDEX IF NOT EXISTS idx_canonical_key
ON canonical_products(canonical_key);

CREATE INDEX IF NOT EXISTS idx_listing_product_platform
ON platform_listings(canonical_product_id, platform);

CREATE INDEX IF NOT EXISTS idx_price_listing_time
ON price_snapshots(platform_listing_id, scraped_at DESC);

CREATE INDEX IF NOT EXISTS idx_availability_listing_time_pin
ON availability_snapshots(platform_listing_id, scraped_at DESC, pincode);

CREATE INDEX IF NOT EXISTS idx_availability_stock
ON availability_snapshots(in_stock, pincode);
