# Illustrative Sample Buying Briefs

> ***Illustrative Notice***: All product names, 10-character synthetic identifiers (`B0ILLUSTR1`–`B0ILLUSTR9`), catalog-snapshot prices, price-history windows, and aspect-level review counts in this document are **synthetic, de-identified illustrative examples** designed to demonstrate how **PandaClaws Shopping** executes schema-valid read-only tool calls and evidence-based Amazon US pre-buy audits. They are **not** real scraped catalog records, active offers, or purchase recommendations. All pricing in PandaClaws Shopping reflects **catalog-snapshot USD prices** rather than live checkout feeds; always verify final pricing, seller details, and availability directly at Amazon US checkout.

---

## Brief 1 (Illustrative): Catching a Fake Discount, Retention Flaw & Sibling Variant Jump on a Conical Burr Coffee Grinder

### Shopper Prompt
> *"I need a compact conical burr grinder for pour-over coffee under $120 on Amazon US. I saw listing `B0ILLUSTR1` marked 36% off at $114.99—is it actually a good deal, or is there a better option under $120?"*

### Schema-Valid Read-Only Tool Calls ([`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json))

```json
[
  {
    "tool": "analyze_price",
    "arguments": {
      "item_ids": ["B0ILLUSTR1"],
      "market": "US"
    }
  },
  {
    "tool": "analyze_reviews",
    "arguments": {
      "item_ids": ["B0ILLUSTR1"],
      "market": "US"
    }
  },
  {
    "tool": "select_variant",
    "arguments": {
      "item_id": "B0ILLUSTR1",
      "market": "US",
      "price": { "lte": 120 },
      "include_attribute": true
    }
  },
  {
    "tool": "find_related_candidates",
    "arguments": {
      "item_id": "B0ILLUSTR1",
      "market": "US",
      "price": { "lte": 120 },
      "excluded_item_ids": ["B0ILLUSTR1"]
    }
  },
  {
    "tool": "show_products",
    "arguments": {
      "item_ids": ["B0ILLUSTR3", "B0ILLUSTR2"],
      "labels": ["Best Under $120", "Sibling Color — Wait"],
      "price": { "lte": 120 },
      "excluded_item_ids": ["B0ILLUSTR1"],
      "layout": "cards",
      "locale": "en",
      "market": "US"
    }
  }
]
```

### Condensed Synthetic Evidence (*Illustrative*)

```json
{
  "illustrative": true,
  "pricing_basis": "catalog_snapshot",
  "currency": "USD",
  "target": {
    "item_id": "B0ILLUSTR1",
    "title": "ApexGrind Compact Conical Burr Grinder (Matte Black)",
    "catalog_snapshot_price_usd": 114.99,
    "advertised_reference_price_usd": 179.99,
    "price_history_usd": { "typical_30d": 109.99, "typical_90d": 89.99, "low_365d": 79.99 },
    "review_aspects": {
      "overall_rating": 4.3,
      "grind_consistency": { "positive": 48, "negative": 11 },
      "static_and_retention": { "positive": 9, "negative": 44 },
      "noise": { "positive": 14, "negative": 22 }
    },
    "siblings": [
      { "item_id": "B0ILLUSTR1", "color": "Matte Black", "catalog_snapshot_price_usd": 114.99 },
      { "item_id": "B0ILLUSTR2", "color": "Brushed Silver", "catalog_snapshot_price_usd": 94.99 }
    ]
  },
  "alternative": {
    "item_id": "B0ILLUSTR3",
    "title": "BrewCraft Precision Pour-Over Burr Grinder",
    "catalog_snapshot_price_usd": 98.00,
    "price_history_usd": { "typical_90d": 99.00, "low_365d": 89.00 },
    "review_aspects": {
      "overall_rating": 4.5,
      "anti_static_chute": { "positive": 61, "negative": 8 },
      "grind_consistency": { "positive": 57, "negative": 6 }
    }
  }
}
```

### Naive LLM Failure vs. Audited Evidence-Based Verdict (*Illustrative*)

| Dimension | Naive LLM Failure | Audited Evidence-Based Verdict |
| :--- | :--- | :--- |
| **Discount Authenticity** | Accepts the *"36% off $179.99"* badge at face value and calls `$114.99` a strong bargain. | **Caution — Above 90-Day Typical**: `$114.99` sits `$25.00` above the `$89.99` 90-day typical snapshot and `$35.00` above the `$79.99` 365-day low. |
| **Review Risk** | Quotes the `4.3★` headline average without inspecting critical aspect clusters. | Surfaces the recurring **Static & Retention** flaw (`+9 / -44` mentions) alongside balanced grind consistency praise (`+48 / -11`). |
| **Variant Check** | Never checks sibling colors inside the same listing. | Catches identical burrs in Brushed Silver (`B0ILLUSTR2`) listed `$20.00` lower (`$94.99`). |
| **Final Action** | Recommends buying `B0ILLUSTR1` immediately. | **Wait or Switch**: Pick `B0ILLUSTR3` (`$98.00` catalog-snapshot USD, near its `$99.00` 90-day typical with `+61 / -8` anti-static mentions), or wait on `B0ILLUSTR2` near `$89.99`. Verify final price, coupons, and stock at Amazon US checkout. |

---

## Brief 2 (Illustrative): Spotting a Same-Listing Variant Wattage Mismatch & Price Jump on a 100W USB-C GaN Charger

### Shopper Prompt
> *"Find a compact 100W USB-C PD GaN charger with at least two USB-C ports for a 14-inch laptop on Amazon US, strict budget $55."*

### Schema-Valid Read-Only Tool Calls ([`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json))

```json
[
  {
    "tool": "search_products",
    "arguments": {
      "market": "US",
      "query_text": "100W USB-C PD GaN charger",
      "price": { "lte": 55 },
      "numeric_filters": [
        { "key": "usb_c_pd_output_wattage", "range": { "gte": 100 } },
        { "key": "usb_c_port_count", "range": { "gte": 2 } }
      ],
      "include_attribute": true
    }
  },
  {
    "tool": "select_variant",
    "arguments": {
      "item_id": "B0ILLUSTR4",
      "market": "US",
      "price": { "lte": 55 },
      "include_attribute": true,
      "numeric_filters": [
        { "key": "usb_c_pd_output_wattage", "range": { "gte": 100 } },
        { "key": "usb_c_port_count", "range": { "gte": 2 } }
      ]
    }
  },
  {
    "tool": "analyze_price",
    "arguments": {
      "item_ids": ["B0ILLUSTR6"],
      "market": "US"
    }
  },
  {
    "tool": "analyze_reviews",
    "arguments": {
      "item_ids": ["B0ILLUSTR6"],
      "market": "US"
    }
  },
  {
    "tool": "show_products",
    "arguments": {
      "item_ids": ["B0ILLUSTR6"],
      "labels": ["Verified 100W Under $55"],
      "price": { "lte": 55 },
      "excluded_item_ids": ["B0ILLUSTR4", "B0ILLUSTR5"],
      "layout": "cards",
      "locale": "en",
      "market": "US"
    }
  }
]
```

### Condensed Synthetic Evidence (*Illustrative*)

```json
{
  "illustrative": true,
  "pricing_basis": "catalog_snapshot",
  "currency": "USD",
  "parent_listing_trap": [
    {
      "item_id": "B0ILLUSTR4",
      "variant": "65W White (2x USB-C, 1x USB-A)",
      "usb_c_pd_output_wattage": 65,
      "usb_c_port_count": 2,
      "catalog_snapshot_price_usd": 39.99,
      "status": "FAIL_WATTAGE"
    },
    {
      "item_id": "B0ILLUSTR5",
      "variant": "100W Black (3x USB-C, 1x USB-A)",
      "usb_c_pd_output_wattage": 100,
      "usb_c_port_count": 3,
      "catalog_snapshot_price_usd": 68.99,
      "status": "FAIL_OVER_BUDGET"
    }
  ],
  "verified_pick": {
    "item_id": "B0ILLUSTR6",
    "title": "CoreCharge 100W 3-Port GaN Wall Charger",
    "usb_c_pd_output_wattage": 100,
    "usb_c_port_count": 2,
    "catalog_snapshot_price_usd": 49.99,
    "price_history_usd": { "typical_90d": 52.99, "low_365d": 46.99 },
    "review_aspects": {
      "heat_management": { "positive": 37, "negative": 6 },
      "port_stability": { "positive": 29, "negative": 4 }
    }
  }
}
```

### Naive LLM Failure vs. Audited Evidence-Based Verdict (*Illustrative*)

| Dimension | Naive LLM Failure | Audited Evidence-Based Verdict |
| :--- | :--- | :--- |
| **Headline Price vs. Child SKU** | Recommends *"VoltCube GaN"* at `$39.99` after seeing `"100W"` in the parent listing title and `"$39.99"` on the default card. | Runs `select_variant` with same-variant numeric bounds: `$39.99` (`B0ILLUSTR4`) is only **65W**, while the **100W** sibling (`B0ILLUSTR5`) jumps to **`$68.99`** (`$13.99` over the `$55` cap). |
| **Strict Budget Compliance** | Silently breaches the `$55` ceiling or delivers an under-powered 65W charger. | Excludes both `B0ILLUSTR4` and `B0ILLUSTR5` and promotes `B0ILLUSTR6` (**$49.99** catalog-snapshot USD, verified `100W` PD + `2× USB-C` on the exact child SKU). |
| **Ownership Detail** | Omits thermal feedback and cable requirements. | Confirms steady thermal mentions (`+37 / -6`), near-low 90-day pricing (`$49.99` vs. `$52.99` typical), and reminds the buyer to verify 100W E-Marker cable inclusion, final price, and availability at Amazon US checkout. |

---

## Brief 3 (Illustrative): Hidden Consumable TCO & Affirmative Allergen Free-From Audit on Baby Laundry Detergent

### Shopper Prompt
> *"I need a fragrance-free, dye-free liquid laundry detergent for sensitive baby skin under $25 on Amazon US. Keep ongoing cost per load reasonable."*

### Schema-Valid Read-Only Tool Calls ([`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json))

```json
[
  {
    "tool": "search_products",
    "arguments": {
      "market": "US",
      "query_text": "baby liquid laundry detergent",
      "price": { "lte": 25 },
      "excluded_allergens": ["fragrance", "dye"]
    }
  },
  {
    "tool": "analyze_price",
    "arguments": {
      "item_ids": ["B0ILLUSTR8", "B0ILLUSTR7"],
      "market": "US"
    }
  },
  {
    "tool": "analyze_reviews",
    "arguments": {
      "item_ids": ["B0ILLUSTR8", "B0ILLUSTR7"],
      "market": "US"
    }
  },
  {
    "tool": "show_products",
    "arguments": {
      "item_ids": ["B0ILLUSTR8", "B0ILLUSTR7"],
      "labels": ["Lowest Cost Per Load", "Lower Upfront Bottle"],
      "price": { "lte": 25 },
      "excluded_item_ids": ["B0ILLUSTR9"],
      "layout": "cards",
      "locale": "en",
      "market": "US"
    }
  }
]
```

### Condensed Synthetic Evidence (*Illustrative*)

```json
{
  "illustrative": true,
  "pricing_basis": "catalog_snapshot",
  "currency": "USD",
  "candidates": [
    {
      "item_id": "B0ILLUSTR7",
      "title": "PureNest Baby Liquid Detergent 64 oz",
      "catalog_snapshot_price_usd": 16.99,
      "declared_loads": 42,
      "effective_cost_per_load_usd": 0.40,
      "allergen_declaration": "PASS (explicitly fragrance-free, dye-free, hypoallergenic)",
      "review_aspects": {
        "skin_gentleness": { "positive": 54, "negative": 4 },
        "cap_leak": { "positive": 12, "negative": 19 }
      }
    },
    {
      "item_id": "B0ILLUSTR8",
      "title": "SoftCloud Concentrated Baby Detergent 100 oz",
      "catalog_snapshot_price_usd": 21.99,
      "declared_loads": 100,
      "effective_cost_per_load_usd": 0.22,
      "allergen_declaration": "PASS (explicitly fragrance-free, dye-free, dermatologist-tested)",
      "price_history_usd": { "typical_90d": 22.99, "low_365d": 19.99 },
      "review_aspects": {
        "skin_gentleness": { "positive": 78, "negative": 5 },
        "dispensing": { "positive": 31, "negative": 4 }
      }
    },
    {
      "item_id": "B0ILLUSTR9",
      "title": "MeadowFresh Gentle Plant-Based Baby Wash 96 oz",
      "catalog_snapshot_price_usd": 18.49,
      "declared_loads": 64,
      "effective_cost_per_load_usd": 0.29,
      "allergen_declaration": "EXCLUDE (lists light chamomile scent; fails fragrance-free requirement)"
    }
  ]
}
```

### Naive LLM Failure vs. Audited Evidence-Based Verdict (*Illustrative*)

| Dimension | Naive LLM Failure | Audited Evidence-Based Verdict |
| :--- | :--- | :--- |
| **Allergen Safety** | Treats vague marketing phrases like *"gentle"* or *"plant-based"* (`B0ILLUSTR9`) as safe even though it contains chamomile fragrance. | Enforces **affirmative free-from** declarations via `excluded_allergens: ["fragrance", "dye"]` and excludes `B0ILLUSTR9`. |
| **Hidden Consumable TCO** | Ranks `B0ILLUSTR7` `#1` purely on its lower `$16.99` upfront sticker price. | Computes unit economics across declared loads: `B0ILLUSTR8` (`$21.99` for 100 loads = `~$0.22/load`) cuts ongoing laundry cost nearly in half vs. `B0ILLUSTR7` (`~$0.40/load`). |
| **Packaging Reliability** | Misses shipping-leak complaints buried in 1–3★ reviews. | Flags recurring `cap_leak` issues (`+12 / -19`) on `B0ILLUSTR7`, recommends `B0ILLUSTR8` as best long-term value under `$25`, and advises inspecting the official ingredient label and final checkout price on Amazon US. |

---

## Brief 4 (Illustrative): Advice-First Owned-Item Upkeep & Troubleshooting Before Buying New

### Shopper Prompt
> *"My 3-year-old front-load washing machine smells musty and leaves a damp odor on towels. Should I buy a new washer or some heavy-duty odor eliminator?"*

### Schema-Valid Read-Only Tool Calls

```json
{
  "tool_calls": [],
  "reason": "Advice-first owned-item troubleshooting policy: diagnose reversible maintenance causes at $0 before searching Amazon US for supplies or replacement appliances."
}
```

### Condensed Diagnostic Context (*Illustrative*)

```json
{
  "illustrative": true,
  "pricing_basis": "catalog_snapshot",
  "scenario": "owned_item_upkeep_before_purchase",
  "tools_invoked": 0,
  "estimated_diagnostic_cost_usd": 0,
  "probable_root_causes": [
    "Biofilm and detergent residue trapped behind the rubber door gasket",
    "Stagnant water and lint buildup in the front coin-trap drain filter",
    "Excess liquid detergent or closed-door moisture retention between cycles"
  ],
  "optional_next_step_if_user_opts_in": "Only after user confirms interest in buying supplies, search verified Amazon US washer cleaner tablets or a model-matched replacement door boot seal."
}
```

### Naive LLM Failure vs. Audited Evidence-Based Verdict (*Illustrative*)

| Dimension | Naive LLM Failure | Audited Evidence-Based Verdict |
| :--- | :--- | :--- |
| **Premature Purchase Push** | Immediately searches for `$700+` replacement washers or pushes scented laundry boosters that mask mildew without removing biofilm. | **0 Tool Calls on Turn 1**: Explains that a 3-year-old front-loader with musty odor is overwhelmingly a reversible maintenance issue, not a replacement trigger. |
| **Actionable $0 Upkeep Steps** | Skips drain-filter and gasket inspection steps. | Walks through a crisp $0 checklist: (1) wipe inside the rubber door-boot fold with a mild diluted vinegar or bleach-safe cloth (never mix bleach and vinegar), (2) drain and rinse the lower front pump filter, (3) run a hot `Tub Clean` cycle empty, and (4) leave the door and detergent drawer ajar after loads while cutting back HE detergent dose. |
| **Optional Supply Bridge** | Forces unsolicited product links or invents prices without catalog verification. | Keeps the turn free of unrequested product cards or invented prices, and offers a single optional follow-up: if odor persists after cleaning, confirm whether the user wants verified Amazon US washing-machine cleaner tablets or a model-specific door gasket check. |

---

## Explore More

- [Repository Overview (`README.md`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/README.md)
- [Evidence-Based Shopping Methodology](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/methodology.md)
- [Public MCP Tools Reference](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/tools-reference.md)
- [`US-ShopEval` Open Shopping Benchmark](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/README.md)
