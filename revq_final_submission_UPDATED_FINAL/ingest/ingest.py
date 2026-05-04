
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "revq.db"
SCHEMA_PATH = ROOT / "schema.sql"
DATA_EXPORT_PATH = ROOT / "app" / "src" / "productData.json"


def clean_text(text: str) -> str:
    text = text.lower()
    text = text.replace("yoga bar", "yogabar")
    text = text.replace("&", " and ").replace("+", " and ").replace("|", " ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def infer_pack_size(name: str) -> int:
    n = clean_text(name)
    patterns = [
        r"pack of (\d+)",
        r"(\d+)x\s*\d+\s*g",
        r"(\d+) x \d+g",
        r"(\d+) bars",
    ]

    for pattern in patterns:
        match = re.search(pattern, n)
        if match:
            return int(match.group(1))

    return 1


def infer_unit_size(name: str, weight=None, weight_unit=None):
    if weight and weight_unit:
        try:
            value = float(weight)
            unit = weight_unit.lower()
            if unit in ["gm", "gms", "gram", "grams"]:
                unit = "g"
            return value, unit
        except Exception:
            pass

    n = clean_text(name).replace("gm", "g")

    kg = re.search(r"(\d+(?:\.\d+)?)\s*kg", n)
    if kg:
        return float(kg.group(1)) * 1000, "g"

    multi = re.search(r"(?:\d+)x\s*(\d+(?:\.\d+)?)\s*g", n)
    if multi:
        return float(multi.group(1)), "g"

    g = re.search(r"(\d+(?:\.\d+)?)\s*g", n)
    if g:
        return float(g.group(1)), "g"

    return None, None


def infer_family_and_variant(name: str):
    n = clean_text(name)

    replacements = {
        "choc ": "chocolate ",
        "chunk nuts": "chunk and nuts",
        "chocolate chunk nuts": "chocolate chunk and nuts",
        "peanut butter choc": "peanut butter chocolate",
        "multi grain": "multigrain",
        "rolled oats": "wholegrain rolled oats",
        "almond cashew crunch": "almond crunch",
        "almond and cashew crunch": "almond crunch",
    }

    for old, new in replacements.items():
        n = n.replace(old, new)

    if "muesli" in n:
        family = "muesli"
    elif "rolled oats" in n:
        family = "rolled oats"
    elif "breakfast cereal" in n or "cereal" in n:
        family = "breakfast cereal"
    elif "peanut butter" in n and "protein" not in n and "bar" not in n:
        family = "peanut butter"
    elif "energy bar" in n or "multigrain" in n:
        family = "energy bar"
    elif "protein bar" in n or "bar" in n:
        family = "protein bar"
    else:
        family = "other"

    variant_tokens = []

    for token in [
        "chocolate chunk and nuts",
        "peanut butter chocolate",
        "almond fudge",
        "cranberry",
        "mango",
        "dark chocolate and cranberry",
        "almond crunch",
        "choco almond",
        "crunchy",
        "smooth",
        "dark chocolate",
        "double cocoa",
        "variety",
    ]:
        if token in n:
            variant_tokens.append(token)

    variant = " ".join(dict.fromkeys(variant_tokens)) or "standard"
    return family, variant


def canonical_from_product(name: str, brand: str = "Yogabar", weight=None, weight_unit=None):
    pack_size = infer_pack_size(name)
    unit_value, unit = infer_unit_size(name, weight, weight_unit)
    family, variant = infer_family_and_variant(name)

    if "variety" in clean_text(name) or "mixed" in clean_text(name):
        family = "protein bar"
        variant = "variety"
        pack_size = max(pack_size, 6)

    if unit_value:
        if float(unit_value).is_integer():
            unit_text = f"{int(unit_value)}{unit}"
        else:
            unit_text = f"{unit_value}{unit}"
    else:
        unit_text = "unknown"

    canonical_key = clean_text(f"{brand} {family} {variant} {unit_text} pack {pack_size}")
    canonical_name = f"{brand} {variant.title()} {family.title()} {unit_text} Pack of {pack_size}"

    return canonical_key, canonical_name, pack_size, unit_value, unit


def normalize_timestamp(value):
    if isinstance(value, int):
        return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
    return str(value)


def ensure_schema(conn):
    conn.executescript(SCHEMA_PATH.read_text())
    conn.commit()


def upsert_canonical(conn, canonical_key, brand, canonical_name, category, pack_size, unit_value, unit):
    conn.execute(
        """
        INSERT OR IGNORE INTO canonical_products
        (canonical_key, brand, canonical_name, category, pack_size, unit_size_value, unit_size_unit)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (canonical_key, brand, canonical_name, category, pack_size, unit_value, unit),
    )

    row = conn.execute(
        "SELECT id FROM canonical_products WHERE canonical_key = ?",
        (canonical_key,),
    ).fetchone()

    return row[0]


def upsert_listing(conn, canonical_product_id, platform, platform_product_id, name, category, image_url):
    conn.execute(
        """
        INSERT OR IGNORE INTO platform_listings
        (canonical_product_id, platform, platform_product_id, platform_name, platform_category, image_url, match_notes)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            canonical_product_id,
            platform,
            platform_product_id,
            name,
            category,
            image_url,
            "deterministic normalized key",
        ),
    )

    row = conn.execute(
        """
        SELECT id FROM platform_listings
        WHERE platform = ? AND platform_product_id = ?
        """,
        (platform, platform_product_id),
    ).fetchone()

    return row[0]


def insert_price(conn, listing_id, scraped_at, mrp, selling_price, discount_percent):
    conn.execute(
        """
        INSERT INTO price_snapshots
        (platform_listing_id, scraped_at, mrp, selling_price, discount_percent)
        VALUES (?, ?, ?, ?, ?)
        """,
        (listing_id, scraped_at, mrp, selling_price, discount_percent),
    )


def insert_availability(conn, listing_id, scraped_at, pincode, in_stock, available_qty=None):
    conn.execute(
        """
        INSERT OR REPLACE INTO availability_snapshots
        (platform_listing_id, scraped_at, pincode, in_stock, available_qty)
        VALUES (?, ?, ?, ?, ?)
        """,
        (listing_id, scraped_at, pincode, int(bool(in_stock)), available_qty),
    )


def ingest_blinkit(conn, data):
    platform = data.get("platform", "Blinkit")
    scraped_at = normalize_timestamp(data.get("scraped_at"))
    brand = data.get("brand", "Yogabar")

    for p in data["products"]:
        name = p["name"]
        key, cname, pack, unit_value, unit = canonical_from_product(name, brand)

        canonical_id = upsert_canonical(
            conn, key, brand, cname, p.get("category"), pack, unit_value, unit
        )

        listing_id = upsert_listing(
            conn,
            canonical_id,
            platform,
            p["blinkit_id"],
            name,
            p.get("category"),
            p.get("image_url"),
        )

        insert_price(
            conn,
            listing_id,
            scraped_at,
            p.get("mrp"),
            p.get("selling_price"),
            p.get("discount_percent"),
        )

        for availability in p.get("availability", []):
            insert_availability(
                conn,
                listing_id,
                scraped_at,
                availability["pincode"],
                availability.get("in_stock"),
            )


def ingest_zepto(conn, data):
    platform = data.get("source", "Zepto")
    scraped_at = normalize_timestamp(data.get("fetched_on"))
    brand = "Yogabar"

    for p in data["items"]:
        name = p["title"]
        category = " > ".join(p.get("category_path", []))
        key, cname, pack, unit_value, unit = canonical_from_product(name, brand)

        canonical_id = upsert_canonical(
            conn, key, brand, cname, category, pack, unit_value, unit
        )

        listing_id = upsert_listing(
            conn,
            canonical_id,
            platform,
            p["sku_code"],
            name,
            category,
            p.get("image"),
        )

        mrp = p.get("price", {}).get("mrp")
        final = p.get("price", {}).get("final")
        discount = round(((mrp - final) / mrp) * 100, 2) if mrp and final is not None else None

        insert_price(conn, listing_id, scraped_at, mrp, final, discount)

        for pincode, status in p.get("stock_by_pincode", {}).items():
            insert_availability(
                conn,
                listing_id,
                scraped_at,
                pincode,
                status == "available",
            )


def ingest_instamart(conn, data):
    platform = data.get("platform_name", "Instamart")
    scraped_at = normalize_timestamp(data.get("snapshot_time"))
    brand = "Yogabar"

    for p in data["results"]:
        name = p["display_name"]
        key, cname, pack, unit_value, unit = canonical_from_product(
            name,
            brand,
            p.get("weight"),
            p.get("weight_unit"),
        )

        canonical_id = upsert_canonical(
            conn, key, brand, cname, None, pack, unit_value, unit
        )

        listing_id = upsert_listing(
            conn,
            canonical_id,
            platform,
            p["product_id"],
            name,
            None,
            p.get("image"),
        )

        mrp = p.get("store_mrp")
        final = p.get("store_selling_price")
        discount = round(((mrp - final) / mrp) * 100, 2) if mrp and final is not None else None

        insert_price(conn, listing_id, scraped_at, mrp, final, discount)

        for availability in p.get("store_availability", []):
            qty = availability.get("available_qty")
            insert_availability(
                conn,
                listing_id,
                scraped_at,
                availability["pin"],
                (qty or 0) > 0,
                qty,
            )


def detect_and_ingest(conn, json_path):
    data = json.loads(Path(json_path).read_text())

    if "products" in data:
        ingest_blinkit(conn, data)
    elif "items" in data:
        ingest_zepto(conn, data)
    elif "results" in data:
        ingest_instamart(conn, data)
    else:
        raise ValueError(f"Unknown JSON format: {json_path}")


def export_for_react(conn):
    products = []

    product_rows = conn.execute(
        """
        SELECT id, canonical_name, brand, canonical_key
        FROM canonical_products
        ORDER BY id
        """
    ).fetchall()

    for product_id, name, brand, key in product_rows:
        listing_rows = conn.execute(
            """
            SELECT id, platform, platform_name, image_url
            FROM platform_listings
            WHERE canonical_product_id = ?
            ORDER BY platform
            """,
            (product_id,),
        ).fetchall()

        platforms = []
        image_url = None

        for listing_id, platform, platform_name, img in listing_rows:
            if not image_url and img:
                image_url = img

            price = conn.execute(
                """
                SELECT mrp, selling_price, discount_percent, scraped_at
                FROM price_snapshots
                WHERE platform_listing_id = ?
                ORDER BY scraped_at DESC, id DESC
                LIMIT 1
                """,
                (listing_id,),
            ).fetchone()

            availability = conn.execute(
                """
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN in_stock = 1 THEN 1 ELSE 0 END) as live
                FROM availability_snapshots
                WHERE platform_listing_id = ?
                """,
                (listing_id,),
            ).fetchone()

            out_rows = conn.execute(
                """
                SELECT pincode
                FROM availability_snapshots
                WHERE platform_listing_id = ? AND in_stock = 0
                ORDER BY pincode
                """,
                (listing_id,),
            ).fetchall()

            platforms.append(
                {
                    "platform": platform,
                    "platform_name": platform_name,
                    "mrp": price[0] if price else None,
                    "selling_price": price[1] if price else None,
                    "discount_percent": price[2] if price else None,
                    "last_scraped_at": price[3] if price else None,
                    "live_pincodes": availability[1] or 0,
                    "total_pincodes": availability[0] or 0,
                    "out_of_stock_pincodes": [row[0] for row in out_rows],
                }
            )

        products.append(
            {
                "id": product_id,
                "name": name,
                "brand": brand,
                "canonical_key": key,
                "image_url": image_url,
                "platforms": platforms,
            }
        )

    DATA_EXPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_EXPORT_PATH.write_text(json.dumps(products, indent=2))

    print(f"Exported React data to {DATA_EXPORT_PATH}")


def main():
    if len(sys.argv) < 2:
        print("Usage:")
        print("python ingest/ingest.py data/")
        print("or")
        print("python ingest/ingest.py data/blinkit_sample.json")
        sys.exit(1)

    target = Path(sys.argv[1])

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    ensure_schema(conn)

    if target.is_dir():
        paths = sorted(target.glob("*.json"))
    else:
        paths = [target]

    for path in paths:
        print(f"Ingesting {path}")
        detect_and_ingest(conn, path)

    conn.commit()
    export_for_react(conn)
    conn.close()

    print(f"Done. SQLite DB created at {DB_PATH}")


if __name__ == "__main__":
    main()
