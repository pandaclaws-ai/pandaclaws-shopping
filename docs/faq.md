# PandaClaws Shopping — Extended FAQ

Concise answers to common questions about **PandaClaws Shopping**, its catalog-snapshot pricing model, pre-buy audit capabilities, privacy boundaries, and open `US-ShopEval` benchmark.

---

### Does PandaClaws Shopping show real-time checkout prices or live stock?
No. PandaClaws Shopping provides **catalog-snapshot USD prices** and snapshot availability rather than live checkout prices and does not provide live stock feeds. Because Amazon US offers, clipped coupons, third-party sellers, shipping costs, and sales tax can change quickly, treat snapshot figures as structured research evidence and always confirm the final price and stock directly at Amazon US checkout.

### Which marketplaces and currencies are supported?
PandaClaws Shopping supports **Amazon US (`US`) in USD only**. It does not perform currency conversions or verify pricing, voltage compatibility, warranties, or availability for Amazon Canada, UK, Germany, Japan, or other international regions. When asked about non-US marketplaces, it states this boundary plainly.

### Does PandaClaws Shopping process payments or require my Amazon login?
No. All nine MCP tools in [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json) are strictly read-only (`read_only: true`). PandaClaws Shopping never collects payment cards, never modifies your Amazon cart, and never asks for Amazon passwords, cookies, or OAuth tokens. Purchases always occur independently on Amazon US.

### How is PandaClaws Shopping related to `pandaclaws.ai`, Selekt AI Labs Corporation, and `PandaClaw`?
**PandaClaws Shopping** (`https://shopping.pandaclaws.ai`) is the consumer Amazon US research product developed by **Selekt AI Labs Corporation**, whose B2B corporate site is [`pandaclaws.ai`](https://www.pandaclaws.ai). It is completely unrelated to the open-source Bun personal coding assistant named `PandaClaw` (singular). For the shopping assistant and benchmark, always look for **PandaClaws Shopping** and `pandaclaws-ai/pandaclaws-shopping`.

### Is PandaClaws Shopping affiliated with Amazon.com, Inc.?
No. PandaClaws Shopping is an independent product research tool developed by Selekt AI Labs Corporation. It is not affiliated with, sponsored by, or endorsed by Amazon.com, Inc.

### How can PandaClaws Shopping help replace Fakespot after its July 2025 shutdown?
When Fakespot shut down its browser extension and review checker in July 2025, shoppers lost a popular pre-buy safeguard against misleading Amazon listings. PandaClaws Shopping bridges that workflow inside ChatGPT by combining 30/90/365-day `Buy Now vs. Wait` price history, balanced critical and positive aspect-level review evidence, and same-listing variant checks before you buy.

### How does PandaClaws Shopping compare to Keepa or CamelCamelCamel?
Keepa and CamelCamelCamel excel at manual browser-extension price charts and drop alerts on product pages you browse yourself. PandaClaws Shopping works conversationally inside ChatGPT, combining 30/90/365-day catalog-snapshot USD price windows (`Buy Now` vs. `Wait`) with balanced aspect-level review audits, same-listing variant checks, and allergen or fitment guardrails in one read-only flow. Because it uses catalog snapshots rather than live checkout pricing, always confirm final prices at Amazon US checkout.

### How does 30/90/365-day price history determine `Buy Now vs. Wait` and spot fake discounts?
Many listings display dramatic percentage discounts off an inflated "list price" even when the current offer sits above the product's normal selling price. Using `analyze_price`, PandaClaws Shopping compares the current catalog-snapshot USD price against 30-day, 90-day, and 365-day snapshot windows to frame a `Buy Now`, `Wait`, or `Unverifiable` timing verdict rather than trusting reference-price badges.

### Why do balanced aspect-level review audits matter when a product already has 4.5 stars?
Overall star averages frequently mask concentrated hardware or usability defects—for example, a 4.5-star coffee maker or water filter with recurring complaints about leaking seals or cracked lids. Using `analyze_reviews`, PandaClaws Shopping surfaces positive and negative mention counts per aspect alongside balanced critical (`1–3★`) and positive excerpts instead of cherry-picking five-star reviews, and transparently notes when low-star excerpts are unavailable to corroborate a negative aspect.

### How does PandaClaws Shopping catch variant bait-and-switch price jumps?
On Amazon US, one parent listing often groups multiple colors, sizes, wattages, or pack counts under wildly different prices. The headline price may belong to the smallest or least popular option. Using `select_variant`, PandaClaws Shopping inspects sibling variants within the same listing and checks budget and attribute constraints on the exact child item you actually want.

### How does PandaClaws Shopping handle wrong or conflicting Amazon listing specs?
Amazon product pages often contain mismatched or corrupted catalog attributes—such as conflicting capacity units, implausible temperature specs, or mislabeled form factors. PandaClaws Shopping cross-checks key physical specs across listing titles, highlights, and structured attributes, quarantining conflicting values and disclosing them as unverified rather than passing questionable specs along as fact.

### How does PandaClaws Shopping filter out `"compatible with..."` accessories and unrequested refurbished listings?
When searching Amazon US for a main product, results are often cluttered with replacement parts, liners, cases, or renewed units priced far below the main item. PandaClaws Shopping distinguishes what a listing actually is from compatibility clauses so main-product searches stay focused on real units, and excludes refurbished, renewed, or used listings by default unless you ask for them.

### Can PandaClaws Shopping help troubleshoot or maintain an item I already own?
Yes. For owned-product maintenance, troubleshooting, or recurring supply questions, PandaClaws Shopping leads with practical advice first—helping you decide whether cleaning, calibration, or a low-cost replacement part solves the issue—before optionally suggesting verified Amazon US supplies or replacement options.

### How are allergen and dietary exclusions handled?
When a shopper specifies excluded allergens (such as peanuts, tree nuts, gluten, or dairy), PandaClaws Shopping requires explicit affirmative free-from evidence rather than guessing from generic titles. If a listing lacks clear allergen evidence, it remains marked as unverified so shoppers know to inspect the official nutrition and ingredient label before buying.

### How does PandaClaws Shopping handle infant car seats, YMME auto parts, and medical questions?
- **Acute Medical / Safety Emergencies**: Escalated safely as non-shopping guidance without pushing products.
- **Safety-Critical Gear (e.g., Infant Car Seats)**: Avoids used or unverified offers and highlights expiration and safety-certification checks.
- **Automotive YMME Fitment**: Treats Year, Make, Model, and Engine compatibility as strict requirements and avoids guessing fitment when listing attributes are incomplete.

### Does PandaClaws Shopping account for hidden Total Cost of Ownership (TCO)?
Yes. For appliances and recurring-use categories—such as HEPA air purifiers, water pitcher filters, espresso machines, or printers—PandaClaws Shopping highlights ongoing consumable costs, proprietary filter lock-in, and maintenance friction so a low upfront price does not hide high annual replacement expenses.

### How do I use PandaClaws Shopping in ChatGPT today?
The PandaClaws Shopping ChatGPT App is **currently In Directory Review**. Visit [https://shopping.pandaclaws.ai](https://shopping.pandaclaws.ai) for the latest directory rollout status, setup guide, and ChatGPT access instructions. Once connected in ChatGPT, ask natural Amazon US research questions—such as comparing models under a strict USD budget, auditing a specific product link for `Buy Now vs. Wait` pricing and recurring review complaints, or checking sibling variant pricing.

### Is PandaClaws Shopping free to use?
Yes. Once listed in the ChatGPT App Directory, PandaClaws Shopping is free to use as a read-only Amazon US research assistant inside ChatGPT—with zero checkout fees, zero payment processing, and no Amazon account login required. This public repository's 9-tool MCP schema and 36-case `US-ShopEval` benchmark are also free under the Apache-2.0 License; running the offline `--provider mock` baseline costs nothing, while live LLM runs use your own OpenAI, Anthropic, or Gemini API key.

### Can Claude Desktop, Cursor, or other external MCP clients connect directly right now?
Not yet. Today's public release ships the sanitized read-only MCP contract, documentation, and `US-ShopEval` benchmark while the ChatGPT App Directory rollout completes. Authenticated public remote MCP endpoints for external clients are planned for Phase 2. Click **Watch → Releases** on [`pandaclaws-ai/pandaclaws-shopping`](https://github.com/pandaclaws-ai/pandaclaws-shopping) to be notified when multi-client access launches.

### What is `US-ShopEval`, and can anyone run or contribute to it?
[`US-ShopEval`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md) is an open, Apache-2.0-licensed Dual-Track benchmark of **36** single-turn, de-identified English Amazon US shopping-trap cases—26 grounded synthetic audit cases paired with catalog/price/review/variant fixtures ([`fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json)) plus 10 policy/boundary cases—alongside a zero-dependency Python 3.11+ validator ([`validate.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/validate.py)) and evaluation runner ([`run_eval.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py)). Anyone can run it offline with `--provider mock` or against OpenAI, Anthropic, and Gemini APIs, and community Pull Requests for new de-identified cases are welcome under [`CONTRIBUTING.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CONTRIBUTING.md).

---

## Official Links

- **Consumer Website**: [https://shopping.pandaclaws.ai](https://shopping.pandaclaws.ai)
- **Privacy Policy**: [https://shopping.pandaclaws.ai/privacy](https://shopping.pandaclaws.ai/privacy)
- **Terms of Service**: [https://shopping.pandaclaws.ai/terms](https://shopping.pandaclaws.ai/terms)
- **Support**: [https://shopping.pandaclaws.ai/support](https://shopping.pandaclaws.ai/support)
- **Methodology**: [`docs/methodology.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/methodology.md)
- **Tools Reference**: [`docs/tools-reference.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/tools-reference.md)
