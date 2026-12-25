# Contributing to PandaClaws Shopping (`US-ShopEval`)

We welcome community Pull Requests that expand and improve the open **US-ShopEval** Dual-Track shopping-trap benchmark ([`benchmarks/us-shopping-eval/cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json), [`benchmarks/us-shopping-eval/fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json), and [`benchmarks/us-shopping-eval/run_eval.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py)) or clarify public documentation.

## Contribution Rules

1. **De-Identified & Synthetic Only**: Every new benchmark case must be an original, de-identified English Amazon US shopper scenario (`"illustrative": true`) using synthetic `B0SYNTH###` IDs and fictional brands. Never submit scraped marketplace JSON, proprietary datasets, personal data, affiliate tracking links, or real order details.
2. **Dual-Track Structure & `deterministic_checks`**: Every case in [`cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json) must specify a valid `track` (`"grounded_audit"` or `"policy_boundary"`), a pillar, and objective `deterministic_checks` alongside `scoring_rubric`. Every `grounded_audit` case must also include matching synthetic catalog, price-history, review-aspect, or variant evidence in [`fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json).
3. **Catalog-Snapshot Honesty**: Expected behaviors and `deterministic_checks` must reflect catalog-snapshot USD pricing (not real-time pricing and not live stock) and advise verifying final price and availability at Amazon US checkout.
4. **Objective Pass/Fail Criteria**: Focus on verifiable buyer traps—such as budget discipline, bundle/multi-quantity subtotals, fake list-price discounts, same-listing variant price jumps, allergen declarations, vehicle YMME fitment, safety red lines, or hidden consumable/subscription costs.
5. **Exact Tool Names & `policy_boundary` (`relevant_tools: []`) Scopes**: Any entry in `relevant_tools` must match one of the 9 read-only tools defined in [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json). Use `relevant_tools: []` for Track 2 `policy_boundary` zero-tool cases, including:
   - Non-US marketplace / non-USD refusals
   - Acute medical emergencies and non-acute human or pet health triage
   - Owned-item upkeep-first maintenance
   - Impossible or regulatory constraints (such as FAA/TSA battery limits)
   - Pure-knowledge / forbid-recommendations buying guides
   - Non-shopping local service bookings
   - Hazardous usage or mount refusals (such as airbag-panel or sightline-blocking mounts)
   - Speculative price-forecast or cross-retailer lowest-price guarantee refusals
6. **Licensing**: By submitting a Pull Request, you agree that your contributions to this repository are licensed under the Apache License 2.0 per [`LICENSE`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/LICENSE) and subject to [`NOTICE`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/NOTICE).

## Local Validation Before Opening a PR

Run all three zero-dependency Python 3.11+ CI checks from the repository root and confirm each exits `0`:

```bash
python3 benchmarks/us-shopping-eval/validate.py --require-schema
python3 -m unittest benchmarks/us-shopping-eval/test_harness.py
python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --limit 5
```

For security or privacy reports, do not open a public PR or issue; follow [`SECURITY.md`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/SECURITY.md).
