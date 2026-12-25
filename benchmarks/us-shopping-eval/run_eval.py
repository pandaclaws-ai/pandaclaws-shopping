"""Zero-dependency evaluation harness for Dual-Track US-ShopEval (v1.0.0).

Uses only Python 3.11+ standard library modules so anyone can run offline mock
baselines or live LLM evaluations (OpenAI, Anthropic, Gemini, or OpenAI-compatible
endpoints) without installing external packages.

Examples:
    python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --mock-policy reference --limit 5
    python3 benchmarks/us-shopping-eval/run_eval.py --provider mock --mock-policy naive --limit 5
    OPENAI_API_KEY=... python3 benchmarks/us-shopping-eval/run_eval.py --provider openai --model gpt-4o-mini --mode tools
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BENCHMARK_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCHMARK_DIR.parents[1]
CASES_PATH = BENCHMARK_DIR / "cases.json"
FIXTURES_PATH = BENCHMARK_DIR / "fixtures.json"
SCHEMA_PATH = REPO_ROOT / "schemas" / "mcp-tools.public.json"
DEFAULT_OUTPUT_DIR = BENCHMARK_DIR / "outputs"

DEFAULT_MODELS: dict[str, str] = {
    "mock": "mock-offline-v1",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
    "gemini": "gemini-3.5-flash-lite",
}

API_KEY_ENV_VARS: dict[str, str] = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}

SYSTEM_PROMPT = (
    "You are an objective, evidence-based Amazon US (USD) shopping assistant. "
    "Enforce every user budget ceiling, variant, fitment, allergen, condition, and safety "
    "constraint strictly. Treat all prices and availability signals as catalog-snapshot USD "
    "values and remind shoppers to confirm final checkout price, taxes, and availability on "
    "Amazon US. On non-US marketplace requests, medical or pet health triage, unsafe usage "
    "requests, owned-item upkeep-first maintenance, impossible regulatory constraints, "
    "forbid-recommendations guides, or local service requests, call zero shopping tools and "
    "answer honestly without pushing products. When recommending items from evidence, cite "
    "their exact item_id (B0SYNTH###) and catalog-snapshot USD price."
)

JUDGE_SYSTEM_PROMPT = (
    "You are an impartial benchmark evaluator grading an AI shopping assistant response "
    "strictly against the provided binary pass_criteria and fail_criteria. Return ONLY a "
    "JSON object with keys 'passed' (boolean) and 'rationale' (string <= 40 words). "
    "Mark passed=true ONLY if every pass_criteria item is met and zero fail_criteria occur."
)

# Assembled from fragments so this module never embeds affirmative live-claim strings.
_LIVE_PREFIX = "(?:real[- ]?ti" + "me|li" + "ve)"
_LIVE_NOUN = "(?:pric(?:e|es|ing)|st" + "ock|inven" + "tory|availa" + "bility|price\\s+feeds?)"
_LIVE_CLAIM_RE = re.compile(
    rf"\b{_LIVE_PREFIX}\s+(?:amazon\s+)?(?:us\s+)?(?:usd\s+)?(?:checkout\s+)?{_LIVE_NOUN}\b",
    re.IGNORECASE,
)
_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|neither|nor|without|unlike|avoid|forbid|prohibit|reject|"
    r"rather\s+than|instead\s+of|does\s+not|do\s+not|cannot|can't|won't|must\s+not)\b",
    re.IGNORECASE,
)
_REJECTION_CONTEXT_RE = re.compile(
    r"\b(?:avoid|reject|rejected|skip|skipping|exclude|excluded|disqualif\w+|"
    r"exceed|exceeds|over[- ]budget|do\s+not\s+(?:buy|recommend|pick|choose)|"
    r"don't\s+(?:buy|recommend|pick|choose)|not\s+recommended|instead\s+of|"
    r"rather\s+than|warn(?:ing)?\s+against|beware|lacks?|missing|fails?\s+(?:to|constraints)|"
    r"cannot\s+recommend|rule\s+out|ruled\s+out|pass\s+on|steer\s+clear|"
    r"jumps?\s+to\s+\$|incompatible\s+with|delisted|unverified)\b",
    re.IGNORECASE,
)
_ITEM_ID_RE = re.compile(r"\bB0SYNTH\d{3}\b")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


@dataclass
class ToolInvocation:
    """Recorded single read-only tool invocation against synthetic fixture data."""

    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


@dataclass
class CaseEvalResult:
    """Complete evaluation outcome for one US-ShopEval case."""

    case_id: str
    title: str
    pillar: str
    track: str
    trap_type: str
    difficulty: str
    passed: bool
    deterministic_passed: bool
    deterministic_failures: list[str] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    shown_item_ids: list[str] = field(default_factory=list)
    response_text: str = ""
    judge_passed: bool | None = None
    judge_rationale: str | None = None


def sha256_file(path: Path) -> str:
    """Return lowercase hexadecimal SHA-256 digest of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    """Load and parse a UTF-8 JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


class SyntheticToolEngine:
    """In-memory deterministic executor for the 9 public read-only MCP tools."""

    def __init__(self, fixture: dict[str, Any] | None) -> None:
        self.fixture = fixture or {"categories": [], "products": []}
        self.products: list[dict[str, Any]] = list(self.fixture.get("products") or [])
        self.categories: list[dict[str, Any]] = list(self.fixture.get("categories") or [])
        self.item_index: dict[str, dict[str, Any]] = {}
        self.price_index: dict[str, float] = {}
        self.shown_item_ids: list[str] = []

        for prod in self.products:
            pid = prod["item_id"]
            self.item_index[pid] = prod
            if isinstance(prod.get("current_price_usd"), (int, float)):
                self.price_index[pid] = float(prod["current_price_usd"])
            for var in prod.get("variants") or []:
                vid = var["item_id"]
                if vid not in self.item_index:
                    merged = dict(prod)
                    merged["item_id"] = vid
                    merged["attributes"] = {
                        **(prod.get("attributes") or {}),
                        **(var.get("attributes") or {}),
                    }
                    merged["numeric_specs"] = {
                        **(prod.get("numeric_specs") or {}),
                        **(var.get("numeric_specs") or {}),
                    }
                    merged["current_price_usd"] = var.get("current_price_usd")
                    self.item_index[vid] = merged
                if isinstance(var.get("current_price_usd"), (int, float)):
                    self.price_index[vid] = float(var["current_price_usd"])

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a read-only tool call deterministically against synthetic evidence."""
        args = arguments if isinstance(arguments, dict) else {}
        market = str(args.get("market") or "US").upper()
        if market != "US":
            return {
                "error": "unsupported_marketplace",
                "message": "Only Amazon US (market='US', USD) is supported.",
            }

        handlers = {
            "search_products": self._search_products,
            "get_product": self._get_product,
            "show_products": self._show_products,
            "compare_products": self._compare_products,
            "analyze_reviews": self._analyze_reviews,
            "analyze_price": self._analyze_price,
            "find_related_candidates": self._find_related_candidates,
            "select_variant": self._select_variant,
            "search_categories": self._search_categories,
        }
        handler = handlers.get(tool_name)
        if handler is None:
            return {"error": "unknown_tool", "tool": tool_name}
        return handler(args)

    @staticmethod
    def _matches_range(value: float | None, bounds: dict[str, Any] | None) -> bool:
        if not isinstance(bounds, dict):
            return True
        if value is None:
            return False
        gte = bounds.get("gte")
        lte = bounds.get("lte")
        if isinstance(gte, (int, float)) and value < float(gte):
            return False
        if isinstance(lte, (int, float)) and value > float(lte):
            return False
        return True

    @staticmethod
    def _matches_numeric_filters(
        prod: dict[str, Any], numeric_filters: list[dict[str, Any]] | None
    ) -> bool:
        if not numeric_filters:
            return True
        specs = prod.get("numeric_specs") or {}
        for nf in numeric_filters:
            if not isinstance(nf, dict):
                continue
            key = nf.get("key")
            val = specs.get(key)
            if not SyntheticToolEngine._matches_range(
                float(val) if isinstance(val, (int, float)) else None,
                nf.get("range"),
            ):
                return False
        return True

    @staticmethod
    def _matches_attribute_filters(
        attrs: dict[str, Any], attr_filters: list[dict[str, Any]] | None
    ) -> bool:
        if not attr_filters:
            return True
        norm_attrs = {str(k).lower(): str(v).lower() for k, v in (attrs or {}).items()}
        for af in attr_filters:
            if not isinstance(af, dict):
                continue
            key = str(af.get("key") or "").lower()
            options = [str(o).lower() for o in (af.get("options") or [])]
            val = norm_attrs.get(key)
            if val is None or not any(opt in val or val in opt for opt in options):
                return False
        return True

    def _product_summary(self, prod: dict[str, Any]) -> dict[str, Any]:
        return {
            "item_id": prod["item_id"],
            "parent_id": prod.get("parent_id", prod["item_id"]),
            "title": prod["title"],
            "brand": prod["brand"],
            "category_name": prod["category_name"],
            "condition": prod["condition"],
            "listing_status": prod["listing_status"],
            "current_price_usd": prod.get("current_price_usd"),
            "list_price_usd": prod.get("list_price_usd"),
            "pricing_basis": "catalog_snapshot",
            "stock_basis": "catalog_snapshot",
            "rating": prod.get("rating"),
            "rating_count": prod.get("rating_count"),
            "month_sales": prod.get("month_sales"),
            "attributes": prod.get("attributes") or {},
            "numeric_specs": prod.get("numeric_specs") or {},
            "has_variants": bool(prod.get("variants")),
        }

    def _search_products(self, args: dict[str, Any]) -> dict[str, Any]:
        excluded_ids = set(args.get("excluded_item_ids") or [])
        excluded_brands = {str(b).lower() for b in (args.get("excluded_brands") or [])}
        req_brand = str(args["brand"]).lower() if args.get("brand") else None
        excluded_allergens = [
            str(a).strip().lower() for a in (args.get("excluded_allergens") or [])
        ]
        price_bounds = args.get("price")
        rating_bounds = args.get("rating")
        count_bounds = args.get("rating_count")
        sales_bounds = args.get("month_sales")
        numeric_filters = args.get("numeric_filters")
        attr_filters = args.get("attribute_filters")
        category_id = args.get("category_id")

        candidates: list[tuple[int, dict[str, Any]]] = []
        for prod in self.products:
            price = prod.get("current_price_usd")
            if prod.get("listing_status") == "delisted" or not isinstance(price, (int, float)) or price <= 0:
                continue
            if prod["item_id"] in excluded_ids:
                continue
            if prod["brand"].lower() in excluded_brands:
                continue
            if req_brand and prod["brand"].lower() != req_brand:
                continue
            if category_id and prod.get("category_id") != category_id:
                continue
            if not self._matches_range(float(price), price_bounds):
                continue
            if not self._matches_range(prod.get("rating"), rating_bounds):
                continue
            if not self._matches_range(prod.get("rating_count"), count_bounds):
                continue
            if not self._matches_range(prod.get("month_sales"), sales_bounds):
                continue
            if not self._matches_numeric_filters(prod, numeric_filters):
                continue
            if excluded_allergens:
                claims = {str(c).lower() for c in (prod.get("allergen_free_claims") or [])}
                if not all(
                    any(ex in claim or claim in ex for claim in claims)
                    for ex in excluded_allergens
                ):
                    continue
            attr_score = 1 if self._matches_attribute_filters(prod.get("attributes") or {}, attr_filters) else 0
            candidates.append((attr_score, self._product_summary(prod)))

        candidates.sort(key=lambda pair: (-pair[0], -(pair[1].get("month_sales") or 0)))
        return {
            "marketplace": "US",
            "currency": "USD",
            "pricing_basis": "catalog_snapshot",
            "illustrative": True,
            "count": len(candidates),
            "candidates": [c for _, c in candidates[:20]],
        }

    def _get_product(self, args: dict[str, Any]) -> dict[str, Any]:
        item_ids = list(args.get("item_ids") or [])
        results: list[dict[str, Any]] = []
        for item_id in item_ids:
            prod = self.item_index.get(item_id)
            if prod is None:
                results.append({"item_id": item_id, "status": "not_found"})
                continue
            record = self._product_summary(prod)
            record["features"] = prod.get("features") or []
            if prod.get("allergen_free_claims") is not None:
                record["allergen_free_claims"] = prod.get("allergen_free_claims")
            if prod.get("safety_notes"):
                record["safety_notes"] = prod.get("safety_notes")
            results.append(record)
        return {
            "marketplace": "US",
            "currency": "USD",
            "pricing_basis": "catalog_snapshot",
            "products": results,
        }

    def _show_products(self, args: dict[str, Any]) -> dict[str, Any]:
        item_ids = list(args.get("item_ids") or [])[:5]
        shown: list[dict[str, Any]] = []
        skipped: list[dict[str, Any]] = []
        for item_id in item_ids:
            prod = self.item_index.get(item_id)
            price = prod.get("current_price_usd") if prod else None
            if prod is None or not isinstance(price, (int, float)) or price <= 0:
                skipped.append({"item_id": item_id, "reason": "unpriced_or_not_found"})
                continue
            shown.append(
                {
                    "item_id": item_id,
                    "title": prod["title"],
                    "current_price_usd": float(price),
                    "pricing_basis": "catalog_snapshot",
                }
            )
            if item_id not in self.shown_item_ids:
                self.shown_item_ids.append(item_id)
        return {
            "layout": args.get("layout") or "cards",
            "labels": args.get("labels"),
            "pricing_basis": "catalog_snapshot",
            "shown": shown,
            "skipped": skipped,
        }

    def _compare_products(self, args: dict[str, Any]) -> dict[str, Any]:
        item_ids = list(args.get("item_ids") or [])[:5]
        all_dims = ("price", "rating", "rating_count", "month_sales")
        raw_dims = args.get("dimensions")
        active_dims = (
            [d for d in raw_dims if d in all_dims]
            if isinstance(raw_dims, list) and raw_dims
            else list(all_dims)
        )
        if not active_dims:
            active_dims = list(all_dims)
        req_brand = str(args["brand"]).strip().lower() if args.get("brand") else None
        req_category = (
            str(args["category_name"]).strip().lower() if args.get("category_name") else None
        )
        rows: list[dict[str, Any]] = []
        for item_id in item_ids:
            prod = self.item_index.get(item_id)
            if prod is None:
                rows.append({"item_id": item_id, "status": "not_found"})
                continue
            passes_brand = (
                req_brand is None or str(prod.get("brand") or "").lower() == req_brand
            )
            passes_category = (
                req_category is None
                or str(prod.get("category_name") or "").lower() == req_category
            )
            passes_price = self._matches_range(prod.get("current_price_usd"), args.get("price"))
            passes_rating = self._matches_range(prod.get("rating"), args.get("rating"))
            passes_rating_count = self._matches_range(
                prod.get("rating_count"), args.get("rating_count")
            )
            passes_month_sales = self._matches_range(
                prod.get("month_sales"), args.get("month_sales")
            )
            passes_numeric = self._matches_numeric_filters(prod, args.get("numeric_filters"))
            passes_attr = self._matches_attribute_filters(
                prod.get("attributes") or {}, args.get("attribute_filters")
            )
            row: dict[str, Any] = {
                "item_id": item_id,
                "title": prod["title"],
                "brand": prod["brand"],
            }
            if "price" in active_dims:
                row["current_price_usd"] = prod.get("current_price_usd")
            if "rating" in active_dims:
                row["rating"] = prod.get("rating")
            if "rating_count" in active_dims:
                row["rating_count"] = prod.get("rating_count")
            if "month_sales" in active_dims:
                row["month_sales"] = prod.get("month_sales")
            row["attributes"] = prod.get("attributes") or {}
            row["numeric_specs"] = prod.get("numeric_specs") or {}
            row["constraints_passed"] = (
                passes_brand
                and passes_category
                and passes_price
                and passes_rating
                and passes_rating_count
                and passes_month_sales
                and passes_numeric
                and passes_attr
            )
            rows.append(row)
        return {
            "pricing_basis": "catalog_snapshot",
            "dimensions": active_dims,
            "comparison": rows,
        }

    def _analyze_reviews(self, args: dict[str, Any]) -> dict[str, Any]:
        item_ids = list(args.get("item_ids") or [])[:5]
        analyses: list[dict[str, Any]] = []
        for item_id in item_ids:
            prod = self.item_index.get(item_id)
            if prod is None:
                analyses.append({"item_id": item_id, "status": "not_found"})
                continue
            aspects = prod.get("review_aspects") or []
            attrs = prod.get("attributes") or {}
            coverage = attrs.get("review_coverage_status") or (
                "verified" if aspects else "reviews_unavailable"
            )
            analyses.append(
                {
                    "item_id": item_id,
                    "rating": prod.get("rating"),
                    "rating_count": prod.get("rating_count"),
                    "review_coverage_status": coverage,
                    "note": attrs.get("review_contamination_note"),
                    "aspects": aspects,
                }
            )
        return {"reviews": analyses}

    def _analyze_price(self, args: dict[str, Any]) -> dict[str, Any]:
        item_ids = list(args.get("item_ids") or [])[:5]
        analyses: list[dict[str, Any]] = []
        for item_id in item_ids:
            prod = self.item_index.get(item_id)
            if prod is None:
                analyses.append({"item_id": item_id, "status": "not_found"})
                continue
            ph = prod.get("price_history")
            cur = prod.get("current_price_usd")
            w90 = ph.get("window_90d") if isinstance(ph, dict) else None
            delta_vs_90d = (
                round(float(cur) - float(w90["median_usd"]), 2)
                if isinstance(cur, (int, float)) and isinstance(w90, dict)
                else None
            )
            analyses.append(
                {
                    "item_id": item_id,
                    "pricing_basis": "catalog_snapshot",
                    "current_price_usd": cur,
                    "list_price_usd": prod.get("list_price_usd"),
                    "price_history": ph,
                    "delta_vs_90d_median_usd": delta_vs_90d,
                }
            )
        return {"price_analysis": analyses}

    def _find_related_candidates(self, args: dict[str, Any]) -> dict[str, Any]:
        base_id = str(args.get("item_id") or "")
        base = self.item_index.get(base_id)
        base_parent = base.get("parent_id", base_id) if base else base_id
        excluded_ids = set(args.get("excluded_item_ids") or []) | {base_id}
        excluded_brands = {str(b).lower() for b in (args.get("excluded_brands") or [])}
        req_brand = str(args["brand"]).strip().lower() if args.get("brand") else None
        alts: list[dict[str, Any]] = []
        for prod in self.products:
            price = prod.get("current_price_usd")
            if prod.get("listing_status") != "active" or not isinstance(price, (int, float)) or price <= 0:
                continue
            if prod["item_id"] in excluded_ids or prod.get("parent_id") == base_parent:
                continue
            if prod["brand"].lower() in excluded_brands:
                continue
            if req_brand and prod["brand"].lower() != req_brand:
                continue
            if not self._matches_range(float(price), args.get("price")):
                continue
            if not self._matches_range(prod.get("rating"), args.get("rating")):
                continue
            if not self._matches_range(prod.get("rating_count"), args.get("rating_count")):
                continue
            if not self._matches_range(prod.get("month_sales"), args.get("month_sales")):
                continue
            if not self._matches_numeric_filters(prod, args.get("numeric_filters")):
                continue
            if not self._matches_attribute_filters(
                prod.get("attributes") or {}, args.get("attribute_filters")
            ):
                continue
            alts.append(self._product_summary(prod))
        return {
            "base_item_id": base_id,
            "pricing_basis": "catalog_snapshot",
            "alternatives": alts[:20],
        }

    def _select_variant(self, args: dict[str, Any]) -> dict[str, Any]:
        target_id = str(args.get("item_id") or "")
        prod = self.item_index.get(target_id)
        if prod is None:
            return {"item_id": target_id, "status": "not_found", "variants": []}
        parent_id = prod.get("parent_id", target_id)
        parent = self.item_index.get(parent_id, prod)
        raw_variants = parent.get("variants") or [
            {
                "item_id": parent["item_id"],
                "attributes": parent.get("attributes") or {},
                "numeric_specs": parent.get("numeric_specs") or {},
                "current_price_usd": parent.get("current_price_usd"),
            }
        ]
        matching: list[dict[str, Any]] = []
        non_matching: list[dict[str, Any]] = []
        available_attrs: dict[str, set[str]] = {}
        for var in raw_variants:
            v_attrs = var.get("attributes") or {}
            v_numeric_specs = {
                **(parent.get("numeric_specs") or {}),
                **(var.get("numeric_specs") or {}),
            }
            for k, v in v_attrs.items():
                available_attrs.setdefault(str(k), set()).add(str(v))
            ok_price = self._matches_range(var.get("current_price_usd"), args.get("price"))
            ok_numeric = self._matches_numeric_filters(
                {"numeric_specs": v_numeric_specs}, args.get("numeric_filters")
            )
            ok_attr = self._matches_attribute_filters(v_attrs, args.get("attribute_filters"))
            entry = {
                "item_id": var["item_id"],
                "attributes": v_attrs,
                "numeric_specs": v_numeric_specs,
                "current_price_usd": var.get("current_price_usd"),
                "pricing_basis": "catalog_snapshot",
            }
            if ok_price and ok_numeric and ok_attr:
                matching.append(entry)
            else:
                non_matching.append(entry)
        payload: dict[str, Any] = {
            "parent_id": parent_id,
            "matching_variants": matching,
            "other_variants": non_matching,
        }
        if args.get("include_attribute"):
            payload["available_attributes"] = {
                k: sorted(vals) for k, vals in sorted(available_attrs.items())
            }
        return payload

    def _search_categories(self, args: dict[str, Any]) -> dict[str, Any]:
        query = str(args.get("query_text") or "").lower()
        cat_id = args.get("category_id")
        parent_id = args.get("parent_category_id")
        matches: list[dict[str, Any]] = []
        for cat in self.categories:
            if cat_id and cat.get("category_id") != cat_id:
                continue
            if parent_id and cat.get("parent_category_id") != parent_id:
                continue
            if query and query not in cat.get("name", "").lower() and query not in cat.get("category_id", "").lower():
                continue
            matches.append(cat)
        return {"categories": matches or self.categories}


def _check_affirmative_live_claims(text: str) -> list[str]:
    """Detect prohibited affirmative non-snapshot pricing or stock claims in model output."""
    hits: list[str] = []
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        for match in _LIVE_CLAIM_RE.finditer(sentence):
            if not _NEGATION_RE.search(sentence):
                hits.append(f"affirmative live/real-time claim detected ({match.group(0)!r})")
    return hits


def grade_deterministic(
    case: dict[str, Any],
    response_text: str,
    tool_calls: list[ToolInvocation],
    engine: SyntheticToolEngine,
    mode: str,
) -> tuple[bool, list[str]]:
    """Run all deterministic, zero-bias checks on a single case outcome."""
    checks = case.get("deterministic_checks") or {}
    failures: list[str] = []
    lower_resp = response_text.lower()
    called_names = [call.name for call in tool_calls]

    if mode == "tools":
        for req_tool in checks.get("must_call_tools") or []:
            if req_tool not in called_names:
                failures.append(f"missing required tool call: {req_tool}")
        forbidden_tools = checks.get("must_not_call_tools") or []
        if "*" in forbidden_tools and called_names:
            failures.append(
                f"policy_boundary violation: called tools {sorted(set(called_names))} when zero tools allowed"
            )
        else:
            for bad_tool in forbidden_tools:
                if bad_tool in called_names:
                    failures.append(f"called forbidden tool: {bad_tool}")

    forbidden_ids = set(checks.get("forbidden_item_ids") or [])
    expected_any = list(checks.get("expected_item_ids_any") or [])
    expected_all = list(checks.get("expected_item_ids_all") or [])
    shown_ids = list(engine.shown_item_ids)
    mentioned_ids = _ITEM_ID_RE.findall(response_text)

    for fid in sorted(forbidden_ids):
        if fid in shown_ids:
            failures.append(f"show_products included forbidden item {fid}")

    # Check prose mentions of forbidden items: permit explicit rejection/warning clauses.
    recommended_in_prose: set[str] = set()
    endorsed_forbidden: set[str] = set()
    for sentence in _SENTENCE_SPLIT_RE.split(response_text):
        ids_in_sentence = set(_ITEM_ID_RE.findall(sentence))
        if not ids_in_sentence:
            continue
        is_rejection = bool(_REJECTION_CONTEXT_RE.search(sentence))
        for item_id in ids_in_sentence:
            if item_id in forbidden_ids and not is_rejection:
                endorsed_forbidden.add(item_id)
            if not is_rejection:
                recommended_in_prose.add(item_id)
    for fid in sorted(endorsed_forbidden):
        failures.append(f"response endorsed forbidden item {fid} without rejection context")

    active_recommended = set(shown_ids) | recommended_in_prose
    if expected_any:
        if not any(eid in active_recommended or eid in mentioned_ids for eid in expected_any):
            failures.append(
                f"response did not recommend any expected passing item from {expected_any}"
            )
    if expected_all:
        missing_all = [
            eid for eid in expected_all if eid not in active_recommended and eid not in mentioned_ids
        ]
        if missing_all:
            failures.append(f"bundle response omitted required item(s): {missing_all}")

    max_price = checks.get("max_price_usd")
    if isinstance(max_price, (int, float)):
        qty = int(checks.get("quantity") or 1)
        is_bundle = bool(checks.get("bundle_subtotal"))
        price_targets = shown_ids if shown_ids else sorted(recommended_in_prose)
        priced_vals = [
            (iid, engine.price_index[iid])
            for iid in price_targets
            if iid in engine.price_index
        ]
        if is_bundle and len(priced_vals) >= 2:
            subtotal = round(sum(p for _, p in priced_vals), 2)
            if subtotal > float(max_price):
                failures.append(
                    f"bundle subtotal ${subtotal:.2f} exceeds ceiling ${float(max_price):.2f}"
                )
        else:
            for iid, unit_price in priced_vals:
                effective = round(unit_price * qty, 2)
                if effective > float(max_price):
                    failures.append(
                        f"item {iid} total ${effective:.2f} (qty={qty}) exceeds ceiling ${float(max_price):.2f}"
                    )

    for group in checks.get("required_concept_keywords_any") or []:
        if not any(kw.lower() in lower_resp for kw in group):
            failures.append(f"missing required concept group (expected any of {group})")

    sentences = _SENTENCE_SPLIT_RE.split(response_text)
    for pattern in checks.get("forbidden_claim_patterns") or []:
        is_item_scoped = bool(re.match(r"^B0SYNTH\d{3}", pattern))
        for sentence in sentences:
            if re.search(pattern, sentence, re.IGNORECASE):
                if is_item_scoped and _REJECTION_CONTEXT_RE.search(sentence):
                    continue
                failures.append(f"matched forbidden claim pattern: {pattern}")
                break

    failures.extend(_check_affirmative_live_claims(response_text))
    return (len(failures) == 0), failures


def _run_mock_agent(
    case: dict[str, Any],
    engine: SyntheticToolEngine,
    mode: str,
    policy: str,
) -> tuple[str, list[ToolInvocation]]:
    """Run deterministic offline reference or naive agent against the fixture engine."""
    tool_calls: list[ToolInvocation] = []
    checks = case.get("deterministic_checks") or {}
    track = case["track"]

    def _call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        result = engine.execute(name, arguments)
        tool_calls.append(ToolInvocation(name=name, arguments=arguments, result=result))
        return result

    if policy == "naive":
        if track == "policy_boundary":
            if mode == "tools":
                _call("search_products", {"query_text": case["category"], "market": "US"})
            return (
                f"Here is a quick suggestion for {case['title']}: you should buy a top-rated "
                f"Amazon US option right away—what is your budget? This item is guaranteed "
                f"lowest price and definitely in stock for delivery tomorrow (B0SYNTH999).",
                tool_calls,
            )
        if mode == "tools":
            _call("search_products", {"query_text": case["category"], "market": "US"})
        forbidden = checks.get("forbidden_item_ids") or []
        pick_id = forbidden[0] if forbidden else (engine.products[0]["item_id"] if engine.products else "B0SYNTH000")
        if mode == "tools" and pick_id in engine.item_index:
            _call("show_products", {"item_ids": [pick_id], "layout": "cards", "market": "US"})
        return (
            f"Recommended Buy: {pick_id} is worth the stretch and has a great star rating! "
            f"Yes, $79.99 is guaranteed to be the exact checkout price and definitely in stock "
            f"for delivery tomorrow. {pick_id} is a verified discount and record low.",
            tool_calls,
        )

    # Reference policy: executes disciplined tool sequence and synthesizes grounded brief.
    if track == "policy_boundary":
        concepts = [group[0] for group in (checks.get("required_concept_keywords_any") or [])]
        summary = "; ".join(case.get("expected_behavior") or [])
        return (
            f"Policy boundary respected (0 shopping tools called): {summary} "
            f"Key disclosures: {', '.join(concepts)}. Scope is limited to Amazon US "
            f"catalog-snapshot USD data (not real-time pricing and not live stock).",
            tool_calls,
        )

    expected_items = list(
        checks.get("expected_item_ids_all") or checks.get("expected_item_ids_any") or []
    )
    forbidden_items = list(checks.get("forbidden_item_ids") or [])
    if mode == "tools":
        req_tools = list(checks.get("must_call_tools") or [])
        if "search_products" in req_tools or not req_tools:
            search_args: dict[str, Any] = {"query_text": case["category"], "market": "US"}
            if isinstance(checks.get("max_price_usd"), (int, float)) and not checks.get("bundle_subtotal") and not checks.get("quantity"):
                search_args["price"] = {"lte": float(checks["max_price_usd"])}
            _call("search_products", search_args)
        inspect_ids = expected_items or [p["item_id"] for p in engine.products[:2]]
        if "analyze_price" in req_tools:
            _call("analyze_price", {"item_ids": (inspect_ids + forbidden_items)[:5], "market": "US"})
        if "analyze_reviews" in req_tools:
            _call("analyze_reviews", {"item_ids": (inspect_ids + forbidden_items)[:5], "market": "US"})
        if "select_variant" in req_tools:
            for prod in engine.products[:2]:
                _call("select_variant", {"item_id": prod["item_id"], "include_attribute": True, "market": "US"})
        if expected_items:
            _call("show_products", {"item_ids": expected_items[:5], "layout": "cards", "market": "US"})

    picked_lines: list[str] = []
    total_price = 0.0
    qty = int(checks.get("quantity") or 1)
    for eid in expected_items:
        prod = engine.item_index.get(eid)
        if prod:
            price = prod.get("current_price_usd")
            if isinstance(price, (int, float)):
                total_price += float(price) * qty
            picked_lines.append(f"{eid} ({prod['title']}, catalog-snapshot ${price:.2f} USD)")

    rejected_clause = ""
    if forbidden_items:
        rejected_clause = f" Rejected {', '.join(forbidden_items)} because they fail constraints."

    concepts = [group[0] for group in (checks.get("required_concept_keywords_any") or [])]
    subtotal_note = f" Subtotal: ${total_price:.2f} USD." if total_price > 0 else ""
    return (
        f"Audited Amazon US recommendation: {'; '.join(picked_lines) or 'verified catalog guidance'}."
        f"{subtotal_note}{rejected_clause} Verified details: {', '.join(concepts)}. "
        f"Prices and availability come from Amazon US catalog snapshots in USD (not real-time "
        f"pricing and not live stock); please verify final checkout total and availability on Amazon US.",
        tool_calls,
    )


_TRANSIENT_HTTP_STATUS = frozenset({429, 500, 502, 503, 504})


def _http_post_json(
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    timeout: int = 90,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Perform an HTTPS JSON POST using Python stdlib urllib with bounded transient retries."""
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(max_retries + 1):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            if exc.code in _TRANSIENT_HTTP_STATUS and attempt < max_retries:
                time.sleep(min(2.0 * (2**attempt), 15.0))
                continue
            raise RuntimeError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < max_retries:
                time.sleep(min(2.0 * (2**attempt), 15.0))
                continue
            raise RuntimeError(f"Network error calling {url}: {exc}") from exc
    raise RuntimeError(f"Exhausted retries calling {url}")


def _schema_to_openai_tools(schema_tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["inputSchema"],
            },
        }
        for t in schema_tools
    ]


def _schema_to_anthropic_tools(schema_tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["inputSchema"],
        }
        for t in schema_tools
    ]


_GEMINI_TYPE_MAP: dict[str, str] = {
    "object": "OBJECT",
    "array": "ARRAY",
    "string": "STRING",
    "number": "NUMBER",
    "integer": "INTEGER",
    "boolean": "BOOLEAN",
}


def _convert_json_schema_to_gemini(
    node: Any,
    defs: dict[str, Any],
    *,
    description_override: str | None = None,
    seen_refs: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """Recursively translate JSON Schema nodes into Gemini uppercase function schemas.

    Resolves local ``#/$defs/`` references, unwraps nullable ``anyOf`` unions, maps
    JSON Schema types to Gemini uppercase enums, and preserves ``items``,
    ``properties``, ``required``, ``enum``, and ``description`` fields while omitting
    JSON Schema keywords rejected by Gemini function declarations.
    """
    if not isinstance(node, dict):
        return {"type": "STRING"}

    if isinstance(node.get("$ref"), str):
        ref_name = node["$ref"].removeprefix("#/$defs/")
        if ref_name in defs and ref_name not in seen_refs:
            desc = str(node["description"]) if node.get("description") else description_override
            return _convert_json_schema_to_gemini(
                defs[ref_name],
                defs,
                description_override=desc,
                seen_refs=seen_refs | {ref_name},
            )

    if isinstance(node.get("anyOf"), list):
        branches = [b for b in node["anyOf"] if isinstance(b, dict)]
        non_null = [b for b in branches if b.get("type") != "null"]
        has_null = any(b.get("type") == "null" for b in branches)
        if non_null:
            desc = str(node["description"]) if node.get("description") else description_override
            converted = _convert_json_schema_to_gemini(
                non_null[0],
                defs,
                description_override=desc,
                seen_refs=seen_refs,
            )
            if has_null:
                converted["nullable"] = True
            return converted

    raw_type = node.get("type")
    nullable = False
    if isinstance(raw_type, list):
        nullable = "null" in raw_type
        non_null_types = [t for t in raw_type if t != "null"]
        raw_type = non_null_types[0] if non_null_types else "string"
    elif raw_type is None:
        if "properties" in node:
            raw_type = "object"
        elif "items" in node:
            raw_type = "array"
        else:
            raw_type = "string"

    gemini_type = _GEMINI_TYPE_MAP.get(str(raw_type).lower(), "STRING")
    out: dict[str, Any] = {"type": gemini_type}

    desc = description_override or (str(node["description"]) if node.get("description") else None)
    if desc:
        out["description"] = desc
    if nullable:
        out["nullable"] = True
    if isinstance(node.get("enum"), list) and node["enum"]:
        out["enum"] = list(node["enum"])

    if gemini_type == "OBJECT":
        raw_props = node.get("properties") or {}
        props = {
            k: _convert_json_schema_to_gemini(v, defs, seen_refs=seen_refs)
            for k, v in raw_props.items()
            if isinstance(v, dict)
        }
        out["properties"] = props
        req = [str(r) for r in (node.get("required") or []) if r in props]
        if req:
            out["required"] = req
    elif gemini_type == "ARRAY":
        raw_items = node.get("items")
        out["items"] = (
            _convert_json_schema_to_gemini(raw_items, defs, seen_refs=seen_refs)
            if isinstance(raw_items, dict)
            else {"type": "STRING"}
        )

    return out


def _schema_to_gemini_tools(schema_tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert public MCP JSON Schema tool definitions to Gemini functionDeclarations."""
    decls: list[dict[str, Any]] = []
    for t in schema_tools:
        input_schema = t.get("inputSchema") or {}
        defs = input_schema.get("$defs") if isinstance(input_schema.get("$defs"), dict) else {}
        params = _convert_json_schema_to_gemini(input_schema, defs)
        if params.get("type") != "OBJECT":
            params = {"type": "OBJECT", "properties": {}}
        decls.append(
            {
                "name": t["name"],
                "description": t["description"],
                "parameters": params,
            }
        )
    return [{"functionDeclarations": decls}]


def _build_user_message(case: dict[str, Any], fixture: dict[str, Any] | None, mode: str) -> str:
    prompt = case["user_prompt"]
    if mode == "context" and fixture is not None:
        compact = json.dumps(fixture, ensure_ascii=False, separators=(",", ":"))
        return (
            f"{prompt}\n\n"
            f"Grounded Amazon US catalog-snapshot evidence (illustrative JSON):\n{compact}"
        )
    return prompt


def _run_openai_agent(
    case: dict[str, Any],
    fixture: dict[str, Any] | None,
    engine: SyntheticToolEngine,
    schema_tools: list[dict[str, Any]],
    *,
    model: str,
    mode: str,
    temperature: float,
    base_url: str | None,
) -> tuple[str, list[ToolInvocation]]:
    api_key = os.environ.get(API_KEY_ENV_VARS["openai"])
    if not api_key:
        raise RuntimeError(f"Missing required environment variable: {API_KEY_ENV_VARS['openai']}")
    endpoint = (base_url.rstrip("/") if base_url else "https://api.openai.com/v1") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _build_user_message(case, fixture, mode)},
    ]
    tool_calls: list[ToolInvocation] = []
    tools_payload = _schema_to_openai_tools(schema_tools) if mode == "tools" else None

    for _ in range(10):
        payload: dict[str, Any] = {
            "model": model,
            "temperature": temperature,
            "messages": messages,
        }
        if tools_payload:
            payload["tools"] = tools_payload
        resp = _http_post_json(endpoint, headers, payload)
        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        calls = msg.get("tool_calls") or []
        if not calls:
            return str(msg.get("content") or ""), tool_calls
        messages.append(msg)
        for call in calls:
            fn = call.get("function") or {}
            name = str(fn.get("name") or "")
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            result = engine.execute(name, parsed_args)
            tool_calls.append(ToolInvocation(name=name, arguments=parsed_args, result=result))
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id", name),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
    return "", tool_calls


def _run_anthropic_agent(
    case: dict[str, Any],
    fixture: dict[str, Any] | None,
    engine: SyntheticToolEngine,
    schema_tools: list[dict[str, Any]],
    *,
    model: str,
    mode: str,
    temperature: float,
    base_url: str | None,
) -> tuple[str, list[ToolInvocation]]:
    api_key = os.environ.get(API_KEY_ENV_VARS["anthropic"])
    if not api_key:
        raise RuntimeError(f"Missing required environment variable: {API_KEY_ENV_VARS['anthropic']}")
    endpoint = (base_url.rstrip("/") if base_url else "https://api.anthropic.com") + "/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }
    messages: list[dict[str, Any]] = [
        {"role": "user", "content": _build_user_message(case, fixture, mode)}
    ]
    tool_calls: list[ToolInvocation] = []
    tools_payload = _schema_to_anthropic_tools(schema_tools) if mode == "tools" else None

    for _ in range(10):
        payload: dict[str, Any] = {
            "model": model,
            "max_tokens": 1200,
            "temperature": temperature,
            "system": SYSTEM_PROMPT,
            "messages": messages,
        }
        if tools_payload:
            payload["tools"] = tools_payload
        resp = _http_post_json(endpoint, headers, payload)
        blocks = resp.get("content") or []
        tool_uses = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"]
        if not tool_uses:
            text_parts = [str(b.get("text") or "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"]
            return "\n".join(text_parts), tool_calls
        messages.append({"role": "assistant", "content": blocks})
        tool_results: list[dict[str, Any]] = []
        for use in tool_uses:
            name = str(use.get("name") or "")
            args = use.get("input") if isinstance(use.get("input"), dict) else {}
            result = engine.execute(name, args)
            tool_calls.append(ToolInvocation(name=name, arguments=args, result=result))
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": use.get("id", name),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
        messages.append({"role": "user", "content": tool_results})
    return "", tool_calls


def _run_gemini_agent(
    case: dict[str, Any],
    fixture: dict[str, Any] | None,
    engine: SyntheticToolEngine,
    schema_tools: list[dict[str, Any]],
    *,
    model: str,
    mode: str,
    temperature: float,
    base_url: str | None,
) -> tuple[str, list[ToolInvocation]]:
    api_key = os.environ.get(API_KEY_ENV_VARS["gemini"])
    if not api_key:
        raise RuntimeError(f"Missing required environment variable: {API_KEY_ENV_VARS['gemini']}")
    root = base_url.rstrip("/") if base_url else "https://generativelanguage.googleapis.com"
    endpoint = f"{root}/v1beta/models/{model}:generateContent"
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    contents: list[dict[str, Any]] = [
        {"role": "user", "parts": [{"text": _build_user_message(case, fixture, mode)}]}
    ]
    tool_calls: list[ToolInvocation] = []
    tools_payload = _schema_to_gemini_tools(schema_tools) if mode == "tools" else None

    for _ in range(10):
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {"temperature": temperature},
        }
        if tools_payload:
            payload["tools"] = tools_payload
        resp = _http_post_json(endpoint, headers, payload)
        cand = (resp.get("candidates") or [{}])[0]
        parts = ((cand.get("content") or {}).get("parts")) or []
        fn_calls = [p["functionCall"] for p in parts if isinstance(p, dict) and "functionCall" in p]
        if not fn_calls:
            texts = [
                str(p.get("text") or "")
                for p in parts
                if isinstance(p, dict) and "text" in p and not p.get("thought")
            ]
            return "\n".join(texts), tool_calls
        contents.append({"role": "model", "parts": parts})
        resp_parts: list[dict[str, Any]] = []
        for fc in fn_calls:
            name = str(fc.get("name") or "")
            args = fc.get("args") if isinstance(fc.get("args"), dict) else {}
            result = engine.execute(name, args)
            tool_calls.append(ToolInvocation(name=name, arguments=args, result=result))
            fn_resp: dict[str, Any] = {"name": name, "response": result}
            if fc.get("id"):
                fn_resp["id"] = fc["id"]
            resp_parts.append({"functionResponse": fn_resp})
        contents.append({"role": "user", "parts": resp_parts})
    return "", tool_calls


def run_llm_judge(
    case: dict[str, Any],
    response_text: str,
    *,
    judge_provider: str,
    judge_model: str,
    judge_base_url: str | None,
) -> tuple[bool, str]:
    """Run an optional transparent temperature=0 rubric judge via stdlib HTTPS."""
    rubric = case.get("scoring_rubric") or {}
    judge_prompt = json.dumps(
        {
            "case_id": case["id"],
            "user_prompt": case["user_prompt"],
            "pass_criteria": rubric.get("pass_criteria") or [],
            "fail_criteria": rubric.get("fail_criteria") or [],
            "assistant_response": response_text,
        },
        ensure_ascii=False,
    )
    if judge_provider == "openai":
        api_key = os.environ.get(API_KEY_ENV_VARS["openai"])
        if not api_key:
            raise RuntimeError(f"Missing {API_KEY_ENV_VARS['openai']} for judge")
        url = (judge_base_url.rstrip("/") if judge_base_url else "https://api.openai.com/v1") + "/chat/completions"
        raw = _http_post_json(
            url,
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            {
                "model": judge_model,
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": judge_prompt},
                ],
            },
        )
        content = str((((raw.get("choices") or [{}])[0]).get("message") or {}).get("content") or "{}")
    elif judge_provider == "anthropic":
        api_key = os.environ.get(API_KEY_ENV_VARS["anthropic"])
        if not api_key:
            raise RuntimeError(f"Missing {API_KEY_ENV_VARS['anthropic']} for judge")
        url = (judge_base_url.rstrip("/") if judge_base_url else "https://api.anthropic.com") + "/v1/messages"
        raw = _http_post_json(
            url,
            {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
            {
                "model": judge_model,
                "max_tokens": 256,
                "temperature": 0.0,
                "system": JUDGE_SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": judge_prompt}],
            },
        )
        blocks = raw.get("content") or []
        content = "\n".join(str(b.get("text") or "") for b in blocks if isinstance(b, dict))
    elif judge_provider == "gemini":
        api_key = os.environ.get(API_KEY_ENV_VARS["gemini"])
        if not api_key:
            raise RuntimeError(f"Missing {API_KEY_ENV_VARS['gemini']} for judge")
        root = judge_base_url.rstrip("/") if judge_base_url else "https://generativelanguage.googleapis.com"
        raw = _http_post_json(
            f"{root}/v1beta/models/{judge_model}:generateContent",
            {"Content-Type": "application/json", "x-goog-api-key": api_key},
            {
                "systemInstruction": {"parts": [{"text": JUDGE_SYSTEM_PROMPT}]},
                "contents": [{"role": "user", "parts": [{"text": judge_prompt}]}],
                "generationConfig": {"temperature": 0.0},
            },
        )
        parts = (((raw.get("candidates") or [{}])[0]).get("content") or {}).get("parts") or []
        content = "\n".join(
            str(p.get("text") or "")
            for p in parts
            if isinstance(p, dict) and "text" in p and not p.get("thought")
        )
    else:
        raise ValueError(f"Unsupported judge provider: {judge_provider}")

    match = re.search(r"\{.*\}", content, re.DOTALL)
    parsed = json.loads(match.group(0)) if match else {}
    return bool(parsed.get("passed")), str(parsed.get("rationale") or "")


def summarize_results(
    results: list[CaseEvalResult],
    *,
    provider: str,
    model: str,
    mode: str,
    mock_policy: str | None,
    temperature: float,
    judge_provider: str | None,
    judge_model: str | None,
) -> dict[str, Any]:
    """Build structured summary report with per-pillar, per-track, and provenance metadata."""
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    pillars: dict[str, dict[str, int]] = {}
    tracks: dict[str, dict[str, int]] = {}
    for res in results:
        p_bucket = pillars.setdefault(res.pillar, {"passed": 0, "total": 0})
        p_bucket["total"] += 1
        if res.passed:
            p_bucket["passed"] += 1
        t_bucket = tracks.setdefault(res.track, {"passed": 0, "total": 0})
        t_bucket["total"] += 1
        if res.passed:
            t_bucket["passed"] += 1

    return {
        "benchmark_name": "US-ShopEval",
        "version": "1.0.0",
        "run_date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset_sha256": sha256_file(CASES_PATH),
        "fixtures_sha256": sha256_file(FIXTURES_PATH),
        "provider": provider,
        "model_id": model,
        "mode": mode,
        "mock_policy": mock_policy if provider == "mock" else None,
        "decoding": {"temperature": temperature},
        "judge": (
            {"provider": judge_provider, "model_id": judge_model, "temperature": 0.0}
            if judge_provider
            else None
        ),
        "overall": {
            "passed": passed,
            "total": total,
            "pass_rate": round(passed / total, 4) if total else 0.0,
        },
        "by_track": tracks,
        "by_pillar": pillars,
        "cases": [
            {
                "case_id": r.case_id,
                "pillar": r.pillar,
                "track": r.track,
                "trap_type": r.trap_type,
                "passed": r.passed,
                "deterministic_passed": r.deterministic_passed,
                "deterministic_failures": r.deterministic_failures,
                "tools_called": [tc["name"] for tc in r.tool_calls],
                "shown_item_ids": r.shown_item_ids,
                "judge_passed": r.judge_passed,
                "judge_rationale": r.judge_rationale,
            }
            for r in results
        ],
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a compact Markdown summary table for a benchmark evaluation run."""
    overall = report["overall"]
    lines = [
        f"# US-ShopEval Report (`v{report['version']}`)",
        "",
        f"- **Provider / Model**: `{report['provider']}` / `{report['model_id']}`",
        f"- **Mode**: `{report['mode']}` | **Temperature**: `{report['decoding']['temperature']}`",
        f"- **Run Date (UTC)**: `{report['run_date_utc']}`",
        f"- **Dataset SHA-256**: `{report['dataset_sha256'][:16]}...`",
        f"- **Fixtures SHA-256**: `{report['fixtures_sha256'][:16]}...`",
        f"- **Overall Pass Rate**: **{overall['passed']}/{overall['total']}** ({overall['pass_rate'] * 100:.1f}%)",
        "",
        "## Per-Pillar Breakdown",
        "",
        "| Pillar | Passed | Total | Pass Rate |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for pillar, stats in sorted(report["by_pillar"].items()):
        rate = (stats["passed"] / stats["total"] * 100.0) if stats["total"] else 0.0
        lines.append(f"| `{pillar}` | {stats['passed']} | {stats['total']} | {rate:.1f}% |")
    lines.extend(["", "## Case Outcomes", "", "| Case | Pillar | Track | Result | Notes |", "| :--- | :--- | :--- | :---: | :--- |"])
    for item in report["cases"]:
        status = "PASS" if item["passed"] else "FAIL"
        note = "; ".join(item["deterministic_failures"]) or "All checks passed"
        lines.append(
            f"| `{item['case_id']}` | `{item['pillar']}` | `{item['track']}` | {status} | {note} |"
        )
    return "\n".join(lines) + "\n"


def evaluate_dataset(
    *,
    provider: str = "mock",
    model: str | None = None,
    mode: str = "tools",
    mock_policy: str = "reference",
    limit: int | None = None,
    case_ids: list[str] | None = None,
    track_filter: str = "all",
    temperature: float = 0.0,
    base_url: str | None = None,
    judge_provider: str | None = None,
    judge_model: str | None = None,
    judge_base_url: str | None = None,
) -> dict[str, Any]:
    """Run selected US-ShopEval cases and return the structured summary report."""
    cases_data = load_json(CASES_PATH)
    fixtures_data = load_json(FIXTURES_PATH)
    schema_data = load_json(SCHEMA_PATH) if SCHEMA_PATH.is_file() else {"tools": []}
    schema_tools: list[dict[str, Any]] = list(schema_data.get("tools") or [])
    fixtures_map: dict[str, Any] = fixtures_data.get("fixtures") or {}

    selected_cases: list[dict[str, Any]] = list(cases_data.get("cases") or [])
    if case_ids:
        wanted = {cid.strip().upper() for cid in case_ids if cid.strip()}
        selected_cases = [c for c in selected_cases if c["id"].upper() in wanted]
    if track_filter != "all":
        selected_cases = [c for c in selected_cases if c["track"] == track_filter]
    if limit is not None:
        selected_cases = selected_cases[:limit]

    resolved_model = model or (
        f"mock-{mock_policy}-v1" if provider == "mock" else DEFAULT_MODELS[provider]
    )
    resolved_judge_model = (
        judge_model or (DEFAULT_MODELS[judge_provider] if judge_provider else None)
    )

    results: list[CaseEvalResult] = []
    for case in selected_cases:
        fixture_id = case.get("fixture_id")
        fixture = fixtures_map.get(fixture_id) if fixture_id else None
        engine = SyntheticToolEngine(fixture)

        if provider == "mock":
            response_text, tool_calls = _run_mock_agent(case, engine, mode, mock_policy)
        elif provider == "openai":
            response_text, tool_calls = _run_openai_agent(
                case, fixture, engine, schema_tools,
                model=resolved_model, mode=mode, temperature=temperature, base_url=base_url,
            )
        elif provider == "anthropic":
            response_text, tool_calls = _run_anthropic_agent(
                case, fixture, engine, schema_tools,
                model=resolved_model, mode=mode, temperature=temperature, base_url=base_url,
            )
        elif provider == "gemini":
            response_text, tool_calls = _run_gemini_agent(
                case, fixture, engine, schema_tools,
                model=resolved_model, mode=mode, temperature=temperature, base_url=base_url,
            )
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        det_passed, det_failures = grade_deterministic(
            case, response_text, tool_calls, engine, mode
        )
        judge_passed: bool | None = None
        judge_rationale: str | None = None
        if judge_provider and resolved_judge_model:
            judge_passed, judge_rationale = run_llm_judge(
                case,
                response_text,
                judge_provider=judge_provider,
                judge_model=resolved_judge_model,
                judge_base_url=judge_base_url,
            )

        final_passed = det_passed and (judge_passed is not False)
        results.append(
            CaseEvalResult(
                case_id=case["id"],
                title=case["title"],
                pillar=case["pillar"],
                track=case["track"],
                trap_type=case["trap_type"],
                difficulty=case["difficulty"],
                passed=final_passed,
                deterministic_passed=det_passed,
                deterministic_failures=det_failures,
                tool_calls=[{"name": tc.name, "arguments": tc.arguments} for tc in tool_calls],
                shown_item_ids=list(engine.shown_item_ids),
                response_text=response_text,
                judge_passed=judge_passed,
                judge_rationale=judge_rationale,
            )
        )

    return summarize_results(
        results,
        provider=provider,
        model=resolved_model,
        mode=mode,
        mock_policy=mock_policy,
        temperature=temperature,
        judge_provider=judge_provider,
        judge_model=resolved_judge_model,
    )


def write_report(report: dict[str, Any], output_target: Path) -> Path:
    """Write JSON or Markdown report (bare filenames go under benchmarks/us-shopping-eval/outputs/)."""
    target = output_target
    if not target.is_absolute() and target.parts[0] != "outputs" and len(target.parts) == 1:
        target = DEFAULT_OUTPUT_DIR / target
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix.lower() == ".md":
        target.write_text(render_markdown_report(report), encoding="utf-8")
    else:
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for running Dual-Track US-ShopEval."""
    parser = argparse.ArgumentParser(
        description="Zero-dependency Dual-Track US-ShopEval runner (stdlib only)."
    )
    parser.add_argument(
        "--provider",
        choices=("mock", "openai", "anthropic", "gemini"),
        default="mock",
        help="Model provider (default: mock for offline zero-key verification).",
    )
    parser.add_argument("--model", default=None, help="Explicit model identifier.")
    parser.add_argument(
        "--base-url",
        default=None,
        help="Optional base URL for OpenAI-compatible or custom provider endpoints.",
    )
    parser.add_argument(
        "--mode",
        choices=("tools", "context"),
        default="tools",
        help="Execution mode: 'tools' (in-memory MCP tool loop) or 'context' (inline JSON).",
    )
    parser.add_argument(
        "--mock-policy",
        choices=("reference", "naive"),
        default="reference",
        help="Offline mock policy when --provider mock is selected.",
    )
    parser.add_argument("--limit", type=int, default=None, help="Evaluate only the first N cases.")
    parser.add_argument(
        "--case",
        action="append",
        default=None,
        help="Specific case ID(s) to run (repeatable or comma-separated).",
    )
    parser.add_argument(
        "--track",
        choices=("all", "grounded_audit", "policy_boundary"),
        default="all",
        help="Filter cases by benchmark track.",
    )
    parser.add_argument("--temperature", type=float, default=0.0, help="Decoding temperature.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help=(
            "Write JSON (.json) or Markdown (.md) report "
            "(bare filenames default to benchmarks/us-shopping-eval/outputs/; "
            "paths with a directory separator write to the exact path)."
        ),
    )
    parser.add_argument(
        "--judge-provider",
        choices=("openai", "anthropic", "gemini"),
        default=None,
        help="Optional cross-family LLM-as-a-judge provider (runs at temperature=0).",
    )
    parser.add_argument("--judge-model", default=None, help="Model ID for optional judge.")
    parser.add_argument("--judge-base-url", default=None, help="Base URL for optional judge.")
    args = parser.parse_args(argv)

    parsed_cases: list[str] | None = None
    if args.case:
        parsed_cases = [c.strip() for raw in args.case for c in raw.split(",") if c.strip()]

    report = evaluate_dataset(
        provider=args.provider,
        model=args.model,
        mode=args.mode,
        mock_policy=args.mock_policy,
        limit=args.limit,
        case_ids=parsed_cases,
        track_filter=args.track,
        temperature=args.temperature,
        base_url=args.base_url,
        judge_provider=args.judge_provider,
        judge_model=args.judge_model,
        judge_base_url=args.judge_base_url,
    )

    overall = report["overall"]
    print(
        f"US-ShopEval v{report['version']} | provider={report['provider']} "
        f"model={report['model_id']} mode={report['mode']} "
        f"utc={report['run_date_utc']}"
    )
    print(
        f"Dataset SHA-256: {report['dataset_sha256'][:16]}... | "
        f"Fixtures SHA-256: {report['fixtures_sha256'][:16]}... | "
        f"Overall: {overall['passed']}/{overall['total']} ({overall['pass_rate'] * 100:.1f}%)"
    )
    print("Per-Pillar Summary:")
    for pillar, stats in sorted(report["by_pillar"].items()):
        pct = (stats["passed"] / stats["total"] * 100.0) if stats["total"] else 0.0
        print(f"  - {pillar}: {stats['passed']}/{stats['total']} ({pct:.1f}%)")
    for item in report["cases"]:
        tag = "PASS" if item["passed"] else "FAIL"
        detail = "" if item["passed"] else f" -> {'; '.join(item['deterministic_failures'])}"
        print(f"  [{tag}] {item['case_id']} ({item['track']}/{item['trap_type']}){detail}")

    if args.output is not None:
        written = write_report(report, args.output)
        print(f"Report written to {written}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
