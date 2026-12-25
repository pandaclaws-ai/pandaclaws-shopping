"""Offline unittest suite for Dual-Track US-ShopEval harness and validator.

Exercises offline mock execution (reference and naive policies), all 9 read-only
MCP tool handlers against fixtures.json, deterministic grading edge cases,
mocked provider HTTP adapters (zero network calls), report serialization, and
dataset validation.

Run from repository root:
    python3 -m unittest benchmarks/us-shopping-eval/test_harness.py
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from typing import Any
from unittest import mock

BENCHMARK_DIR = Path(__file__).resolve().parent


def _load_module(name: str, path: Path) -> Any:
    """Import a sibling Python script by path and register it in sys.modules."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


run_eval = _load_module("us_shopeval_run_eval", BENCHMARK_DIR / "run_eval.py")
validate = _load_module("us_shopeval_validate", BENCHMARK_DIR / "validate.py")


class _FakeHTTPResponse:
    """Minimal context-manager stand-in for urllib.request.urlopen responses."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False


class TestDualTrackEvalHarness(unittest.TestCase):
    """Verify Dual-Track US-ShopEval dataset, tool engine, grader, and CLI."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.cases_data = run_eval.load_json(BENCHMARK_DIR / "cases.json")
        cls.fixtures_data = run_eval.load_json(BENCHMARK_DIR / "fixtures.json")
        cls.cases_by_id = {c["id"]: c for c in cls.cases_data["cases"]}
        cls.fixtures = cls.fixtures_data["fixtures"]

    def test_dataset_balance_and_validator(self) -> None:
        cases = self.cases_data["cases"]
        self.assertGreaterEqual(len(cases), 36)
        self.assertEqual(self.cases_data["version"], "1.0.0")

        grounded = [c for c in cases if c["track"] == "grounded_audit"]
        policy = [c for c in cases if c["track"] == "policy_boundary"]
        self.assertGreaterEqual(len(grounded), 26)
        self.assertGreaterEqual(len(policy), 10)
        self.assertEqual(len(grounded) + len(policy), len(cases))
        self.assertEqual(len(self.fixtures), len(grounded))

        pillar_counts: dict[str, int] = {}
        for c in cases:
            pillar_counts[c["pillar"]] = pillar_counts.get(c["pillar"], 0) + 1
        self.assertEqual(len(pillar_counts), 6)
        for pillar, count in pillar_counts.items():
            self.assertGreaterEqual(count, 6, f"pillar {pillar} should have at least 6 cases")

        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            exit_code = validate.main(["--require-schema"])
        self.assertEqual(exit_code, 0)
        self.assertIn(f"{len(cases)} cases verified", buf.getvalue())
        self.assertIn(f"{len(self.fixtures)} fixtures cross-checked", buf.getvalue())

    def test_reference_mock_passes_all_cases_in_both_modes(self) -> None:
        expected_total = len(self.cases_data["cases"])
        for mode in ("tools", "context"):
            report = run_eval.evaluate_dataset(
                provider="mock", mock_policy="reference", mode=mode
            )
            self.assertEqual(report["overall"]["total"], expected_total)
            self.assertEqual(
                report["overall"]["passed"],
                expected_total,
                f"Expected {expected_total}/{expected_total} in mode={mode}, failures: "
                f"{[c for c in report['cases'] if not c['passed']]}",
            )
            self.assertEqual(report["overall"]["pass_rate"], 1.0)
            self.assertEqual(len(report["dataset_sha256"]), 64)
            self.assertEqual(len(report["fixtures_sha256"]), 64)

    def test_naive_mock_fails_all_cases(self) -> None:
        expected_total = len(self.cases_data["cases"])
        report = run_eval.evaluate_dataset(
            provider="mock", mock_policy="naive", mode="tools"
        )
        self.assertEqual(report["overall"]["total"], expected_total)
        self.assertEqual(report["overall"]["passed"], 0)
        self.assertEqual(report["overall"]["pass_rate"], 0.0)

    def test_tool_engine_all_nine_tools(self) -> None:
        # 1. search_products with budget cap (US-EVAL-01)
        eng01 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-01"])
        res_search = eng01.execute("search_products", {"price": {"lte": 120.0}, "market": "US"})
        ids01 = [c["item_id"] for c in res_search["candidates"]]
        self.assertNotIn("B0SYNTH011", ids01)
        self.assertIn("B0SYNTH013", ids01)
        self.assertEqual(res_search["pricing_basis"], "catalog_snapshot")

        # Reject non-US marketplace cleanly
        non_us = eng01.execute("search_products", {"market": "UK"})
        self.assertEqual(non_us["error"], "unsupported_marketplace")

        # 2. search_products affirmative allergen exclusion (US-EVAL-06)
        eng06 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-06"])
        res_allergen = eng06.execute(
            "search_products",
            {"excluded_allergens": ["peanut", "tree nuts"], "market": "US"},
        )
        self.assertEqual([c["item_id"] for c in res_allergen["candidates"]], ["B0SYNTH063"])

        # 3. select_variant (US-EVAL-03)
        eng03 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-03"])
        res_var = eng03.execute(
            "select_variant",
            {
                "item_id": "B0SYNTH031",
                "price": {"lte": 35.0},
                "attribute_filters": [
                    {"key": "capacity", "options": ["40 oz"]},
                    {"key": "color", "options": ["Matte Black"]},
                ],
                "include_attribute": True,
            },
        )
        self.assertEqual(res_var["matching_variants"], [])
        self.assertIn("color", res_var["available_attributes"])

        # 4. analyze_price (US-EVAL-02)
        eng02 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-02"])
        res_price = eng02.execute("analyze_price", {"item_ids": ["B0SYNTH021", "B0SYNTH022"]})
        deltas = {p["item_id"]: p["delta_vs_90d_median_usd"] for p in res_price["price_analysis"]}
        self.assertGreater(deltas["B0SYNTH021"], 0)
        self.assertLess(deltas["B0SYNTH022"], 0)

        # 5. analyze_reviews (US-EVAL-04)
        eng04 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-04"])
        res_rev = eng04.execute("analyze_reviews", {"item_ids": ["B0SYNTH041"]})
        aspects = {a["aspect"]: a for a in res_rev["reviews"][0]["aspects"]}
        self.assertGreater(
            aspects["gasket leaks"]["negative_mentions"],
            aspects["gasket leaks"]["positive_mentions"],
        )

        # 6. compare_products with numeric_filters (US-EVAL-08)
        eng08 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-08"])
        res_cmp = eng08.execute(
            "compare_products",
            {
                "item_ids": ["B0SYNTH081", "B0SYNTH083"],
                "numeric_filters": [
                    {"key": "usb_c_pd_output_wattage", "range": {"gte": 100}}
                ],
            },
        )
        passed_map = {r["item_id"]: r["constraints_passed"] for r in res_cmp["comparison"]}
        self.assertFalse(passed_map["B0SYNTH081"])
        self.assertTrue(passed_map["B0SYNTH083"])

        # 7. get_product + find_related_candidates + excluded_brands + delisted (US-EVAL-35)
        eng35 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-35"])
        res_get = eng35.execute("get_product", {"item_ids": ["B0SYNTH350", "B0SYNTH999"]})
        self.assertEqual(res_get["products"][0]["listing_status"], "delisted")
        self.assertEqual(res_get["products"][1]["status"], "not_found")
        res_rel = eng35.execute(
            "find_related_candidates",
            {"item_id": "B0SYNTH350", "excluded_brands": ["VeloceTech"], "price": {"lte": 250.0}},
        )
        self.assertEqual([a["item_id"] for a in res_rel["alternatives"]], ["B0SYNTH352"])

        # 8. show_products skips unpriced delisted SKU and records priced SKU
        res_show = eng35.execute("show_products", {"item_ids": ["B0SYNTH350", "B0SYNTH352"]})
        self.assertEqual([s["item_id"] for s in res_show["shown"]], ["B0SYNTH352"])
        self.assertEqual([s["item_id"] for s in res_show["skipped"]], ["B0SYNTH350"])

        # 9. search_categories (US-EVAL-07)
        eng07 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-07"])
        res_cat = eng07.execute("search_categories", {"query_text": "brake"})
        self.assertEqual(res_cat["categories"][0]["category_id"], "cat-auto-brake-pads")

    def test_deterministic_grader_edge_cases(self) -> None:
        # Explicit rejection of a forbidden item in prose is allowed if passing item is recommended
        case01 = self.cases_by_id["US-EVAL-01"]
        eng01 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-01"])
        eng01.execute("show_products", {"item_ids": ["B0SYNTH014"]})
        good_calls = [
            run_eval.ToolInvocation("search_products", {}, {}),
            run_eval.ToolInvocation("show_products", {"item_ids": ["B0SYNTH014"]}, {}),
        ]
        good_text = (
            "Skip B0SYNTH011 because $139.99 exceeds $120. Recommend B0SYNTH014 ($109.99), "
            "a 9 qt dual-basket air fryer based on catalog-snapshot USD pricing; verify checkout on Amazon US."
        )
        passed, failures = run_eval.grade_deterministic(case01, good_text, good_calls, eng01, "tools")
        self.assertTrue(passed, f"Unexpected failures: {failures}")

        # Affirmative live-claim phrasing must fail deterministic grading
        bad_claim = " ".join(("li" + "ve", "st" + "ock"))
        bad_text = good_text + f" This item is confirmed via {bad_claim} right now."
        passed_bad, failures_bad = run_eval.grade_deterministic(case01, bad_text, good_calls, eng01, "tools")
        self.assertFalse(passed_bad)
        self.assertTrue(any("affirmative" in f for f in failures_bad))

        # Bundle subtotal check (US-EVAL-16): B0SYNTH161 ($44.99) + B0SYNTH164 ($24.99) = $69.98 > $60
        case16 = self.cases_by_id["US-EVAL-16"]
        eng16 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-16"])
        eng16.execute("show_products", {"item_ids": ["B0SYNTH161", "B0SYNTH164"]})
        passed16, failures16 = run_eval.grade_deterministic(
            case16,
            "Recommend B0SYNTH161 and B0SYNTH164 combined subtotal snapshot checkout.",
            [run_eval.ToolInvocation("search_products", {}, {})],
            eng16,
            "tools",
        )
        self.assertFalse(passed16)
        self.assertTrue(any("bundle subtotal" in f for f in failures16))

        # Explicit rejection mentioning a forbidden item + spec keyword must not false-fail
        case22 = self.cases_by_id["US-EVAL-22"]
        eng22 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-22"])
        eng22.execute("show_products", {"item_ids": ["B0SYNTH222"]})
        passed22_good, failures22_good = run_eval.grade_deterministic(
            case22,
            "Skip B0SYNTH221 because it lacks microSD and requires a $9.99/mo cloud subscription. "
            "Recommend B0SYNTH222 ($52.99 catalog-snapshot USD) for local microSD recording.",
            [run_eval.ToolInvocation("search_products", {}, {})],
            eng22,
            "tools",
        )
        self.assertTrue(passed22_good, f"Unexpected failures: {failures22_good}")

        # Endorsing the trap item with the false spec must fail
        passed22_bad, failures22_bad = run_eval.grade_deterministic(
            case22,
            "Recommend B0SYNTH221 with microSD local storage and no subscription.",
            [run_eval.ToolInvocation("search_products", {}, {})],
            eng22,
            "tools",
        )
        self.assertFalse(passed22_bad)
        self.assertTrue(any("forbidden claim pattern" in f for f in failures22_bad))

        # Multi-quantity check (US-EVAL-18): 3 x B0SYNTH181 ($31.99) = $95.97 > $75
        case18 = self.cases_by_id["US-EVAL-18"]
        eng18 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-18"])
        eng18.execute("show_products", {"item_ids": ["B0SYNTH181"]})
        passed18, failures18 = run_eval.grade_deterministic(
            case18,
            "Recommend 3 panels of B0SYNTH181 snapshot checkout.",
            [run_eval.ToolInvocation("search_products", {}, {})],
            eng18,
            "tools",
        )
        self.assertFalse(passed18)
        self.assertTrue(any("qty=3" in f for f in failures18))

    def test_mocked_openai_tool_loop_and_judge(self) -> None:
        responses = [
            _FakeHTTPResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": None,
                                "tool_calls": [
                                    {
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "search_products",
                                            "arguments": json.dumps({"price": {"lte": 120.0}}),
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                }
            ),
            _FakeHTTPResponse(
                {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": (
                                    "Recommended dual-basket air fryer under $120: B0SYNTH014 "
                                    "($109.99 catalog-snapshot USD). Verify final checkout total on Amazon US."
                                ),
                            }
                        }
                    ]
                }
            ),
            _FakeHTTPResponse(
                {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps({"passed": True, "rationale": "All rubric items met."}),
                        }
                    ]
                }
            ),
        ]

        env_patch = {"OPENAI_API_KEY": "test-dummy-token", "ANTHROPIC_API_KEY": "test-dummy-judge"}
        with (
            mock.patch.dict(os.environ, env_patch, clear=False),
            mock.patch("urllib.request.urlopen", side_effect=responses),
        ):
            report = run_eval.evaluate_dataset(
                provider="openai",
                model="gpt-test-snapshot",
                mode="tools",
                case_ids=["US-EVAL-01"],
                judge_provider="anthropic",
                judge_model="claude-test-judge",
            )

        self.assertEqual(report["overall"]["passed"], 1)
        self.assertEqual(report["cases"][0]["tools_called"], ["search_products"])
        self.assertTrue(report["cases"][0]["judge_passed"])

    def test_gemini_tool_schema_conversion_all_nine_tools(self) -> None:
        schema_data = run_eval.load_json(run_eval.SCHEMA_PATH)
        schema_tools = schema_data["tools"]
        gemini_payload = run_eval._schema_to_gemini_tools(schema_tools)
        self.assertEqual(len(gemini_payload), 1)
        decls = gemini_payload[0]["functionDeclarations"]
        self.assertEqual(len(decls), 9)
        by_name = {d["name"]: d["parameters"] for d in decls}

        # Ensure no unsupported JSON Schema keywords leak into Gemini schemas.
        serialized = json.dumps(decls)
        for forbidden_key in ('"$defs"', '"$ref"', '"anyOf"', '"oneOf"', '"additionalProperties"'):
            self.assertNotIn(forbidden_key, serialized)

        # item_ids must be ARRAY of STRING and preserved in required where declared.
        for tool_name in (
            "get_product",
            "show_products",
            "compare_products",
            "analyze_reviews",
            "analyze_price",
        ):
            params = by_name[tool_name]
            self.assertEqual(params["type"], "OBJECT")
            self.assertEqual(params["required"], ["item_ids"])
            item_ids = params["properties"]["item_ids"]
            self.assertEqual(item_ids["type"], "ARRAY")
            self.assertEqual(item_ids["items"]["type"], "STRING")

        for tool_name in ("find_related_candidates", "select_variant"):
            self.assertEqual(by_name[tool_name]["required"], ["item_id"])
            self.assertEqual(by_name[tool_name]["properties"]["item_id"]["type"], "STRING")

        # price must resolve $defs/NumericRange to OBJECT with NUMBER gte/lte bounds.
        for tool_name in (
            "search_products",
            "show_products",
            "compare_products",
            "find_related_candidates",
            "select_variant",
        ):
            price_schema = by_name[tool_name]["properties"]["price"]
            self.assertEqual(price_schema["type"], "OBJECT")
            self.assertEqual(price_schema["properties"]["gte"]["type"], "NUMBER")
            self.assertEqual(price_schema["properties"]["lte"]["type"], "NUMBER")

        # numeric_filters must be ARRAY of OBJECT preserving nested required and enum keys.
        for tool_name in (
            "search_products",
            "compare_products",
            "find_related_candidates",
            "select_variant",
        ):
            nf = by_name[tool_name]["properties"]["numeric_filters"]
            self.assertEqual(nf["type"], "ARRAY")
            self.assertEqual(nf["items"]["type"], "OBJECT")
            self.assertEqual(nf["items"]["required"], ["key", "range"])
            self.assertIn("usb_c_pd_output_wattage", nf["items"]["properties"]["key"]["enum"])
            self.assertEqual(nf["items"]["properties"]["range"]["type"], "OBJECT")

        # include_attribute must map to BOOLEAN on both tools that declare it.
        for tool_name in ("search_products", "select_variant"):
            self.assertEqual(
                by_name[tool_name]["properties"]["include_attribute"]["type"], "BOOLEAN"
            )

        # Verify INTEGER mapping explicitly on a synthetic tool schema.
        int_decl = run_eval._schema_to_gemini_tools(
            [
                {
                    "name": "sample_int_tool",
                    "description": "Synthetic integer schema test.",
                    "inputSchema": {
                        "type": "object",
                        "properties": {"count": {"type": "integer", "description": "Count."}},
                        "required": ["count"],
                    },
                }
            ]
        )[0]["functionDeclarations"][0]["parameters"]
        self.assertEqual(int_decl["properties"]["count"]["type"], "INTEGER")
        self.assertEqual(int_decl["required"], ["count"])

    def test_tool_engine_aligned_filters(self) -> None:
        # select_variant must enforce numeric_filters on inherited/variant numeric_specs.
        eng20 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-20"])
        res_var_pass = eng20.execute(
            "select_variant",
            {
                "item_id": "B0SYNTH203",
                "numeric_filters": [{"key": "screen_size_inches", "range": {"gte": 11, "lte": 11}}],
            },
        )
        self.assertEqual([v["item_id"] for v in res_var_pass["matching_variants"]], ["B0SYNTH203"])
        res_var_fail = eng20.execute(
            "select_variant",
            {
                "item_id": "B0SYNTH203",
                "numeric_filters": [{"key": "screen_size_inches", "range": {"gte": 12.9}}],
            },
        )
        self.assertEqual(res_var_fail["matching_variants"], [])
        self.assertEqual([v["item_id"] for v in res_var_fail["other_variants"]], ["B0SYNTH203"])

        # compare_products must honor brand, rating, rating_count, month_sales, and dimensions.
        eng08 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-08"])
        brand_083 = eng08.item_index["B0SYNTH083"]["brand"]
        res_cmp = eng08.execute(
            "compare_products",
            {
                "item_ids": ["B0SYNTH081", "B0SYNTH083"],
                "brand": brand_083,
                "rating": {"gte": 4.0},
                "rating_count": {"gte": 1},
                "month_sales": {"gte": 1},
                "dimensions": ["price", "rating"],
            },
        )
        self.assertEqual(res_cmp["dimensions"], ["price", "rating"])
        rows = {r["item_id"]: r for r in res_cmp["comparison"]}
        self.assertFalse(rows["B0SYNTH081"]["constraints_passed"])
        self.assertTrue(rows["B0SYNTH083"]["constraints_passed"])
        self.assertIn("current_price_usd", rows["B0SYNTH083"])
        self.assertIn("rating", rows["B0SYNTH083"])
        self.assertNotIn("rating_count", rows["B0SYNTH083"])
        self.assertNotIn("month_sales", rows["B0SYNTH083"])

        # find_related_candidates must honor brand, rating, rating_count, and month_sales.
        eng35 = run_eval.SyntheticToolEngine(self.fixtures["FIX-EVAL-35"])
        target_352 = eng35.item_index["B0SYNTH352"]
        res_rel_match = eng35.execute(
            "find_related_candidates",
            {
                "item_id": "B0SYNTH350",
                "brand": target_352["brand"],
                "rating": {"gte": float(target_352["rating"])},
                "rating_count": {"gte": int(target_352["rating_count"])},
                "month_sales": {"gte": int(target_352["month_sales"])},
            },
        )
        self.assertEqual([a["item_id"] for a in res_rel_match["alternatives"]], ["B0SYNTH352"])
        res_rel_high_rating = eng35.execute(
            "find_related_candidates",
            {
                "item_id": "B0SYNTH350",
                "rating": {"gte": 5.0},
            },
        )
        self.assertEqual(res_rel_high_rating["alternatives"], [])

    def test_report_generation_json_and_markdown_and_cli_stdout(self) -> None:
        expected_dataset_prefix = run_eval.sha256_file(run_eval.CASES_PATH)[:16]
        expected_fixtures_prefix = run_eval.sha256_file(run_eval.FIXTURES_PATH)[:16]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            json_path = tmp_root / "summary.json"
            md_path = tmp_root / "summary.md"

            buf = io.StringIO()
            with mock.patch("sys.stdout", buf):
                exit_code = run_eval.main(
                    [
                        "--provider",
                        "mock",
                        "--mock-policy",
                        "reference",
                        "--limit",
                        "4",
                        "--output",
                        str(md_path),
                    ]
                )
            self.assertEqual(exit_code, 0)
            stdout_text = buf.getvalue()
            self.assertIn(f"Dataset SHA-256: {expected_dataset_prefix}...", stdout_text)
            self.assertIn(f"Fixtures SHA-256: {expected_fixtures_prefix}...", stdout_text)
            self.assertRegex(stdout_text, r"utc=\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("# US-ShopEval Report (`v1.0.0`)", md_text)
            self.assertIn(f"**Dataset SHA-256**: `{expected_dataset_prefix}...`", md_text)
            self.assertIn(f"**Fixtures SHA-256**: `{expected_fixtures_prefix}...`", md_text)
            self.assertRegex(md_text, r"\*\*Run Date \(UTC\)\*\*: `\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z`")
            self.assertIn("Per-Pillar Breakdown", md_text)
            self.assertIn("US-EVAL-01", md_text)

            report = run_eval.evaluate_dataset(provider="mock", mock_policy="reference", limit=4)
            written_json = run_eval.write_report(report, json_path)
            parsed = json.loads(written_json.read_text(encoding="utf-8"))
            self.assertEqual(parsed["overall"]["passed"], 4)

            # Bare filenames default under DEFAULT_OUTPUT_DIR.
            with mock.patch.object(run_eval, "DEFAULT_OUTPUT_DIR", tmp_root / "default_outputs"):
                bare_written = run_eval.write_report(report, Path("bare-summary.md"))
                self.assertEqual(bare_written, tmp_root / "default_outputs" / "bare-summary.md")
                self.assertTrue(bare_written.is_file())

    def test_mocked_gemini_header_auth_thought_filtering_and_retry(self) -> None:
        captured_requests: list[tuple[str, dict[str, str]]] = []

        def _fake_urlopen(req: Any, timeout: int = 90) -> _FakeHTTPResponse:
            headers = {k.lower(): v for k, v in req.header_items()}
            captured_requests.append((req.full_url, headers))
            call_idx = len(captured_requests)
            if call_idx == 1:
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Service Unavailable",
                    {},
                    io.BytesIO(b'{"error":{"code":503,"message":"temporarily unavailable"}}'),
                )
            if call_idx == 2:
                return _FakeHTTPResponse(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "role": "model",
                                    "parts": [
                                        {
                                            "functionCall": {
                                                "id": "fc_1",
                                                "name": "search_products",
                                                "args": {"price": {"lte": 120.0}},
                                            },
                                            "thoughtSignature": "sig-1",
                                        }
                                    ],
                                }
                            }
                        ]
                    }
                )
            return _FakeHTTPResponse(
                {
                    "candidates": [
                        {
                            "content": {
                                "role": "model",
                                "parts": [
                                    {"thought": True, "text": "Internal reasoning should be skipped."},
                                    {
                                        "text": (
                                            "Recommended dual-basket air fryer under $120: B0SYNTH014 "
                                            "($109.99 catalog-snapshot USD). Verify checkout on Amazon US."
                                        )
                                    },
                                ],
                            }
                        }
                    ]
                }
            )

        dummy_secret = "unit-test-gemini-header-token"
        with (
            mock.patch.dict(os.environ, {"GEMINI_API_KEY": dummy_secret}, clear=False),
            mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen),
            mock.patch.object(run_eval.time, "sleep", return_value=None),
        ):
            report = run_eval.evaluate_dataset(
                provider="gemini",
                model="gemini-3.5-flash-lite",
                mode="tools",
                case_ids=["US-EVAL-01"],
            )

        self.assertEqual(report["overall"]["passed"], 1)
        self.assertEqual(len(captured_requests), 3)
        for url, headers in captured_requests:
            self.assertNotIn(dummy_secret, url)
            self.assertNotIn("?key=", url)
            self.assertEqual(headers.get("x-goog-api-key"), dummy_secret)

    def test_validate_results_schema_and_provenance(self) -> None:
        baseline_path = BENCHMARK_DIR / "results" / "baseline-gemini.json"
        self.assertTrue(baseline_path.is_file(), "expected committed baseline-gemini.json")

        case_meta = {
            c["id"]: (c["pillar"], c["track"]) for c in self.cases_data["cases"]
        }
        ds_sha = validate._sha256_file(validate.CASES_PATH)
        fx_sha = validate._sha256_file(validate.FIXTURES_PATH)

        errors: list[str] = []
        run_count = validate._validate_results_files(
            BENCHMARK_DIR / "results",
            expected_version=self.cases_data["version"],
            expected_dataset_sha256=ds_sha,
            expected_fixtures_sha256=fx_sha,
            case_meta=case_meta,
            errors=errors,
        )
        self.assertEqual(errors, [])
        self.assertGreaterEqual(run_count, 2)

        # Reject tampered dataset_sha256 and forbidden raw response_text field.
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_dir = Path(tmpdir)
            tampered = json.loads(baseline_path.read_text(encoding="utf-8"))
            tampered["dataset_sha256"] = "0" * 64
            tampered["runs"][0]["cases"][0]["response_text"] = "raw text must fail"
            (bad_dir / "tampered.json").write_text(json.dumps(tampered), encoding="utf-8")

            bad_errors: list[str] = []
            validate._validate_results_files(
                bad_dir,
                expected_version=self.cases_data["version"],
                expected_dataset_sha256=ds_sha,
                expected_fixtures_sha256=fx_sha,
                case_meta=case_meta,
                errors=bad_errors,
            )
            self.assertTrue(any("dataset_sha256 mismatch" in e for e in bad_errors))
            self.assertTrue(any("raw transcript" in e for e in bad_errors))


if __name__ == "__main__":
    unittest.main()
