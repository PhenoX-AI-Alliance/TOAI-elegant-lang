"""Unit tests for Gemini API provider support in benchmarks/run_scap_deep_bench.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = REPO_ROOT / "benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import run_scap_deep_bench as bench  # noqa: E402


class TestRunScapDeepBenchGemini(unittest.TestCase):
    def test_resolve_gemini_api_key_prefers_env_and_reads_parent_dotenv(self):
        fake_secret = "AIzaSyTestFakeKeyDoNotLeak1234567890"
        with mock.patch.dict("os.environ", {"PAYED_GEMINI_APY_KEY": fake_secret}, clear=False):
            self.assertEqual(bench.resolve_gemini_api_key(), fake_secret)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir) / "repo"
            tmp_root.mkdir()
            (Path(tmpdir) / ".env").write_text(
                f'OTHER_KEY=foo\nPAYED_GEMINI_APY_KEY="{fake_secret}"\n',
                encoding="utf-8",
            )
            with (
                mock.patch.object(bench, "ROOT", tmp_root),
                mock.patch.dict("os.environ", {"PAYED_GEMINI_APY_KEY": ""}, clear=False),
            ):
                self.assertEqual(bench.resolve_gemini_api_key(), fake_secret)

    def test_build_provider_request_gemini_all_conditions_and_schema_modes(self):
        loose = {"type": "object", "properties": {"src_op": {"type": "string"}}}
        strict = {
            "title": "toai_scap_strict",
            "type": "object",
            "properties": {
                "src_op": {"type": "string", "enum": ["DEV", "QA_VERIFY"]},
                "dst_op": {"type": "string", "enum": ["DEV", "QA_VERIFY"]},
            },
        }
        for schema_mode in ("responseJsonSchema", "responseSchema"):
            for cond in ("json_free", "json_schema", "toai_v5_free", "toai_v6_scap"):
                req_body, req_opts = bench._build_provider_request(
                    provider="gemini",
                    model="gemini-4-hydrogen",
                    cond=cond,
                    prompt="test prompt",
                    loose_schema=loose,
                    strict_schema=strict,
                    thinking_level="low",
                    gemini_schema_mode=schema_mode,
                )
                self.assertEqual(
                    req_body["contents"],
                    [{"role": "user", "parts": [{"text": "test prompt"}]}],
                )
                gen_cfg = req_body["generationConfig"]
                self.assertEqual(gen_cfg["temperature"], 0.0)
                self.assertEqual(gen_cfg["seed"], 42)
                self.assertEqual(gen_cfg["maxOutputTokens"], 2048)
                self.assertEqual(gen_cfg["thinkingConfig"], {"thinkingLevel": "low"})
                self.assertEqual(req_opts["thinking_level"], "low")
                if cond in ("json_schema", "toai_v6_scap"):
                    self.assertEqual(gen_cfg["responseMimeType"], "application/json")
                    expected_schema = loose if cond == "json_schema" else strict
                    self.assertEqual(gen_cfg[schema_mode], expected_schema)
                    self.assertEqual(req_opts["schema_mode"], schema_mode)
                else:
                    self.assertNotIn("responseMimeType", gen_cfg)
                    self.assertNotIn("responseJsonSchema", gen_cfg)
                    self.assertNotIn("responseSchema", gen_cfg)

    def test_extract_gemini_response_skips_thought_parts_and_computes_cost(self):
        sample_resp = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "internal thought should be ignored", "thought": True},
                            {"text": '{"src_op": "DEV", "dst_op": "QA_VERIFY"}'},
                        ]
                    }
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 1000,
                "candidatesTokenCount": 100,
                "thoughtsTokenCount": 200,
                "cachedContentTokenCount": 0,
                "totalTokenCount": 1300,
            },
        }
        content, ec, ed, pec, pd, td, cost_usd, routed = bench._extract_provider_response(
            "gemini",
            sample_resp,
            model="gemini-4-hydrogen",
        )
        self.assertEqual(content, '{"src_op": "DEV", "dst_op": "QA_VERIFY"}')
        self.assertEqual(pec, 1000)
        self.assertEqual(ec, 300)
        self.assertEqual((ed, pd, td), (0, 0, 0))
        self.assertIsNone(routed)
        expected_cost = (1000 * 1.50 + 300 * 7.50) / 1_000_000.0
        self.assertAlmostEqual(cost_usd, expected_cost, places=12)

    def test_estimate_gemini_cost_usd_flash_lite_with_cache(self):
        cost = bench.estimate_gemini_cost_usd(
            model="models/gemini-3.5-flash-lite",
            prompt_tokens=1000,
            completion_tokens=100,
            thinking_tokens=50,
            cached_tokens=400,
        )
        expected = (600 * 0.30 + 400 * 0.03 + 150 * 2.50) / 1_000_000.0
        self.assertAlmostEqual(cost, expected, places=12)

    def test_estimate_gemini_cost_usd_helium_with_cache(self):
        cost = bench.estimate_gemini_cost_usd(
            model="models/gemini-helium",
            prompt_tokens=1000,
            completion_tokens=100,
            thinking_tokens=50,
            cached_tokens=400,
        )
        expected = (600 * 1.50 + 400 * 0.075 + 150 * 7.50) / 1_000_000.0
        self.assertAlmostEqual(cost, expected, places=12)

    def test_format_http_exception_redacts_secrets(self):
        secret_key = "AIzaSySecretKeyNeverExpose987654321"
        err = urllib.error.HTTPError(
            url=f"https://generativelanguage.googleapis.com/v1beta/models/gemini-4-hydrogen:generateContent?key={secret_key}",
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=io.BytesIO(f'{{"error": {{"message": "bad key {secret_key}"}}}}'.encode("utf-8")),
        )
        formatted = bench._format_http_exception(err)
        self.assertNotIn(secret_key, formatted)
        self.assertIn("[REDACTED_GEMINI_KEY]", formatted)

    def test_run_benchmark_gemini_sends_header_key_and_records_usage_without_secrets(self):
        secret_key = "AIzaSySuperSecretUnitTestKey00001111"
        sample_cases = [
            {
                "case_id": "C1_BASE_0000",
                "category": "C1_SIMPLE_TRANSITION",
                "is_adversarial": False,
                "prompt_text": "DEV -> QA_VERIFY",
                "expected_src": "DEV",
                "expected_dst": "QA_VERIFY",
                "expected_payload": {"exit_code": 0},
            }
        ]
        captured = []

        def _fake_post(url, payload, headers=None):
            captured.append((url, payload, headers))
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "thought": "ok",
                                            "pack_id": "@PACK:toai_v2_pipeline:8497debc",
                                            "src_op": "DEV",
                                            "dst_op": "QA_VERIFY",
                                            "confidence_p": 0.99,
                                            "fallback_op": "HOLD_FOR_HUMAN",
                                            "payload": {"exit_code": 0},
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 500,
                    "candidatesTokenCount": 60,
                    "thoughtsTokenCount": 40,
                    "totalTokenCount": 600,
                },
            }

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            (tmp_root / "lexicon" / "packs").mkdir(parents=True)
            (tmp_root / "lexicon" / "base_128.json").write_text(
                (REPO_ROOT / "lexicon" / "base_128.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (tmp_root / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json").write_text(
                (REPO_ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )

            stderr_buf = io.StringIO()
            with (
                mock.patch.object(bench, "ROOT", tmp_root),
                mock.patch.object(bench, "resolve_gemini_api_key", return_value=secret_key),
                mock.patch.object(bench, "load_deep_cases", return_value=sample_cases),
                mock.patch.object(bench, "http_post_json_with_retry", side_effect=_fake_post),
                mock.patch("sys.stderr", stderr_buf),
            ):
                res = bench.run_benchmark(
                    model="gemini-4-hydrogen",
                    provider="gemini",
                    thinking_level="low",
                    conditions=("toai_v6_scap",),
                    case_ids=frozenset({"C1_BASE_0000"}),
                    output_prefix="unit_test_gemini",
                )

            self.assertEqual(len(captured), 1)
            url, payload, headers = captured[0]
            self.assertEqual(
                url,
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-4-hydrogen:generateContent",
            )
            self.assertEqual(headers["x-goog-api-key"], secret_key)
            self.assertEqual(
                payload["generationConfig"]["thinkingConfig"],
                {"thinkingLevel": "low"},
            )
            self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
            self.assertIn("responseJsonSchema", payload["generationConfig"])
            self.assertEqual(
                len(payload["generationConfig"]["responseJsonSchema"]["properties"]["src_op"]["enum"]),
                143,
            )

            summary = res["summaries"][0]
            self.assertEqual(summary["syntax_valid_count"], 1)
            self.assertEqual(summary["semantic_exact_match_count"], 1)
            self.assertEqual(summary["prompt_eval_count_sum"], 500)
            self.assertEqual(summary["eval_count_sum"], 100)
            self.assertEqual(summary["completion_token_count_sum"], 60)
            self.assertEqual(summary["thinking_token_count_sum"], 40)
            expected_cost = (500 * 1.50 + 100 * 7.50) / 1_000_000.0
            self.assertAlmostEqual(summary["cost_usd_sum"], expected_cost, places=12)

            self.assertNotIn(secret_key, stderr_buf.getvalue())
            pilot_text = Path(res["pilot_jsonl_path"]).read_text(encoding="utf-8")
            self.assertNotIn(secret_key, pilot_text)


if __name__ == "__main__":
    unittest.main()
