
# Schema Design Notes

## 1. Cross-platform product identity

I separate a real-world product from its platform-specific listing.

- `canonical_products` stores RevQ's internal product identity.
- `platform_listings` stores Blinkit/Zepto/Instamart IDs, names, images, and categories.
- `price_snapshots` stores time-series price data.
- `availability_snapshots` stores pincode-level stock status over time.

For matching, I generate a `canonical_key` by normalizing brand, product family, flavour/variant, unit quantity, and pack size.

Example: Blinkit, Zepto, and Instamart may describe `Yogabar Chocolate Chunk & Nuts Protein Bar 60g Pack of 1` differently, but they should map to one internal canonical product.

This approach breaks on ambiguous cases such as renamed SKUs, variety packs, platform-only bundles, missing weights, and small quantity differences like 20g vs 21g. In production, I would add match confidence, manual review, and a merge/split workflow.

## 2. Index or denormalization for scale

I added indexes on:

- `(canonical_product_id, platform)`
- `(platform_listing_id, scraped_at DESC)`
- `(platform_listing_id, scraped_at DESC, pincode)`

These support the three main queries:

1. Current price comparison
2. 30-day price history
3. Pincode-level availability

For scale, I would add a denormalized `latest_platform_product_state` table containing only the latest price and availability summary per product/platform. This would make the product detail page much faster.

## 3. What changes at 100x scrape volume

At 100x volume, I would partition snapshot tables by date, move ingestion into a queue-based pipeline, add idempotency keys for scrape runs, and separate raw scrape storage from cleaned analytical tables.

I would also store unmatched and low-confidence matches explicitly so incorrect automatic merges do not corrupt product insights.
