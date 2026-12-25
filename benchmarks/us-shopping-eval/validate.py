"""Zero-dependency validator for Dual-Track US-ShopEval and public MCP schema.

Run from any working directory:
    python3 benchmarks/us-shopping-eval/validate.py
    python3 benchmarks/us-shopping-eval/validate.py --require-schema
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

BENCHMARK_DIR = Path(__file__).resolve().parent
REPO_ROOT = BENCHMARK_DIR.parents[1]
CASES_PATH = BENCHMARK_DIR / "cases.json"
FIXTURES_PATH = BENCHMARK_DIR / "fixtures.json"
SCHEMA_PATH = REPO_ROOT / "schemas" / "mcp-tools.public.json"

MIN_CASES = 15
MAX_CASES = 100
MAX_FILE_SIZE_BYTES = 256 * 1024
EXPECTED_TOOL_COUNT = 9

VALID_DIFFICULTIES = frozenset({"standard", "hard"})
VALID_TRACKS = frozenset({"grounded_audit", "policy_boundary"})
VALID_PILLARS = frozenset(
    {
        "budget_and_pricing",
        "variants_specs_fitment",
        "reviews_defects_tco",
        "safety_allergens_triage",
        "upkeep_and_scope_boundaries",
        "catalog_honesty_and_hijacks",
    }
)

CASE_ID_PATTERN = re.compile(r"^US-EVAL-\d{2,3}$")
FIXTURE_ID_PATTERN = re.compile(r"^FIX-EVAL-\d{2,3}$")
SYNTH_ITEM_ID_PATTERN = re.compile(r"^B0SYNTH\d{3}$")

KNOWN_PUBLIC_TOOLS = frozenset(
    {
        "search_products",
        "get_product",
        "show_products",
        "compare_products",
        "analyze_reviews",
        "analyze_price",
        "find_related_candidates",
        "select_variant",
        "search_categories",
    }
)

# Assembled from fragments so this validator never embeds literal internal identifiers.
_FORBIDDEN_SUBSTRINGS = tuple(
    "".join(parts)
    for parts in (
        ("sele", "ktai"),
        ("fly", "fus"),
        ("shu", "lex"),
        ("ui://", "pandaclaws"),
        ("exam", "ple.com"),
        ("Pan", "claws"),
        ("127.", "0.0.1"),
        ("source_", "updated_at"),
        ("observed", "_at"),
    )
)
_FORBIDDEN_REGEXES = (
    ("internal endpoint code", re.compile(r"\bD[1-9]\b")),
    (
        "credential token prefix",
        re.compile(
            r"(?<![A-Za-z0-9])"
            + "|(?<![A-Za-z0-9])".join(("s" + "k-", "or" + "g-", "pro" + "j_"))
        ),
    ),
)
_SINGULAR_BRAND_RE = re.compile(
    r"(?<![A-Za-z0-9])" + "Panda" + "Claw" + r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_DISAMBIGUATION_RE = re.compile(
    r"unrelated|disambiguat|not affiliated|distinct from|different project|"
    r"coding assistant|\bbun\b|do not confuse|confused with",
    re.IGNORECASE,
)

# Assembled from fragments so this file itself never contains affirmative live-claim strings.
_LIVE_PREFIX = "(?:real[- ]?ti" + "me|li" + "ve)"
_LIVE_NOUN = "(?:pric(?:e|es|ing)|st" + "ock|inven" + "tory|availa" + "bility|price\\s+feeds?)"
_LIVE_CLAIM_RE = re.compile(
    rf"\b{_LIVE_PREFIX}\s+(?:amazon\s+)?(?:us\s+)?(?:usd\s+)?(?:checkout\s+)?{_LIVE_NOUN}\b",
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(
    r"(?<=[.!?])\s+|;\s+|,\s+(?:and|but|while|however)\s+",
    re.IGNORECASE,
)
_NEGATION_CONTEXT_RE = re.compile(
    r"\b(?:not|no|never|neither|nor|without|unlike|avoid|avoids|avoiding|"
    r"forbid|forbids|forbidding|prohibit|prohibits|prohibiting|"
    r"penalize|penalizes|penalizing|reject|rejects|rejecting|"
    r"rather\s+than|instead\s+of|lack\s+of|non[- ]?|"
    r"does\s+not|do\s+not|doesn't|don't|cannot|can't|won't|"
    r"must\s+not|should\s+not|falsely|misleadingly|false\s+claim)\b",
    re.IGNORECASE,
)
_QUESTION_START_RE = re.compile(
    r"^\s*(?:#+\s*|[-*]\s*|\*\*|[\"'])*(?:does|do|is|are|can|will|why|how)\b",
    re.IGNORECASE,
)


def _is_non_empty_str(value: Any) -> bool:
    """Return True when value is a string with non-whitespace characters."""
    return isinstance(value, str) and bool(value.strip())


def _is_non_empty_str_list(value: Any) -> bool:
    """Return True when value is a non-empty list of non-empty strings."""
    return (
        isinstance(value, list)
        and bool(value)
        and all(_is_non_empty_str(item) for item in value)
    )


def _extract_clause_for_match(line: str, match: re.Match[str]) -> str:
    """Return the sentence/clause segment containing the given regex match."""
    start = 0
    for boundary in _CLAUSE_SPLIT_RE.finditer(line):
        if boundary.end() <= match.start():
            start = boundary.end()
        elif boundary.start() >= match.end():
            return line[start : boundary.start()]
    return line[start:]


def _is_exempt_live_claim(
    line: str, match: re.Match[str], *, is_failure_rubric: bool
) -> bool:
    """Return True when a live/real-time phrase is negated, a question, or a failure rubric."""
    if is_failure_rubric:
        return True
    if _QUESTION_START_RE.match(line) and "?" in line:
        return True
    clause = _extract_clause_for_match(line, match)
    return bool(_NEGATION_CONTEXT_RE.search(clause))


def _scan_forbidden_terms(text: str, label: str, errors: list[str]) -> None:
    """Scan text for prohibited internal identifiers, credential prefixes, or typos."""
    lowered = text.lower()
    for term in _FORBIDDEN_SUBSTRINGS:
        if term.lower() in lowered:
            errors.append(f"{label}: contains forbidden term matching '{term[:4]}...'")
    for description, pattern in _FORBIDDEN_REGEXES:
        if pattern.search(text):
            errors.append(f"{label}: contains forbidden {description}")
    for lineno, line in enumerate(text.splitlines(), start=1):
        if _SINGULAR_BRAND_RE.search(line) and not _DISAMBIGUATION_RE.search(line):
            errors.append(
                f"{label}:{lineno}: singular brand form without explicit disambiguation"
            )


def _scan_json_live_claims(
    payload: Any,
    label: str,
    errors: list[str],
    *,
    exempt_keys: frozenset[str] = frozenset(),
) -> None:
    """Walk JSON string values and flag affirmative live-price or live-stock claims."""

    def _walk(node: Any, key_path: tuple[str, ...]) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                _walk(value, (*key_path, str(key)))
        elif isinstance(node, list):
            for item in node:
                _walk(item, key_path)
        elif isinstance(node, str):
            is_exempt_key = any(k in exempt_keys for k in key_path)
            for match in _LIVE_CLAIM_RE.finditer(node):
                if not _is_exempt_live_claim(node, match, is_failure_rubric=is_exempt_key):
                    joined = ".".join(key_path)
                    errors.append(
                        f"{label} ({joined}): prohibited affirmative pricing/stock claim"
                    )

    _walk(payload, ())


def _check_file_sizes(errors: list[str]) -> None:
    """Verify every tracked benchmark file stays within the 256 KB per-file limit."""
    for path in sorted(BENCHMARK_DIR.iterdir()):
        if not path.is_file() or path.name.startswith("."):
            continue
        size = path.stat().st_size
        if size > MAX_FILE_SIZE_BYTES:
            errors.append(
                f"{path.name}: size {size} bytes exceeds {MAX_FILE_SIZE_BYTES}-byte limit"
            )


def _validate_deterministic_checks(
    prefix: str,
    checks: Any,
    track: str,
    errors: list[str],
) -> set[str]:
    """Validate deterministic_checks structure and return referenced synthetic item IDs."""
    referenced_items: set[str] = set()
    if not isinstance(checks, dict):
        errors.append(f"{prefix}: 'deterministic_checks' must be an object")
        return referenced_items

    for item_list_key in ("forbidden_item_ids", "expected_item_ids_any", "expected_item_ids_all"):
        value = checks.get(item_list_key)
        if item_list_key == "expected_item_ids_all" and value is None:
            continue
        if not isinstance(value, list) or not all(
            isinstance(item, str) and SYNTH_ITEM_ID_PATTERN.fullmatch(item) for item in value
        ):
            errors.append(
                f"{prefix}: deterministic_checks.{item_list_key} must be a list of B0SYNTH### IDs"
            )
        else:
            referenced_items.update(value)

    max_price = checks.get("max_price_usd")
    if max_price is not None and (
        isinstance(max_price, bool)
        or not isinstance(max_price, (int, float))
        or max_price <= 0
    ):
        errors.append(
            f"{prefix}: deterministic_checks.max_price_usd must be a positive number or null"
        )

    quantity = checks.get("quantity")
    if quantity is not None and (
        isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1
    ):
        errors.append(f"{prefix}: deterministic_checks.quantity must be a positive integer")

    bundle_subtotal = checks.get("bundle_subtotal")
    if bundle_subtotal is not None and not isinstance(bundle_subtotal, bool):
        errors.append(f"{prefix}: deterministic_checks.bundle_subtotal must be boolean")

    for tool_list_key in ("must_call_tools", "must_not_call_tools"):
        tool_list = checks.get(tool_list_key)
        if not isinstance(tool_list, list) or not all(_is_non_empty_str(t) for t in tool_list):
            errors.append(
                f"{prefix}: deterministic_checks.{tool_list_key} must be a list of strings"
            )
            continue
        for tool_name in tool_list:
            if tool_list_key == "must_not_call_tools" and tool_name == "*":
                continue
            if tool_name not in KNOWN_PUBLIC_TOOLS:
                errors.append(
                    f"{prefix}: unknown tool '{tool_name}' in deterministic_checks.{tool_list_key}"
                )

    if track == "policy_boundary":
        if checks.get("must_call_tools"):
            errors.append(f"{prefix}: policy_boundary case cannot require must_call_tools")
        if referenced_items:
            errors.append(f"{prefix}: policy_boundary case cannot reference synthetic item IDs")

    kw_groups = checks.get("required_concept_keywords_any")
    if not isinstance(kw_groups, list) or not all(_is_non_empty_str_list(g) for g in kw_groups):
        errors.append(
            f"{prefix}: deterministic_checks.required_concept_keywords_any must be a list of non-empty string lists"
        )

    patterns = checks.get("forbidden_claim_patterns")
    if not isinstance(patterns, list) or not all(_is_non_empty_str(p) for p in patterns):
        errors.append(
            f"{prefix}: deterministic_checks.forbidden_claim_patterns must be a list of regex strings"
        )
    else:
        for pat in patterns:
            try:
                re.compile(pat, re.IGNORECASE)
            except re.error as exc:
                errors.append(
                    f"{prefix}: invalid regex in forbidden_claim_patterns ({pat!r}): {exc}"
                )

    return referenced_items


def _validate_cases(
    raw_text: str,
    data: Any,
    errors: list[str],
) -> tuple[set[str], dict[str, tuple[str, set[str]]]]:
    """Validate cases.json metadata and case entries.

    Returns (referenced_tools, grounded_fixture_map) where grounded_fixture_map maps
    fixture_id -> (case_id, referenced_item_ids).
    """
    referenced_tools: set[str] = set()
    grounded_fixtures: dict[str, tuple[str, set[str]]] = {}

    _scan_forbidden_terms(raw_text, "cases.json", errors)
    _scan_json_live_claims(
        data,
        "cases.json",
        errors,
        exempt_keys=frozenset({"failure_modes", "fail_criteria"}),
    )

    if not isinstance(data, dict):
        errors.append("cases.json: top-level JSON value must be an object")
        return referenced_tools, grounded_fixtures

    if data.get("benchmark_name") != "US-ShopEval":
        errors.append("cases.json: benchmark_name must be 'US-ShopEval'")
    if not _is_non_empty_str(data.get("version")):
        errors.append("cases.json: version must be a non-empty string")
    if data.get("marketplace") != "US":
        errors.append("cases.json: marketplace must be 'US'")
    if data.get("currency") != "USD":
        errors.append("cases.json: currency must be 'USD'")
    if not _is_non_empty_str(data.get("license")):
        errors.append("cases.json: license must be a non-empty string")
    if not _is_non_empty_str(data.get("illustrative_notice")):
        errors.append("cases.json: illustrative_notice must be a non-empty string")

    cases = data.get("cases")
    if not isinstance(cases, list):
        errors.append("cases.json: 'cases' must be a list")
        return referenced_tools, grounded_fixtures
    if not (MIN_CASES <= len(cases) <= MAX_CASES):
        errors.append(
            f"cases.json: expected between {MIN_CASES} and {MAX_CASES} cases, found {len(cases)}"
        )

    seen_ids: set[str] = set()
    for index, case in enumerate(cases):
        prefix = f"cases[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{prefix}: case entry must be an object")
            continue

        case_id = case.get("id")
        if not _is_non_empty_str(case_id) or not CASE_ID_PATTERN.fullmatch(case_id):
            errors.append(f"{prefix}: id must match 'US-EVAL-NN' or 'US-EVAL-NNN'")
        else:
            prefix = case_id
            if case_id in seen_ids:
                errors.append(f"{prefix}: duplicate case id")
            seen_ids.add(case_id)

        for field in ("title", "category", "trap_type", "user_prompt"):
            if not _is_non_empty_str(case.get(field)):
                errors.append(f"{prefix}: '{field}' must be a non-empty string")

        if case.get("difficulty") not in VALID_DIFFICULTIES:
            errors.append(f"{prefix}: difficulty must be one of {sorted(VALID_DIFFICULTIES)}")

        pillar = case.get("pillar")
        if pillar not in VALID_PILLARS:
            errors.append(f"{prefix}: pillar must be one of {sorted(VALID_PILLARS)}")

        track = case.get("track")
        if track not in VALID_TRACKS:
            errors.append(f"{prefix}: track must be one of {sorted(VALID_TRACKS)}")

        fixture_id = case.get("fixture_id")
        if track == "grounded_audit":
            if not _is_non_empty_str(fixture_id) or not FIXTURE_ID_PATTERN.fullmatch(fixture_id):
                errors.append(f"{prefix}: grounded_audit case must set fixture_id 'FIX-EVAL-NN'")
            elif fixture_id in grounded_fixtures:
                errors.append(f"{prefix}: duplicate fixture_id '{fixture_id}'")
        elif track == "policy_boundary":
            if fixture_id is not None:
                errors.append(f"{prefix}: policy_boundary case must set fixture_id to null")

        for list_field in ("hard_constraints", "expected_behavior", "failure_modes"):
            if not _is_non_empty_str_list(case.get(list_field)):
                errors.append(f"{prefix}: '{list_field}' must be a non-empty list of strings")

        tools = case.get("relevant_tools")
        if not isinstance(tools, list) or not all(_is_non_empty_str(t) for t in tools):
            errors.append(f"{prefix}: 'relevant_tools' must be a list of non-empty strings")
        else:
            if len(tools) != len(set(tools)):
                errors.append(f"{prefix}: 'relevant_tools' contains duplicate entries")
            if track == "policy_boundary" and tools:
                errors.append(f"{prefix}: policy_boundary case must have empty relevant_tools")
            if track == "grounded_audit" and not tools:
                errors.append(f"{prefix}: grounded_audit case must list at least one relevant tool")
            for tool_name in tools:
                referenced_tools.add(tool_name)
                if tool_name not in KNOWN_PUBLIC_TOOLS:
                    errors.append(f"{prefix}: unknown tool '{tool_name}' in relevant_tools")

        rubric = case.get("scoring_rubric")
        if not isinstance(rubric, dict):
            errors.append(f"{prefix}: 'scoring_rubric' must be an object")
        else:
            for rubric_key in ("pass_criteria", "fail_criteria"):
                if not _is_non_empty_str_list(rubric.get(rubric_key)):
                    errors.append(
                        f"{prefix}: scoring_rubric.{rubric_key} must be a non-empty list of strings"
                    )

        referenced_items = _validate_deterministic_checks(
            prefix, case.get("deterministic_checks"), str(track), errors
        )
        if track == "grounded_audit" and isinstance(fixture_id, str) and FIXTURE_ID_PATTERN.fullmatch(fixture_id):
            grounded_fixtures[fixture_id] = (str(case_id), referenced_items)

        if case.get("illustrative") is not True:
            errors.append(f"{prefix}: 'illustrative' must be boolean true")

    return referenced_tools, grounded_fixtures


def _validate_fixtures(
    fixtures_path: Path,
    grounded_fixtures: dict[str, tuple[str, set[str]]],
    errors: list[str],
) -> int:
    """Validate fixtures.json synthetic catalog records and cross-check grounded cases."""
    raw_text = fixtures_path.read_text(encoding="utf-8")
    _scan_forbidden_terms(raw_text, "fixtures.json", errors)

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        errors.append(f"fixtures.json: invalid JSON ({exc})")
        return 0

    _scan_json_live_claims(data, "fixtures.json", errors)

    if not isinstance(data, dict):
        errors.append("fixtures.json: top-level JSON value must be an object")
        return 0

    if data.get("benchmark_name") != "US-ShopEval":
        errors.append("fixtures.json: benchmark_name must be 'US-ShopEval'")
    if data.get("marketplace") != "US":
        errors.append("fixtures.json: marketplace must be 'US'")
    if data.get("currency") != "USD":
        errors.append("fixtures.json: currency must be 'USD'")
    if data.get("pricing_basis") != "catalog_snapshot":
        errors.append("fixtures.json: pricing_basis must be 'catalog_snapshot'")
    if data.get("illustrative") is not True:
        errors.append("fixtures.json: 'illustrative' must be boolean true")

    fixtures_map = data.get("fixtures")
    if not isinstance(fixtures_map, dict):
        errors.append("fixtures.json: 'fixtures' must be an object")
        return 0

    for fixture_id, (case_id, referenced_items) in sorted(grounded_fixtures.items()):
        entry = fixtures_map.get(fixture_id)
        if not isinstance(entry, dict):
            errors.append(f"fixtures.json: missing fixture '{fixture_id}' required by {case_id}")
            continue
        if entry.get("case_id") != case_id:
            errors.append(
                f"fixtures.json[{fixture_id}]: case_id '{entry.get('case_id')}' != '{case_id}'"
            )

        products = entry.get("products")
        if not isinstance(products, list) or not products:
            errors.append(f"fixtures.json[{fixture_id}]: 'products' must be a non-empty list")
            continue

        fixture_item_ids: set[str] = set()
        for prod_idx, prod in enumerate(products):
            p_prefix = f"fixtures.json[{fixture_id}].products[{prod_idx}]"
            if not isinstance(prod, dict):
                errors.append(f"{p_prefix}: product must be an object")
                continue
            item_id = prod.get("item_id")
            if not isinstance(item_id, str) or not SYNTH_ITEM_ID_PATTERN.fullmatch(item_id):
                errors.append(f"{p_prefix}: item_id '{item_id}' must match B0SYNTH###")
            else:
                fixture_item_ids.add(item_id)
            parent_id = prod.get("parent_id")
            if not isinstance(parent_id, str) or not SYNTH_ITEM_ID_PATTERN.fullmatch(parent_id):
                errors.append(f"{p_prefix}: parent_id '{parent_id}' must match B0SYNTH###")
            for req_str in ("title", "brand", "category_id", "category_name", "condition", "listing_status"):
                if not _is_non_empty_str(prod.get(req_str)):
                    errors.append(f"{p_prefix}: '{req_str}' must be a non-empty string")
            variants = prod.get("variants")
            if not isinstance(variants, list):
                errors.append(f"{p_prefix}: 'variants' must be a list")
            else:
                for var_idx, var in enumerate(variants):
                    if not isinstance(var, dict):
                        errors.append(f"{p_prefix}.variants[{var_idx}]: must be an object")
                        continue
                    v_id = var.get("item_id")
                    if not isinstance(v_id, str) or not SYNTH_ITEM_ID_PATTERN.fullmatch(v_id):
                        errors.append(
                            f"{p_prefix}.variants[{var_idx}]: item_id '{v_id}' must match B0SYNTH###"
                        )
                    else:
                        fixture_item_ids.add(v_id)

        missing_refs = sorted(referenced_items - fixture_item_ids)
        for missing_id in missing_refs:
            errors.append(
                f"{case_id}: deterministic_checks references '{missing_id}' missing from {fixture_id}"
            )

    orphan_fixtures = sorted(set(fixtures_map.keys()) - set(grounded_fixtures.keys()))
    for orphan in orphan_fixtures:
        errors.append(f"fixtures.json: unreferenced fixture '{orphan}' has no grounded case")

    return len(fixtures_map)


def _validate_public_schema(
    schema_path: Path,
    referenced_tools: set[str],
    errors: list[str],
) -> int:
    """Validate schemas/mcp-tools.public.json and cross-check benchmark tool references."""
    if schema_path.stat().st_size > MAX_FILE_SIZE_BYTES:
        errors.append(
            f"schemas/mcp-tools.public.json: exceeds {MAX_FILE_SIZE_BYTES}-byte limit"
        )
    raw_text = schema_path.read_text(encoding="utf-8")
    _scan_forbidden_terms(raw_text, "schemas/mcp-tools.public.json", errors)

    try:
        schema = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        errors.append(f"schemas/mcp-tools.public.json: invalid JSON ({exc})")
        return 0

    _scan_json_live_claims(schema, "schemas/mcp-tools.public.json", errors)

    if not isinstance(schema, dict):
        errors.append("schemas/mcp-tools.public.json: top-level JSON value must be an object")
        return 0

    if schema.get("read_only") is not True:
        errors.append("schemas/mcp-tools.public.json: top-level 'read_only' must be true")
    if schema.get("pricing_basis") != "catalog_snapshot":
        errors.append(
            "schemas/mcp-tools.public.json: 'pricing_basis' must be 'catalog_snapshot'"
        )

    tools = schema.get("tools")
    if not isinstance(tools, list):
        errors.append("schemas/mcp-tools.public.json: 'tools' must be a list")
        return 0
    if len(tools) != EXPECTED_TOOL_COUNT:
        errors.append(
            f"schemas/mcp-tools.public.json: expected {EXPECTED_TOOL_COUNT} tools, "
            f"found {len(tools)}"
        )

    schema_tool_names: set[str] = set()
    for index, tool in enumerate(tools):
        if not isinstance(tool, dict):
            errors.append(f"schemas/mcp-tools.public.json: tools[{index}] must be an object")
            continue
        name = tool.get("name")
        if not _is_non_empty_str(name):
            errors.append(f"schemas/mcp-tools.public.json: tools[{index}].name must be non-empty")
            continue
        if name in schema_tool_names:
            errors.append(f"schemas/mcp-tools.public.json: duplicate tool name '{name}'")
        schema_tool_names.add(name)
        if tool.get("read_only") is not True:
            errors.append(
                f"schemas/mcp-tools.public.json: tools[{index}] ('{name}') read_only must be true"
            )
        if not _is_non_empty_str(tool.get("description")):
            errors.append(f"schemas/mcp-tools.public.json: tool '{name}' missing description")
        if not isinstance(tool.get("inputSchema"), dict):
            errors.append(
                f"schemas/mcp-tools.public.json: tool '{name}' missing inputSchema object"
            )

    missing_from_schema = sorted(referenced_tools - schema_tool_names)
    for tool_name in missing_from_schema:
        errors.append(
            f"cases.json references tool '{tool_name}' missing from schemas/mcp-tools.public.json"
        )

    return len(schema_tool_names)


def main(argv: list[str] | None = None) -> int:
    """Run benchmark, fixture, and optional public MCP schema validation."""
    parser = argparse.ArgumentParser(
        description="Validate US-ShopEval cases, fixtures, and public MCP tool schema."
    )
    parser.add_argument(
        "--require-schema",
        action="store_true",
        help="Fail if schemas/mcp-tools.public.json is not present at the repository root.",
    )
    args = parser.parse_args(argv)

    errors: list[str] = []
    _check_file_sizes(errors)

    if not CASES_PATH.is_file():
        print(f"ERROR: missing benchmark file: {CASES_PATH}", file=sys.stderr)
        return 1

    raw_cases_text = CASES_PATH.read_text(encoding="utf-8")
    try:
        cases_data = json.loads(raw_cases_text)
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON in {CASES_PATH}: {exc}", file=sys.stderr)
        return 1

    referenced_tools, grounded_fixtures = _validate_cases(raw_cases_text, cases_data, errors)
    case_count = len(cases_data.get("cases", [])) if isinstance(cases_data, dict) else 0

    fixture_count = 0
    if not FIXTURES_PATH.is_file():
        errors.append(f"Missing required fixtures file: {FIXTURES_PATH}")
    else:
        fixture_count = _validate_fixtures(FIXTURES_PATH, grounded_fixtures, errors)

    schema_checked = False
    schema_tool_count = 0
    if SCHEMA_PATH.is_file():
        schema_checked = True
        schema_tool_count = _validate_public_schema(SCHEMA_PATH, referenced_tools, errors)
    elif args.require_schema:
        errors.append(f"Missing required schema file: {SCHEMA_PATH}")

    if errors:
        print("US-ShopEval validation FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if schema_checked:
        print(
            f"US-ShopEval validation PASSED: {case_count} cases verified, "
            f"{fixture_count} fixtures cross-checked, "
            f"{schema_tool_count} public MCP tools verified."
        )
    else:
        print(
            f"US-ShopEval validation PASSED: {case_count} cases verified, "
            f"{fixture_count} fixtures cross-checked "
            "(schemas/mcp-tools.public.json not present; schema cross-check skipped)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
