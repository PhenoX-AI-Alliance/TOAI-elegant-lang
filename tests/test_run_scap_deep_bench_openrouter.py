"""Unit tests for OpenRouter supported_parameters filtering in benchmarks/run_scap_deep_bench.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
BENCH_DIR = REPO_ROOT / "benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import run_scap_deep_bench as bench  # noqa: E402


class _FakeHttpResponse:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestRunScapDeepBenchOpenRouter(unittest.TestCase):
    def test_filter_openrouter_fixed_options_excludes_unsupported(self):
        supported = frozenset({"seed", "max_tokens", "response_format", "reasoning"})
        accepted, excluded = bench.filter_openrouter_fixed_options(
            bench.OPENROUTER_FIXED_OPTIONS,
            supported,
        )
        self.assertEqual(accepted, {"seed": 42, "max_tokens": 384})
        self.assertEqual(excluded, ["temperature"])

    def test_filter_openrouter_fixed_options_none_keeps_all(self):
        accepted, excluded = bench.filter_openrouter_fixed_options(
            bench.OPENROUTER_FIXED_OPTIONS,
            None,
        )
        self.assertEqual(accepted, bench.OPENROUTER_FIXED_OPTIONS)
        self.assertEqual(excluded, [])

    def test_build_provider_request_preserves_schema_and_require_parameters(self):
        loose = {"type": "object", "properties": {"src_op": {"type": "string"}}}
        strict = {"title": "toai_scap_strict", "type": "object", "properties": {"src_op": {"type": "string"}}}
        supported = frozenset({"seed", "max_tokens", "response_format", "reasoning"})

        for cond in ("json_free", "json_schema", "toai_v5_free", "toai_v6_scap"):
            req_body, req_opts = bench._build_provider_request(
                provider="openrouter",
                model="openai/gpt-6-luna",
                cond=cond,
                prompt="test prompt",
                loose_schema=loose,
                strict_schema=strict,
                reasoning_effort="none",
                supported_parameters=supported,
            )
            self.assertNotIn("temperature", req_body)
            self.assertNotIn("temperature", req_opts)
            self.assertEqual(req_body["seed"], 42)
            self.assertEqual(req_body["max_tokens"], 384)
            self.assertEqual(req_body["reasoning"], {"effort": "none"})
            if cond in ("json_schema", "toai_v6_scap"):
                self.assertIn("response_format", req_body)
                self.assertEqual(req_body["response_format"]["type"], "json_schema")
                self.assertIs(req_body["response_format"]["json_schema"]["strict"], False)
                self.assertEqual(req_body["response_format"]["json_schema"]["schema"], loose if cond == "json_schema" else strict)
                self.assertEqual(req_body["provider"], {"require_parameters": True})
            else:
                self.assertNotIn("response_format", req_body)
                self.assertNotIn("provider", req_body)

    def test_fetch_openrouter_supported_parameters(self):
        models_payload = {
            "data": [
                {
                    "id": "openai/gpt-6-luna",
                    "canonical_slug": "openai/gpt-6-luna-20260922",
                    "supported_parameters": ["max_tokens", "seed", "response_format"],
                }
            ]
        }
        with mock.patch("urllib.request.urlopen", return_value=_FakeHttpResponse(models_payload)) as m_open:
            params = bench.fetch_openrouter_supported_parameters(
                model="openai/gpt-6-luna",
                base_url="https://openrouter.ai/api/v1",
            )
            self.assertEqual(params, frozenset({"max_tokens", "seed", "response_format"}))
            req_arg = m_open.call_args[0][0]
            self.assertEqual(req_arg.full_url, "https://openrouter.ai/api/v1/models")
            self.assertEqual(req_arg.get_method(), "GET")

        with mock.patch("urllib.request.urlopen", return_value=_FakeHttpResponse(models_payload)):
            missing = bench.fetch_openrouter_supported_parameters(
                model="unknown/nonexistent-model",
                base_url="https://openrouter.ai/api/v1",
            )
            self.assertIsNone(missing)

    def test_run_benchmark_fetches_models_once_and_logs_options_without_secrets(self):
        secret_key = "sk-or-v1-super-secret-do-not-leak-99999"
        models_payload = {
            "data": [
                {
                    "id": "openai/gpt-6-luna",
                    "supported_parameters": ["max_tokens", "seed", "response_format", "reasoning"],
                }
            ]
        }
        sample_cases = [
            {
                "case_id": "C1_TEST_0000",
                "category": "C1_SIMPLE_TRANSITION",
                "is_adversarial": False,
                "prompt_text": "DEV -> QA_VERIFY",
                "expected_src": "DEV",
                "expected_dst": "QA_VERIFY",
                "expected_payload": {"exit_code": 0},
            }
        ]
        sent_payloads = []

        def _fake_post(url, payload, headers=None):
            sent_payloads.append(payload)
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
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
                    }
                ],
                "usage": {"completion_tokens": 10, "prompt_tokens": 20, "cost": 0.0001},
                "provider": "OpenAI",
            }

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)
            (tmp_root / "lexicon" / "packs").mkdir(parents=True)
            (tmp_root / "lexicon" / "base_128.json").write_text(
                (REPO_ROOT / "lexicon" / "base_128.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            (tmp_root / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json").write_text(
                (REPO_ROOT / "lexicon" / "packs" / "toai_v2_pipeline_8497debc.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )

            stderr_buf = io.StringIO()
            with (
                mock.patch.object(bench, "ROOT", tmp_root),
                mock.patch.object(bench, "resolve_openrouter_api_key", return_value=secret_key),
                mock.patch.object(bench, "load_deep_cases", return_value=sample_cases),
                mock.patch("urllib.request.urlopen", return_value=_FakeHttpResponse(models_payload)) as m_models,
                mock.patch.object(bench, "http_post_json_with_retry", side_effect=_fake_post),
                mock.patch("sys.stderr", stderr_buf),
            ):
                res = bench.run_benchmark(
                    model="openai/gpt-6-luna",
                    provider="openrouter",
                    output_prefix="unit_test_openrouter",
                )

            self.assertEqual(m_models.call_count, 1)
            self.assertEqual(len(sent_payloads), 4)
            for payload in sent_payloads:
                self.assertNotIn("temperature", payload)
                self.assertEqual(payload["seed"], 42)
                self.assertEqual(payload["max_tokens"], 384)
            self.assertEqual(res["accepted_fixed_options"], {"seed": 42, "max_tokens": 384})
            self.assertEqual(res["excluded_fixed_options"], ["temperature"])

            log_text = stderr_buf.getvalue()
            self.assertIn("accepted_fixed_options", log_text)
            self.assertIn("excluded_fixed_options", log_text)
            self.assertIn("temperature", log_text)
            self.assertNotIn(secret_key, log_text)
            pilot_text = Path(res["pilot_jsonl_path"]).read_text(encoding="utf-8")
            self.assertNotIn(secret_key, pilot_text)


if __name__ == "__main__":
    unittest.main()
