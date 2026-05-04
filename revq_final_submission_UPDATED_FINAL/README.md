
# RevQ Tech Intern Exercise

This submission implements a small RevQ-style product detail slice for Yogabar quick-commerce data.

## How to run ingestion

Run:

    python ingest/ingest.py data/

This creates:

- revq.db
- app/src/productData.json

## How to run the React app

Run:

    cd app
    npm install
    npm run dev

Open the Vite URL and visit:

    /product/1

## 1. Cross-platform product identity

I solved product identity by separating canonical products from platform-specific listings.

The schema uses:

- canonical_products: RevQ's internal product identity
- platform_listings: Blinkit, Zepto, and Instamart-specific product IDs and names
- price_snapshots: price history over time
- availability_snapshots: pincode-level stock status over time

The ingestion script creates a deterministic canonical_key by normalizing brand, product family, variant/flavour, unit quantity, and pack size.

This is important because the same Yogabar product can appear with different names and IDs across Blinkit, Zepto, and Instamart.

This approach can break on ambiguous cases like renamed SKUs, variety packs, missing weights, platform-only bundles, or close quantity differences such as 20g vs 21g.

In production, I would add match confidence, manual review, and a merge/split workflow.

## 2. Component tree

App
- ProductDetailPage
  - StateBlock
  - ProductHeader
  - PriceComparisonTable
  - AvailabilitySummary

I split the UI this way because the screen has three clear responsibilities: product identity/header, price comparison, and pincode availability.

ProductDetailPage owns product selection and loading/empty/error state. The child components are presentational.

## 3. Where state lives

State lives in ProductDetailPage.

It handles:

- loading state
- empty state
- error state
- selecting the product based on /product/:id

I used preloaded JSON exported by ingestion instead of a backend API because the exercise allows pre-loading data. This keeps the implementation focused on schema design, ingestion, and product identity.

## 4. What's fragile or unfinished

- Matching is deterministic and rule-based.
- Some ambiguous products may be incorrectly merged or split.
- The UI shows the latest snapshot only.
- There is no 30-day price chart yet.
- There is no manual product matching review queue.
- No automated tests were added within the timebox.
- The app uses preloaded JSON instead of a live backend API.

## 5. Next 4 hours

First, I would add tests for the normalizer and ingestion script because bad product matching would corrupt downstream insights.

Second, I would add a manual review table for low-confidence product matches.

Third, I would add a latest-state table or materialized view to avoid recalculating latest price and availability for every product detail request.

Finally, I would add a simple 30-day Blinkit price chart because that is one of the core business queries the schema is designed to support.
