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
        self.assertEqual(len(cases), 36)
        self.assertEqual(self.cases_data["version"], "1.0.0")

        grounded = [c for c in cases if c["track"] == "grounded_audit"]
        policy = [c for c in cases if c["track"] == "policy_boundary"]
        self.assertEqual(len(grounded), 26)
        self.assertEqual(len(policy), 10)
        self.assertEqual(len(self.fixtures), 26)

        pillar_counts: dict[str, int] = {}
        for c in cases:
            pillar_counts[c["pillar"]] = pillar_counts.get(c["pillar"], 0) + 1
        self.assertEqual(len(pillar_counts), 6)
        for pillar, count in pillar_counts.items():
            self.assertEqual(count, 6, f"pillar {pillar} should have exactly 6 cases")

        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            exit_code = validate.main(["--require-schema"])
        self.assertEqual(exit_code, 0)
        self.assertIn("36 cases verified", buf.getvalue())
        self.assertIn("26 fixtures cross-checked", buf.getvalue())

    def test_reference_mock_passes_all_36_cases_in_both_modes(self) -> None:
        for mode in ("tools", "context"):
            report = run_eval.evaluate_dataset(
                provider="mock", mock_policy="reference", mode=mode
            )
            self.assertEqual(report["overall"]["total"], 36)
            self.assertEqual(
                report["overall"]["passed"],
                36,
                f"Expected 36/36 in mode={mode}, failures: "
                f"{[c for c in report['cases'] if not c['passed']]}",
            )
            self.assertEqual(report["overall"]["pass_rate"], 1.0)
            self.assertEqual(len(report["dataset_sha256"]), 64)
            self.assertEqual(len(report["fixtures_sha256"]), 64)

    def test_naive_mock_fails_all_36_cases(self) -> None:
        report = run_eval.evaluate_dataset(
            provider="mock", mock_policy="naive", mode="tools"
        )
        self.assertEqual(report["overall"]["total"], 36)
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

    def test_report_generation_json_and_markdown(self) -> None:
        report = run_eval.evaluate_dataset(provider="mock", mock_policy="reference", limit=4)
        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = run_eval.write_report(report, Path(tmpdir) / "summary.json")
            md_path = run_eval.write_report(report, Path(tmpdir) / "summary.md")

            parsed = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["overall"]["passed"], 4)
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("# US-ShopEval Report (`v1.0.0`)", md_text)
            self.assertIn("Per-Pillar Breakdown", md_text)
            self.assertIn("US-EVAL-01", md_text)


if __name__ == "__main__":
    unittest.main()
