# Security Policy

**PandaClaws Shopping** is built by **Selekt AI Labs Corporation** as a strictly read-only Amazon US product research assistant.

## Core Security Boundaries

- **100% Read-Only Tool Surface**: All 9 public Model Context Protocol (MCP) tools listed in [`schemas/mcp-tools.public.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/schemas/mcp-tools.public.json) are read-only (`read_only: true`). None of the tools modify external accounts, place orders, or alter shopping carts.
- **Zero Payment Processing**: PandaClaws Shopping never collects payment cards, billing addresses, bank details, or checkout credentials.
- **Zero Amazon Account Access**: PandaClaws Shopping never requests Amazon account passwords, browser cookies, session tokens, or Amazon OAuth permissions.
- **Catalog-Snapshot Data Boundary**: Pricing and availability come from catalog snapshots rather than live authenticated checkout sessions. Shoppers always verify final checkout prices, seller eligibility, and stock directly on Amazon US.
- **Independent Service**: PandaClaws Shopping is an independent research tool and is not affiliated with or endorsed by Amazon.com, Inc.

## Reporting a Vulnerability

If you discover a security vulnerability, data-exposure issue, or policy compliance concern affecting PandaClaws Shopping or this public repository, please report it responsibly rather than opening a public issue:

- **Official Support & Security Contact**: [https://shopping.pandaclaws.ai/support](https://shopping.pandaclaws.ai/support)

Please include:
1. A concise description of the issue and affected surface (public repository file, schema, or hosted shopping experience).
2. Clear reproduction steps or proof-of-concept details (without sensitive personal data or active credentials).
3. Any suggested remediation or impact assessment.

We aim to acknowledge security reports promptly and coordinate disclosure after a fix is verified.

## Scope Exclusions

This repository publishes the sanitized public MCP contract, documentation, and `US-ShopEval` benchmark suite—including synthetic cases ([`cases.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/cases.json)), synthetic fixtures ([`fixtures.json`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/fixtures.json)), and the zero-dependency evaluation runner ([`run_eval.py`](https://github.com/pandaclaws-ai/pandaclaws-shopping/blob/main/benchmarks/us-shopping-eval/run_eval.py))—only. Automated scanning of third-party marketplaces or unauthorized load testing against hosted infrastructure is out of scope.
