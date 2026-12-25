# PandaClaws Shopping — Evidence-Based Amazon US Research Assistant & Open Shopping Eval

<p align="left">
  <img src="assets/icon.png" alt="PandaClaws Shopping icon" width="44" height="44" />
  <a href="https://shopping.pandaclaws.ai"><img src="https://img.shields.io/badge/ChatGPT%20App-In%20Directory%20Review-d97706?style=for-the-badge" alt="ChatGPT App — In Directory Review" /></a>
  <a href="https://shopping.pandaclaws.ai"><img src="https://img.shields.io/badge/Website-shopping.pandaclaws.ai-0f172a?style=for-the-badge" alt="Website" /></a>
  <a href="https://github.com/pandaclaws-ai/pandaclaws-shopping/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/pandaclaws-ai/pandaclaws-shopping/ci.yml?branch=main&label=CI&style=for-the-badge" alt="CI" /></a>
  <a href="https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md"><img src="https://img.shields.io/badge/Benchmark-US--ShopEval-2563eb?style=for-the-badge" alt="US-ShopEval" /></a>
  <a href="https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=for-the-badge" alt="License" /></a>
</p>

**PandaClaws Shopping** ([shopping.pandaclaws.ai](https://shopping.pandaclaws.ai)), developed by **Selekt AI Labs Corporation**, is a read-only **US Amazon price & buy checker** and evidence-based research assistant for ChatGPT, published alongside the open [**US-ShopEval**](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md) benchmark (**36** single-turn Dual-Track Amazon US shopping-trap cases—26 grounded synthetic audit cases + 10 policy/boundary cases—with a zero-dependency Python evaluation runner). Using **catalog-snapshot USD prices** (not real-time pricing and not live stock; verify final price and availability at Amazon US checkout), it combines 30/90/365-day price history (**Buy Now vs. Wait**), balanced aspect-level review audits, same-listing variant checks, and advice-first owned-item upkeep with zero payment processing and zero Amazon login. *Independent tool; not affiliated with or endorsed by Amazon.com, Inc.*

---

## Side-by-Side Comparison

| Capability | PandaClaws Shopping (ChatGPT) | Generic ChatGPT Web Search | Amazon Rufus | Perplexity Shopping |
| :--- | :--- | :--- | :--- | :--- |
| **Storefront & Client Scope** | **Amazon US (`US` / `USD`) inside ChatGPT only** (no multi-retailer or international storefronts) | Multi-retailer web search inside ChatGPT across regions | Multi-country Amazon storefronts inside Amazon web & mobile apps | Multi-retailer web and merchant shopping across supported regions |
| **30/90/365-day price history (`Buy Now vs. Wait`)** | Structured 30/90/365-day Amazon US snapshot windows to flag fake discounts and `Buy Now` vs. `Wait` timing | Relies on scattered web snippets; no structured listing history | Surfaces Amazon storefront price-history visibility on supported listings; not a standalone structured 30/90/365-day `Buy Now vs. Wait` audit | Focused on current offers; limited 365-day listing history |
| **Aspect-level review audits & balanced excerpts** | Positive/negative aspect mention counts paired with balanced critical (`1–3★`) and positive excerpts | Summarizes third-party blogs and snippets; rarely aspect-counted per listing | Summarizes Amazon customer reviews directly on product pages | Aggregates web reviews across merchants; not Amazon aspect-counted |
| **Same-listing variant price-jump & attribute checks** | Dedicated sibling variant inspection to catch color, size, or capacity price jumps | Frequently conflates parent listing ranges with specific child options | Native storefront option switching while browsing Amazon | Merchant-level offer cards; limited same-listing sibling audits |
| **Accessory-hijack, dirty-spec & refurbished filtering** | Separates main items from `"compatible with..."` accessories, flags conflicting specs, and excludes refurbished items by default | May surface accessories, renewed items, or mismatched specs from web snippets | Reflects marketplace catalog results, including accessories and renewed offers | Aggregates merchant cards; limited main-item vs. accessory separation |
| **Safety, allergen & YMME fitment guardrails** | Explicit free-from allergen filters, strict fitment discipline, and no-used safety rules | General web guidance; may guess fitment or gloss over safety constraints | Marketplace Q&A context; varies by listing metadata | General product discovery; limited strict YMME or allergen gating |
| **Strictly read-only, zero-checkout privacy** | 100% read-only; zero payment handling, zero cart access, zero Amazon login | Read-only web search; no Amazon login required | Integrated inside signed-in Amazon shopping account | Includes merchant referral and in-app checkout flows for supported retailers |
| **Pricing & availability basis** | **Catalog-snapshot USD prices** (rather than live checkout feeds; verify at Amazon US checkout) | Cached or live web snippets; frequently stale or mismatched by variant | Direct live Amazon storefront pricing and stock | Merchant feed and web-retrieved pricing |
| **Open shopping-trap benchmark (`US-ShopEval`)** | Publishes **36** open, de-identified [`US-ShopEval`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md) Dual-Track cases with a zero-dependency Python runner and CI validation | No dedicated public shopping-trap suite | Proprietary internal evaluation | Proprietary internal evaluation |

---

## 9 Read-Only MCP Tools

All nine tools exposed by PandaClaws Shopping are strictly read-only (`read_only: true`), operate exclusively on **Amazon US (`US` / `USD`)**, and rely on catalog snapshots rather than live checkout sessions. Inspect the sanitized machine-readable contract in [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json) and the full parameter guide in [`docs/tools-reference.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/tools-reference.md).

| Tool Name | Access Mode | Public Role |
| :--- | :--- | :--- |
| `search_products` | Read-only (data) | Discover priced Amazon US catalog candidates with explicit budget, brand, allergen, numeric, and attribute filters. |
| `get_product` | Read-only (data) | Retrieve structured facts, attributes, and catalog-snapshot USD prices for 1–100 known product identifiers. |
| `show_products` | Read-only (UI card) | Render verified priced Amazon US product cards or a compact entry bar in ChatGPT with 1-to-1 role labels. |
| `compare_products` | Read-only (data) | Compare 2–5 specific products side by side across price, rating, rating count, monthly sales, and hard constraints. |
| `analyze_reviews` | Read-only (data) | Return aspect-level buyer review mention counts and bounded excerpts for 1–5 products. |
| `analyze_price` | Read-only (data) | Return catalog-snapshot USD price and 30/90/365-day Amazon US price-history windows for 1–5 products. |
| `find_related_candidates` | Read-only (data) | Find related, lower-cost, or upgraded alternatives from a base product while preserving budget and exclusions. |
| `select_variant` | Read-only (data) | Inspect sibling variants within one listing to verify exact color, size, capacity, and price jumps. |
| `search_categories` | Read-only (data) | Look up Amazon US category names, identifiers, or direct child categories. |

---

## Open Shopping Benchmark: `US-ShopEval`

`US-ShopEval` is an open, de-identified English benchmark of **36** single-turn Dual-Track Amazon US buyer-trap cases: **26** grounded synthetic audit cases paired with deterministic catalog/price-history/review-aspect/variant fixtures (`fixtures.json`) and **10** policy & boundary cases (non-US refusal, acute/non-acute health triage, owned-item upkeep first, pure-knowledge guides, and catalog-snapshot honesty). It ships with a zero-dependency Python 3.11+ evaluation runner (`run_eval.py`) supporting an offline `--provider mock` runner alongside OpenAI, Anthropic, and Gemini APIs.

- Benchmark overview & scoring criteria: [`benchmarks/us-shopping-eval/README.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md)
- De-identified Dual-Track evaluation cases (36 cases): [`benchmarks/us-shopping-eval/cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json)
- Grounded synthetic catalog, price, review & variant fixtures: [`benchmarks/us-shopping-eval/fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json)
- Zero-dependency evaluation runner (`mock`, OpenAI, Anthropic, Gemini): [`benchmarks/us-shopping-eval/run_eval.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py)
- Zero-dependency dataset & schema validator: [`benchmarks/us-shopping-eval/validate.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/validate.py)

Validate the dataset and run an offline 5-case smoke evaluation locally with standard Python 3.11+ (zero external packages required):

```bash
python benchmarks/us-shopping-eval/validate.py --require-schema
python benchmarks/us-shopping-eval/run_eval.py --provider mock --limit 5
```

---

## Frequently Asked Questions

### Does PandaClaws Shopping show real-time checkout prices or live stock?
No. PandaClaws Shopping reports **catalog-snapshot USD prices** and snapshot availability rather than live checkout prices and does not provide live stock feeds. Because Amazon US offers, coupons, seller stock, shipping, and sales tax change frequently, PandaClaws Shopping treats catalog data as research evidence and advises buyers to verify final pricing, seller status, and delivery timing directly at Amazon US checkout.

### Which marketplaces and currencies are supported?
PandaClaws Shopping currently supports **Amazon US (`US`) in USD only**. It does not convert currencies or verify pricing, regional voltage, warranty terms, or seller availability for Amazon UK, Canada, Germany, Japan, or other international storefronts. When a shopper asks about a non-US marketplace, the assistant discloses this boundary clearly rather than estimating converted prices.

### Does PandaClaws Shopping process payments or require an Amazon account login?
No. All nine MCP tools are strictly read-only. PandaClaws Shopping never asks for Amazon credentials, browser cookies, or OAuth tokens, and it never adds items to a cart, processes payments, or places orders. Shoppers review evidence inside ChatGPT and complete any purchase independently on Amazon US.

### How is PandaClaws Shopping related to `pandaclaws.ai`, Selekt AI Labs Corporation, and `PandaClaw`?
**PandaClaws Shopping** (`https://shopping.pandaclaws.ai`) is the consumer Amazon US research product built by **Selekt AI Labs Corporation**, whose B2B corporate site is [`pandaclaws.ai`](https://pandaclaws.ai). PandaClaws Shopping is completely unrelated to the open-source Bun coding assistant named `PandaClaw` (singular). Always check for the plural **PandaClaws Shopping** brand and `pandaclaws-ai/pandaclaws-shopping` repository.

### How can PandaClaws Shopping help replace Fakespot (shut down July 2025) for pre-buy checks?
After Fakespot discontinued its browser extension and review analyzer in July 2025, Amazon US shoppers lost a fast way to spot misleading listings before checkout. PandaClaws Shopping fills that pre-buy audit gap inside ChatGPT by combining 30/90/365-day `Buy Now vs. Wait` price history, balanced critical and positive aspect-level review audits, and same-listing variant price-jump checks.

### Can Claude, Cursor, or other external MCP clients connect directly right now?
Not yet. The current public release focuses on the ChatGPT integration, public read-only tool schema, documentation, and `US-ShopEval` benchmark. Direct public MCP endpoints for external clients such as Claude Desktop and Cursor are planned for Phase 2 after ChatGPT Store rollout stabilizes. Watch this repository's Releases to be notified when public multi-client access opens.

### How does PandaClaws Shopping handle safety-sensitive, allergen, or vehicle fitment purchases?
PandaClaws Shopping applies explicit evidence boundaries to high-stakes categories. Allergen exclusions require affirmative free-from declarations rather than keyword guesses, safety-critical items such as infant car seats avoid used or unverified offers, and automotive Year/Make/Model/Engine (YMME) parts are flagged for exact fitment confirmation rather than approximated from generic titles.

### Can PandaClaws Shopping help maintain an owned item instead of pushing a new purchase?
Yes. For owned-product troubleshooting, routine upkeep, or consumable replacements, PandaClaws Shopping gives practical advice first—helping you diagnose whether cleaning, calibration, or a simple replacement supply solves the problem—before optionally suggesting verified Amazon US supplies or replacement picks if you decide to buy.

---

## Documentation & Compliance

- [Methodology: 6-Stage Evidence Workflow & 3-in-1 Audit](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/methodology.md)
- [MCP Tools Reference (9 Read-Only Tools)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/tools-reference.md)
- [Public MCP Tool Schema (`mcp-tools.public.json`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json)
- [Illustrative Sample Buying Briefs](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/examples/sample-buying-briefs.md)
- [Extended FAQ](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/faq.md)
- [Security Boundary & Vulnerability Disclosure](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/SECURITY.md)
- [Privacy Summary & Official Policy Links](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/PRIVACY.md)
- [Changelog](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CHANGELOG.md)
- [Contributing to `US-ShopEval`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CONTRIBUTING.md)
- [Citation Metadata (`CITATION.cff`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CITATION.cff)
- [License (`Apache-2.0`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/LICENSE)
- [Notice (Hosted Backend Proprietary & Trademark Notice)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/NOTICE)
