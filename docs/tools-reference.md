# PandaClaws Shopping — Public MCP Tools Reference

This document describes the **9 strictly read-only Model Context Protocol (MCP) tools** exposed by **PandaClaws Shopping** (developed by **Selekt AI Labs Corporation**).

- **Machine-Readable Contract**: [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json)
- **Marketplace & Currency**: Amazon US (`US`) / `USD` only
- **Access Mode**: `read_only: true` across all 9 tools (zero payment processing, zero cart mutation, zero Amazon account login)
- **Pricing & Availability Basis**: `catalog_snapshot` — prices and availability reflect catalog-snapshot USD records rather than live checkout feeds; shoppers must verify final price, coupons, shipping, tax, and stock at Amazon US checkout.

---

## Shared Input Types

Several tools reuse the following structured filter types from [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json):

| Type | Fields | Description |
| :--- | :--- | :--- |
| `NumericRange` | `gte` (number, optional), `lte` (number, optional) | Inclusive range with at least one bound (`gte <= lte`). Used for USD price caps (`price.lte`) and numeric measurements. |
| `RatingRange` | `gte` (0–5, optional), `lte` (0–5, optional) | Inclusive rating filter on a 0–5 star scale. |
| `WholeNumberRange` | `gte` (integer, optional), `lte` (integer, optional) | Inclusive whole-number range for rating counts or monthly unit sales. |
| `AttributeFilter` | `key` (string), `options` (array of strings) | Exact catalog attribute key and acceptable option values (OR within `options`, AND across distinct keys). |
| `NumericAttributeFilter` | `key` (enum), `range` (`NumericRange`) | Same-item hard numeric bound. Supported keys: `total_output_wattage` (W), `battery_capacity_mah` (mAh), `usb_c_pd_output_wattage` (W), `usb_c_port_count`, `usb_a_port_count`, `screen_size_inches` (in), `coverage_area_sqft` (sq ft), `capacity_liters` (L), `noise_level_db` (dB), `ram_gb` (GB), `storage_gb` (GB), `refresh_rate_hz` (Hz), `dpi_max` (DPI). |

**Product Identifiers (`item_id` / `item_ids`)**: MCP tool inputs accept opaque PandaClaws `item_id` tokens returned by previous tool calls or a 10-character Amazon US ASIN when looking up a user-supplied product directly.

---

## Tool Catalog (9 Read-Only Tools)

### 1. `search_products`
Discover priced Amazon US catalog candidates matching explicit user constraints. Returns structured data only (no chat card UI).

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |
| `query_text` | `string \| null` | No | Concise single English catalog query (2–5 literal terms). |
| `category_id` | `string \| null` | No | Known Amazon US category identifier. |
| `brand` | `string \| null` | No | Required brand filter when explicitly requested. |
| `price` | `NumericRange \| null` | No | Catalog-snapshot USD budget bounds (typically `price.lte` cap). |
| `rating` | `RatingRange \| null` | No | Optional 0–5 rating filter when explicitly requested. |
| `rating_count` | `WholeNumberRange \| null` | No | Optional rating count filter when explicitly requested. |
| `month_sales` | `WholeNumberRange \| null` | No | Optional monthly sales range when explicitly requested. |
| `excluded_allergens` | `string[]` | No | Allergens requiring explicit affirmative free-from declarations. |
| `excluded_item_ids` | `string[]` | No | Product identifiers explicitly excluded by the shopper. |
| `excluded_brands` | `string[]` | No | Brand names explicitly excluded by the shopper. |
| `include_attribute` | `boolean` | No | Whether to include discoverable catalog attribute keys/options (default `false`). |
| `numeric_filters` | `NumericAttributeFilter[]` | No | Same-item hard numeric measurement bounds. |
| `attribute_filters` | `AttributeFilter[]` | No | Soft ordering preferences using exact catalog attribute keys and options. |

---

### 2. `get_product`
Retrieve structured facts, attributes, and catalog-snapshot USD pricing for 1–100 known product identifiers in input order. Returns data only and preserves per-item missing-data reporting.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_ids` | `string[]` (1–100) | **Yes** | Distinct product identifiers (or 10-character Amazon US ASINs) in requested order. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |

---

### 3. `show_products`
Render 1–5 verified positive-USD Amazon US catalog-snapshot items in ChatGPT as interactive product cards (`layout="cards"`) or a compact entry bar (`layout="compact"`).

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_ids` | `string[]` (1–5) | **Yes** | Verified priced product identifiers in exact presentation order (`#1` first). |
| `labels` | `string[] \| null` | No | 1-to-1 concise role labels (e.g., `"Best Overall"`, `"Budget Pick"`, `"Wait — Price High"`). |
| `price` | `NumericRange \| null` | No | Active USD budget context preserved for detail-view related lookups. |
| `excluded_item_ids` | `string[]` | No | Active excluded product identifiers carried into related lookups. |
| `excluded_brands` | `string[]` | No | Active excluded brands carried into related lookups. |
| `layout` | `"cards" \| "compact"` | No | Display layout: `"cards"` for new/changed candidate sets or comparisons; `"compact"` for unchanged `#1` follow-ups and single-item audits (default `"cards"`). |
| `locale` | `"en" \| "zh" \| null` | No | UI language matching the user's conversation language. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |

---

### 4. `compare_products`
Compare 2–5 known products side by side in input order against explicit hard constraints and comparison dimensions. Returns data only.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_ids` | `string[]` (2–5) | **Yes** | Distinct product identifiers to compare in input order. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |
| `dimensions` | `string[]` | No | Subset of `price`, `rating`, `rating_count`, `month_sales` (defaults to all four). |
| `brand` | `string \| null` | No | Hard brand requirement for eligibility checks. |
| `category_name` | `string \| null` | No | Hard category requirement for eligibility checks. |
| `price` | `NumericRange \| null` | No | Hard catalog-snapshot USD price bounds. |
| `rating` | `RatingRange \| null` | No | Hard 0–5 rating bounds. |
| `rating_count` | `WholeNumberRange \| null` | No | Hard rating count bounds. |
| `month_sales` | `WholeNumberRange \| null` | No | Hard monthly sales bounds. |
| `numeric_filters` | `NumericAttributeFilter[]` | No | Same-item hard numeric bounds. |
| `attribute_filters` | `AttributeFilter[]` | No | Same-item hard attribute checks. |

---

### 5. `analyze_reviews`
Return listing-level buyer review aspect mention counts (positive and negative) and bounded excerpts for 1–5 products. Mention counts represent observed review mentions rather than statistical defect rates.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_ids` | `string[]` (1–5) | **Yes** | Distinct product identifiers to audit in input order. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |

---

### 6. `analyze_price`
Return catalog-snapshot USD pricing alongside 30-day, 90-day, and 365-day Amazon US price-history summaries for 1–5 products to evaluate whether a current price is genuinely discounted or inflated.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_ids` | `string[]` (1–5) | **Yes** | Distinct product identifiers to inspect in input order. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |

---

### 7. `find_related_candidates`
Discover related, lower-priced, or upgraded alternatives anchored on a single base product while carrying forward budget caps, exclusions, and hard filters.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_id` | `string` | **Yes** | Base product identifier to anchor related discovery. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |
| `brand` | `string \| null` | No | Required brand filter. |
| `price` | `NumericRange \| null` | No | Hard catalog-snapshot USD price bounds. |
| `rating` | `RatingRange \| null` | No | Hard 0–5 rating bounds. |
| `rating_count` | `WholeNumberRange \| null` | No | Hard rating count bounds. |
| `month_sales` | `WholeNumberRange \| null` | No | Hard monthly sales bounds. |
| `numeric_filters` | `NumericAttributeFilter[]` | No | Same-item hard numeric bounds. |
| `attribute_filters` | `AttributeFilter[]` | No | Same-item hard attribute checks. |
| `excluded_item_ids` | `string[]` | No | Product identifiers excluded from alternatives. |
| `excluded_brands` | `string[]` | No | Brands excluded from alternatives. |

---

### 8. `select_variant`
Inspect child variants within a single listing (such as color, size, pack count, or capacity) to verify exact attributes and detect variant price jumps.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `item_id` | `string` | **Yes** | Known product identifier within the target listing. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |
| `price` | `NumericRange \| null` | No | Hard catalog-snapshot USD price bounds applied per child variant. |
| `include_attribute` | `boolean` | No | Include available variant attribute keys and options (default `false`). |
| `numeric_filters` | `NumericAttributeFilter[]` | No | Same-variant hard numeric bounds. |
| `attribute_filters` | `AttributeFilter[]` | No | Exact same-variant hard attribute checks. |

---

### 9. `search_categories`
Resolve Amazon US category names, identifiers, or direct child categories using exactly one lookup key. Used for taxonomy lookup rather than product discovery.

| Parameter | Type | Required | Description |
| :--- | :--- | :--- | :--- |
| `query_text` | `string \| null` | No* | Category search keywords. |
| `category_id` | `string \| null` | No* | Specific category identifier to look up. |
| `parent_category_id` | `string \| null` | No* | Parent category identifier to list direct children. |
| `market` | `string` (`"US"`) | No | Marketplace selector (defaults to `"US"`). |

*\*Provide exactly one of `query_text`, `category_id`, or `parent_category_id`.*

---

## Further Reading

- [Repository Overview (`README.md`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/README.md)
- [Evidence-Based Shopping Methodology](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/methodology.md)
- [Security Policy](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/SECURITY.md)
- [`US-ShopEval` Benchmark](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md)
