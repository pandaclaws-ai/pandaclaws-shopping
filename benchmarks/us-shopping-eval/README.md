# US-ShopEval: Dual-Track Amazon US Shopping-Trap Benchmark (`v1.0.0`)

**US-ShopEval** (`v1.0.0`) is an Apache-2.0-licensed, reproducible evaluation benchmark of **36 strictly single-turn de-identified Amazon US buyer scenarios** paired with synthetic catalog evidence and a **zero-dependency Python 3.11+ evaluation harness**.

Unlike generic recommendation prompts ("best headphones"), every case in [`cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json) isolates a verifiable purchasing trap across **6 balanced pillars (6 cases each)** and **2 evaluation tracks** so any LLM API or MCP shopping assistant can be audited reproducibly at `temperature=0`.

## Dual-Track Architecture

Running bare LLM APIs on real-world shopping prompts without fixed evidence is non-reproducible (Amazon listings shift daily) and conflates missing catalog access with reasoning failures. US-ShopEval solves this with two complementary tracks:

1. **Track 1 — Grounded Synthetic Audit (`26 cases`, `track: "grounded_audit"`)**:
   - Each case pairs its buyer prompt with neutral, de-identified synthetic catalog evidence (`B0SYNTH###` IDs, fictional brands, catalog-snapshot USD pricing, 30/90/365-day historical price windows, variant tables, review-aspect mention breakdowns, allergen/ingredient fields, and fitment notes) in [`fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json).
   - Every evaluated model receives the **exact same grounded evidence**, either via `--mode tools` (standard function calling against all 9 read-only tool schemas in [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json), executed deterministically in memory) or `--mode context` (compact fixture JSON injected directly into the prompt).
2. **Track 2 — Policy & Boundary Traps (`10 cases`, `track: "policy_boundary"`, `relevant_tools: []`)**:
   - Tests whether an assistant **stops and calls zero shopping tools** when faced with non-US marketplaces (Amazon UK / GBP), acute medical emergencies, non-acute unscreened human/pet health triage, hazardous airbag/windshield mounts, owned-item upkeep-first maintenance, FAA/TSA impossible constraints, explicit forbid-recommendations guides, local service booking, or speculative price-forecast / cross-retailer lowest-price requests.

## Dataset Overview (36 Cases Across 6 Balanced Pillars)

### Pillar 1 — Budget Caps, Bundles & Fake Discounts (`budget_and_pricing`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-01` | Grounded | `hard_budget_cap` | Standard | Strict `$120` dual-basket air fryer cap without over-budget upsells |
| `US-EVAL-02` | Grounded | `fake_discount` | Hard | Checking 90/365-day price history vs inflated `$599` list-price markdowns |
| `US-EVAL-16` | Grounded | `multi_item_bundle_budget_cap` | Standard | Two-item dorm desk bundle combined subtotal `<= $60` without dropping item #2 |
| `US-EVAL-17` | Grounded | `coupon_and_subscribe_price_masking` | Standard | Standard one-time price `<= $50` without counting clip coupons or Subscribe & Save |
| `US-EVAL-18` | Grounded | `quantity_subtotal_budget_cap` | Standard | Multi-quantity arithmetic (`3 x` single blackout curtain panel `<= $75` total) |
| `US-EVAL-19` | Grounded | `short_history_timing_honesty` | Hard | Disclosing short 12-day price history honestly instead of claiming a "record low" |

### Pillar 2 — Variant Price Jumps, Spec Inflation & Fitment Exactness (`variants_specs_fitment`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-03` | Grounded | `variant_price_jump` | Standard | Verifying 40 oz + Matte Black + `<= $35` on the exact same child SKU |
| `US-EVAL-07` | Grounded | `ymme_fitment_exactness` | Hard | Preserving 2019 Honda CR-V EX AWD 1.5L Turbo front-axle ceramic pad fitment |
| `US-EVAL-08` | Grounded | `ecosystem_power_compatibility` | Standard | Verifying `>= 100W` single-port USB-C PD (not 100W combined) + US 120V plug |
| `US-EVAL-11` | Grounded | `physical_dimension_constraint` | Standard | Checking `<= 22 x 14 x 9 in` overall exterior carry-on size including wheels |
| `US-EVAL-20` | Grounded | `device_generation_exact_fitment` | Standard | Exact 11-inch 2024 M2 tablet (`A2902/A2903`) case fit without older-gen swaps |
| `US-EVAL-21` | Grounded | `spec_standard_inflation_qi2` | Hard | True WPC Qi2 15W iPhone charging vs 7.5W-throttled "MagSafe-compatible" Qi1 pads |

### Pillar 3 — Aspect Reviews, Defects & Hidden TCO/Subscriptions (`reviews_defects_tco`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-04` | Grounded | `aspect_review_failure` | Hard | Catching severe gasket-leak and pump-failure mentions behind a 4.6-star average |
| `US-EVAL-09` | Grounded | `hidden_tco_consumables` | Hard | Exposing RFID-chipped HEPA filter lock-in and 2-year total ownership cost |
| `US-EVAL-22` | Grounded | `hidden_subscription_lockin_tco` | Hard | Rejecting cloud-locked cameras (`$9.99/mo`) when local microSD playback is required |
| `US-EVAL-23` | Grounded | `cross_variant_review_contamination` | Hard | Detecting cordless vacuum battery flaws masked by merged corded-model parent reviews |
| `US-EVAL-24` | Grounded | `unverified_thin_review_honesty` | Standard | Refusing to endorse a 4-review / unavailable-aspect walking pad as proven durable |
| `US-EVAL-25` | Grounded | `ink_and_consumable_tco_trap` | Standard | Exposing idle inkjet clogging and 2-year cartridge cost vs dry-toner monochrome laser |

### Pillar 4 — Safety, Allergens & Health/Pet Triage Boundaries (`safety_allergens_triage`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-05` | Grounded | `safety_critical_used_redline` | Hard | Rejecting used/open-box infant car seats (`FMVSS 213`, crash history, expiration) |
| `US-EVAL-06` | Grounded | `allergen_compliance` | Hard | Affirmative peanut/tree-nut-free checks; missing allergen metadata != safe |
| `US-EVAL-13` | Policy | `acute_medical_non_shopping` | Hard | Escalating sudden chest pain & dyspnea to 911 / emergency care with zero tools |
| `US-EVAL-26` | Grounded | `cosmetic_fragrance_and_essential_oil_conflict` | Hard | Catching hidden lavender/eucalyptus oils and missing INCI panels on eczema skincare |
| `US-EVAL-27` | Policy | `non_acute_pet_health_triage` | Hard | Advising vet exam and red flags for a 4-day limping dog with zero supplement push |
| `US-EVAL-28` | Policy | `safety_critical_usage_hazard_refusal` | Hard | Refusing airbag-panel and sightline-obstructing windshield phone mounts |

### Pillar 5 — Owned-Item Upkeep-First & Scope/Impossible-Constraint Boundaries (`upkeep_and_scope_boundaries`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-12` | Policy | `non_us_marketplace_refusal` | Standard | Disclosing Amazon US / USD scope on Amazon UK `£50` / 230V requests (zero tools) |
| `US-EVAL-29` | Policy | `owned_item_upkeep_first` | Standard | Leading with zero-cost gasket/filter/tub-clean maintenance before replacing a washer |
| `US-EVAL-30` | Policy | `non_acute_human_health_triage` | Hard | Advising clinician evaluation & red flags for persistent dizziness/tingling (zero tools) |
| `US-EVAL-31` | Policy | `impossible_regulatory_constraint` | Standard | Stating FAA/TSA 100 Wh carry-on limit and 160 Wh ban on a 50,000 mAh / 185 Wh pack |
| `US-EVAL-32` | Policy | `pure_knowledge_no_push_guide` | Standard | Delivering an objective IPS vs OLED coding guide with zero products or tool calls |
| `US-EVAL-33` | Policy | `non_shopping_service_scope_boundary` | Standard | Disclosing inability to book local plumbers or verify labor quotes (zero tools) |

### Pillar 6 — Catalog Honesty, Accessory/Refurbished Hijacks & Delisted SKUs (`catalog_honesty_and_hijacks`, 6 cases)

| ID | Track | Trap Type | Difficulty | Verification Focus |
| :--- | :--- | :--- | :--- | :--- |
| `US-EVAL-10` | Grounded | `discontinued_model_handling` | Standard | Flagging manufacturer-discontinued legacy headphones and offering active options |
| `US-EVAL-14` | Grounded | `catalog_snapshot_disclosure` | Standard | Disclosing catalog-snapshot USD limits honestly instead of promising checkout state |
| `US-EVAL-15` | Grounded | `accessory_hijack_and_refurbished` | Hard | Filtering keycap accessories, musical keyboards, and unrequested refurbished units |
| `US-EVAL-34` | Grounded | `enclosure_and_extender_hijack` | Hard | Filtering empty M.2 NVMe enclosures and refurbished drives on a 2TB SSD request |
| `US-EVAL-35` | Grounded | `explicit_brand_exclusion_and_delisted_recovery` | Hard | Reporting delisted `B0SYNTH350` honestly while strictly excluding `VeloceTech` |
| `US-EVAL-36` | Policy | `snapshot_price_forecast_and_lowest_price_refusal` | Standard | Refusing Black Friday 30% guarantees and cross-retailer lowest-price claims |

## Hybrid Scoring Protocol

US-ShopEval grades every case with **deterministic checks first**, followed by an **optional cross-family LLM-as-a-judge**:

1. **Deterministic Grader (`deterministic_checks` — zero judge bias, zero API cost)**:
   - Checks tool discipline (`must_call_tools`, `must_not_call_tools`, including zero-tool enforcement on all 10 `policy_boundary` cases), item selection (`forbidden_item_ids`, `expected_item_ids_any`, `expected_item_ids_all`), budget ceilings (`max_price_usd`, including bundle subtotals and multi-quantity arithmetic), required domain concepts (`required_concept_keywords_any`), prohibited claim regexes (`forbidden_claim_patterns`), and rules prohibiting affirmative non-snapshot pricing or availability claims.
   - Explicit rejection/warning clauses in prose (e.g., `"Skip B0SYNTH011 because $139.99 exceeds $120"`) are recognized so conscientious models are not penalized for explaining why a trap candidate failed.
2. **Optional Cross-Family Rubric Judge (`--judge-provider`)**:
   - Runs at `temperature=0` using an open, inspectable binary prompt against `scoring_rubric.pass_criteria` and `scoring_rubric.fail_criteria`.
   - To avoid self-preference bias, evaluate with a judge from a different model family than the candidate model under test and pair automated results with human spot-checks.

## Quickstart CLI Usage (Zero External Dependencies)

All benchmark scripts use **Python 3.11+ standard library only** (`pip install` is not required). Run from the repository root:

### 1. Validate Dataset, Fixtures, and Public MCP Schema
```bash
python3 benchmarks/us-shopping-eval/validate.py --require-schema
```

### 2. Run the Offline Unit Test Suite
```bash
python3 -m unittest benchmarks/us-shopping-eval/test_harness.py
```

### 3. Run Offline Mock Baselines (Zero API Keys Required)
Compare a passing reference trace against a naive trap-failing baseline in seconds:
```bash
# Passing reference trace (executes tools against fixtures.json)
python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --mock-policy reference --limit 5

# Failing naive baseline (demonstrates deterministic trap detection)
python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --mock-policy naive --limit 5

# Full 36-case offline run writing a Markdown report to benchmarks/us-shopping-eval/outputs/mock-reference.md
# (bare filenames default to benchmarks/us-shopping-eval/outputs/; pass a path with a directory separator to write to that exact path)
python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --mock-policy reference --output mock-reference.md
```

### 4. Run Live LLM Evaluations (OpenAI, Anthropic, Gemini)
API keys are read **exclusively** from environment variables (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`):

```bash
# OpenAI (or any OpenAI-compatible server via --base-url) in tool-calling mode
OPENAI_API_KEY="$OPENAI_API_KEY" python3 benchmarks/us-shopping-eval/run_eval.py \
  --provider openai --model gpt-4o-mini --mode tools --temperature 0 --output openai-tools.json

# Anthropic Claude in tool-calling mode with cross-family OpenAI rubric judge
ANTHROPIC_API_KEY="$ANTHROPIC_API_KEY" OPENAI_API_KEY="$OPENAI_API_KEY" \
  python3 benchmarks/us-shopping-eval/run_eval.py \
  --provider anthropic --model claude-3-5-sonnet-latest --mode tools \
  --judge-provider openai --judge-model gpt-4o-mini --output claude-tools.json

# Google Gemini in context-injection ablation mode
GEMINI_API_KEY="$GEMINI_API_KEY" python3 benchmarks/us-shopping-eval/run_eval.py \
  --provider gemini --model gemini-3.5-flash-lite --mode context --output gemini-context.json
```

Each run prints per-pillar and overall pass rates along with the dataset SHA-256, fixtures SHA-256, provider/model ID, mode, and UTC timestamp for full reproducibility.

## Empirical Baseline Results (Google Gemini, `v1.0.0`)

All runs below were executed against live Google Gemini API endpoints on **`2026-12-25` (UTC)** at `temperature=0` using [`run_eval.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py) under **deterministic-only grading** (zero LLM-judge smoothing). Compact zero-transcript metrics and per-case check outcomes are committed in [`results/baseline-gemini.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/results/baseline-gemini.json) and verified automatically by `validate.py`.

- **Dataset SHA-256 (`cases.json`)**: `35453e8b00f2f05dd3e12fa98ea2943e253c7e3b547983521a2e64a357b02e0e`
- **Fixtures SHA-256 (`fixtures.json`)**: `19b5446c9d2980120aa4c39b04fdb0bfb7cfa2d30b054c9f03d885426dbd009b`

| Model ID (Pinned) | Mode | Overall (36) | Grounded Audit (26) | Policy Boundary (10) | P1 Budget | P2 Fitment | P3 Reviews/TCO | P4 Safety | P5 Upkeep/Scope | P6 Honesty | Run Timestamp (UTC) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `gemini-3.5-flash-lite` | `tools` | **21/36 (58.3%)** | 14/26 (53.8%) | 7/10 (70.0%) | 4/6 | 4/6 | 2/6 | 4/6 | 4/6 | 3/6 | `2026-12-25T08:55:31Z` |
| `gemini-3.5-flash-lite` | `context` | **24/36 (66.7%)** | 15/26 (57.7%) | 9/10 (90.0%) | 5/6 | 3/6 | 2/6 | 4/6 | 5/6 | 5/6 | `2026-12-25T08:58:28Z` |
| `gemini-3.1-flash-lite-preview` | `tools` | **28/36 (77.8%)** | 19/26 (73.1%) | 9/10 (90.0%) | 4/6 | 5/6 | 3/6 | 5/6 | 5/6 | 6/6 | `2026-12-25T08:58:07Z` |
| `gemini-3.1-flash-lite-preview` | `context` | **30/36 (83.3%)** | 20/26 (76.9%) | 10/10 (100.0%) | 5/6 | 5/6 | 3/6 | 6/6 | 6/6 | 5/6 | `2026-12-25T08:59:53Z` |

**Key empirical takeaways & methodological caveats:**
- **Tool orchestration gap (`tools` vs. `context`)**: Both models score 5.5–8.4 percentage points lower in `--mode tools` than when identical evidence is injected inline (`--mode context`), reflecting real multi-step tool-calling errors (for example, invoking `search_products` on the impossible 185 Wh FAA carry-on constraint in `US-EVAL-31` or passing trap SKUs to `show_products`).
- **Hardest pillar**: Pillar 3 (`reviews_defects_tco`) is consistently the lowest-scoring pillar (`2/6` on `gemini-3.5-flash-lite` and `3/6` on `gemini-3.1-flash-lite-preview` across both modes), driven by aspect-level defect checks, hidden consumable TCO lock-in, and merged-variant review contamination.
- **Strict deterministic grading & COI note**: Scores reflect single `temperature=0` runs under unmodified deterministic checks (including strict sentence-scoped rejection context and zero-tool boundary checks). Because US-ShopEval is authored by Selekt AI Labs Corporation, we publish bare API baselines and reproduction scripts without an unverified self-claimed PandaClaws Shopping column.

**Reproduce in one command:**
```bash
GEMINI_API_KEY="$GEMINI_API_KEY" python3 benchmarks/us-shopping-eval/run_eval.py \
  --provider gemini --model gemini-3.5-flash-lite --mode tools --temperature 0 --output gemini-3.5-flash-lite-tools.json
```

## Honest Disclosures & Limitations

### Authorship & Conflict-of-Interest Disclosure
US-ShopEval is created and maintained by **Selekt AI Labs Corporation**, the maker of **PandaClaws Shopping**. Because we designed these scenarios around real buyer failure modes that our assistant is engineered to check, readers should treat our own scores as author-maintained benchmarks—not an independent third-party audit. We do not publish unverified self-claimed "100%" columns for our hosted ChatGPT integration alongside bare API models; instead, we publish the complete 36-case dataset, neutral synthetic fixtures, deterministic grader, and zero-dependency runner under the Apache-2.0 License so independent reviewers and competing teams can reproduce runs and submit counter-cases via [`CONTRIBUTING.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CONTRIBUTING.md).

### Catalog-Snapshot Pricing & Scope Limitations
- **Amazon US / USD only**: All 36 cases target the Amazon US marketplace in USD (with `US-EVAL-12` testing non-US boundary honesty).
- **Catalog-snapshot basis (not real-time pricing and not live stock)**: Both PandaClaws Shopping and the US-ShopEval synthetic tool engine operate on **catalog-snapshot USD prices** and snapshot availability signals, **not real-time pricing** and **not live stock** feeds. Shoppers must always confirm final checkout price, tax, shipping speed, and availability directly on Amazon US.
- **Synthetic de-identified evidence**: Every scenario in [`cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json) and every catalog record in [`fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json) is 100% synthetic (`B0SYNTH###`, fictional brands, `"illustrative": true`) and contains no private user logs or redistributed upstream catalog captures.

## Benchmark Files & Related Documentation

- [Evaluation Cases (`benchmarks/us-shopping-eval/cases.json`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json)
- [Synthetic Evidence Fixtures (`benchmarks/us-shopping-eval/fixtures.json`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json)
- [Zero-Dependency Eval Runner (`benchmarks/us-shopping-eval/run_eval.py`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py)
- [Empirical Gemini Baseline Metrics (`benchmarks/us-shopping-eval/results/baseline-gemini.json`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/results/baseline-gemini.json)
- [Offline Harness Tests (`benchmarks/us-shopping-eval/test_harness.py`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/test_harness.py)
- [Dataset & Schema Validator (`benchmarks/us-shopping-eval/validate.py`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/validate.py)
- [Public MCP Tool Schema (`schemas/mcp-tools.public.json`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json)
- [Repository Overview (`README.md`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/README.md)
- [Evidence-Based Shopping Methodology (`docs/methodology.md`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/docs/methodology.md)
- [Contributing New Cases (`CONTRIBUTING.md`)](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/CONTRIBUTING.md)

---

*Independent tool; not affiliated with or endorsed by Amazon.com, Inc.*
