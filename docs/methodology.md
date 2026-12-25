# Evidence-Based Shopping Methodology

**PandaClaws Shopping** is designed to help Amazon US buyers make calm, verifiable decisions instead of relying on sponsored placements, inflated "list price" badges, or generic star averages. This document outlines the conceptual decision workflow behind PandaClaws Shopping and its honest data boundaries.

> **Disclosure**: Hosted backend infrastructure, ranking algorithms, and proprietary prompt and UI systems remain proprietary to **Selekt AI Labs Corporation**. This page documents the public, verifiable principles and user-visible audit workflow.

---

## 1. The 6-Stage Evidence-Based Decision Workflow

Rather than stopping at a single list of links, PandaClaws Shopping guides shoppers through six structured stages:

1. **Understand** — Clarify the buyer's real usage context, non-negotiable constraints, and category pitfalls before chasing marketing buzzwords. Every new category opens with a concise three-part pitfall lens:
   - **Spec Demystifier**: Separates meaningful engineering specs from inflated or misleading marketing claims.
   - **Hidden Ownership & Safety Regret**: Surfaces recurring failure modes, proprietary consumable costs, compatibility mismatches, or safety rules early.
   - **Catalog-Snapshot Price-Tier Map**: Grounds realistic USD tiers using catalog snapshots so shoppers avoid both under-spec bargains and unnecessary overspend.
2. **Shortlist** — Retrieve Amazon US candidates under explicit user-confirmed filters (budget ceilings, brands, numeric specs, allergen exclusions) without silently inventing arbitrary thresholds.
3. **Compare** — Evaluate finalists side by side on concrete trade-offs rather than declaring an artificial winner when two options optimize different needs.
4. **Audit** — Run the **3-in-1 Pre-Buy Audit** on the leading candidate before committing.
5. **Optimize** — If an audit reveals an inflated price, recurring hardware flaw, variant price jump, or overspend relative to actual needs, pivot to a verified alternative or suggest waiting.
6. **Decide** — Close with a compact, transparent buying brief summarizing verified strengths, known compromises, and exact items to verify at Amazon US checkout.

For **owned-item troubleshooting, routine upkeep, or supply needs**, the workflow leads with practical maintenance or repair advice first and only bridges to optional Amazon US supplies or replacement picks when helpful.

---

## 2. The 3-in-1 Pre-Buy Audit Concept

Before recommending a leading product as a confident buy, PandaClaws Shopping checks three independent evidence angles on the exact target item:

### Price History Audit (`analyze_price`)
- Inspects **30-day, 90-day, and 365-day** Amazon US catalog-snapshot price windows to frame clear **`Buy Now` vs. `Wait` vs. `Unverifiable`** timing verdicts.
- Distinguishes genuine price drops from "fake discounts" where a listing advertises a steep percent off an artificially high reference price while sitting above its typical 90-day snapshot price.
- Never fabricates price forecasts, cross-retailer lowest-price guarantees, or all-time-low claims beyond observed window history.

### Aspect-Level Review Audit (`analyze_reviews`)
- Breaks buyer feedback into concrete aspects (such as build durability, leakage, battery longevity, noise, or fit) with explicit positive and negative mention counts plus bounded excerpts.
- Balances critical (`1–3★`) and positive buyer excerpts against full listing aspect signals instead of cherry-picking top five-star comments, and explicitly discloses coverage gaps whenever low-star excerpts are unavailable to corroborate a negative aspect.
- Treats star ratings with caution: a 4.4-star listing can still hide a concentrated failure pattern (for example, gasket leaks or premature motor burnout) that matters deeply to a specific buyer.
- Recognizes that mention counts reflect observed buyer comments rather than statistically audited defect rates, and missing aspects do not prove the absence of an issue.

### Same-Listing Variant Audit (`select_variant`)
- Inspects sibling child variants under the same parent listing (color, size, capacity, wattage, or pack count).
- Catches common bait-and-switch traps where the headline catalog price belongs to an entry-level size or unpopular color while the buyer's needed variant jumps well above budget.
- Verifies that required numeric specs and attributes hold on the **exact child item**, never assuming a parent title applies to every sibling option.

---

## 3. Catalog Evidence Integrity & Noise Filtering

Amazon US catalog feeds frequently contain noisy search matches and contradictory seller metadata. PandaClaws Shopping applies two conceptual integrity safeguards before shortlisting:

- **Cross-Source Spec Corroboration & Dirty Catalog Quarantine**: Key physical specifications—such as capacity, operating temperature, wattage, battery capacity, dimensions, weight, screen size, noise level, memory/storage, form factor, and fragrance-free claims—are checked across product titles, highlights, and structured catalog attributes. When structured attributes contradict listing text (for example, conflicting capacity units, implausible temperature figures, or mislabeled form factors), the conflicting attribute is quarantined and disclosed as unverified rather than trusted blindly.
- **Accessory Separation & Default Refurbished Exclusion**: Main-product discovery separates what a listing *actually is* from `"compatible with..."` accessories, liners, or replacement parts so shoppers looking for a core appliance or device are not flooded with parts. Refurbished, renewed, and used listings are excluded by default unless the shopper explicitly asks for them.

---

## 4. Anti-Overspend & High-Stakes Guardrails

- **Anti-Overspend & Upkeep-First Discipline**: When a shopper's real usage does not require flagship tiers, PandaClaws Shopping highlights where spending less achieves equivalent practical value—and calls out hidden multi-year Total Cost of Ownership (TCO) such as proprietary air purifier filters, water cartridges, or ink refills. For items a buyer already owns, maintenance or replacement-part guidance comes before suggesting a full replacement.
- **Safety & Medical Triage Boundary**: Urgent medical or acute safety situations are never treated as shopping prompts; the assistant escalates safely without pushing products.
- **Allergen & Ingredient Strictness**: Allergen exclusions require explicit affirmative free-from declarations rather than keyword assumptions. Unconfirmed listings remain marked as unverified rather than silently passed.
- **Safety-Critical & Fitment Categories**: For high-stakes items such as infant car seats, used or open-box offers are treated as safety red lines. For automotive Year/Make/Model/Engine (YMME) parts and device ecosystems (voltage, wattage, mounts), exact compatibility is verified or explicitly flagged for buyer confirmation rather than guessed.

---

## 5. Honest Catalog-Snapshot Boundaries

Transparency about limitations is core to evidence-based shopping:

- **Not Real-Time Checkout Feeds**: PandaClaws Shopping uses **catalog-snapshot USD prices** and snapshot availability rather than live checkout prices and does not provide live stock feeds.
- **Amazon US / USD Scope Only**: Currency conversion and non-US Amazon storefronts are outside scope.
- **Final Checkout Verification**: Coupons, lightning deals, third-party seller changes, shipping fees, regional sales tax, and seller inventory can shift between a catalog snapshot and checkout. Buyers should always confirm final price, seller, and delivery details directly on Amazon US before placing an order.

---

## Related Documents

- [Public MCP Tools Reference](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/tools-reference.md)
- [Illustrative Sample Buying Briefs](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/examples/sample-buying-briefs.md)
- [`US-ShopEval` Open Shopping Benchmark](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md)
- [Extended FAQ](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/faq.md)
