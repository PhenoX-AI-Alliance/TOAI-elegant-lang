"""
Unit and regression tests for Step 3-A:
  1. MCP / OpenAI / OpenAPI Schema-to-RISC Diet Compiler (`src/schema_compiler.py`, CLI, MCP tool)
  2. Codebook Cardinality K*=256 BPE Phase Transition & Binary-BPE Subword Shattering Suite
  3. Zero-server Live Rosetta & MCP Diet Playground (`docs/playground/index.html`)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
BENCH_DIR = REPO_ROOT / "benchmarks"
for p in (SRC_DIR, BENCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import mcp_server  # noqa: E402
from codec import count_bpe_tokens  # noqa: E402
from rate_distortion_phase_bench import (  # noqa: E402
    evaluate_binary_base64_paradox,
    evaluate_k_phase_transition,
    evaluate_multihop_cascade_fidelity,
)
from schema_compiler import (  # noqa: E402
    TelepathSchemaCompiler,
    build_reference_enterprise_mcp_suite,
    run_enterprise_mcp_bloat_benchmark,
)


class TestStep3ASchemaCompilerAndPhaseBench:
    def test_01_enterprise_mcp_diet_compiler_savings_and_100pct_bijection(self):
        is_est = count_bpe_tokens("probe", "o200k_base")["is_estimated"]
        min_call_saving = 35.0 if is_est else 45.0
        stats = run_enterprise_mcp_bloat_benchmark()
        assert stats["tool_count"] == 36
        assert stats["typed_roundtrip_passed"] == 36
        assert stats["typed_roundtrip_accuracy_pct"] == 100.0
        assert stats["index_saving_vs_pretty_pct"] > 80.0
        assert stats["jit_saving_vs_pretty_pct"] > 95.0
        assert stats["call_saving_pct"] > min_call_saving

    def test_02_openai_functions_and_openapi_v3_normalization_and_chained_calls(self):
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": "verifyOrderEligibility",
                    "description": "Verify customer order eligibility.",
                    "parameters": {
                        "type": "object",
                        "properties": {"zip": {"type": "string"}, "vip": {"type": "boolean"}},
                        "required": ["zip"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "issueInstantRefund",
                    "description": "Commit refund transaction.",
                    "parameters": {
                        "type": "object",
                        "properties": {"amount": {"type": "number"}},
                        "required": ["amount"],
                    },
                },
            },
        ]
        comp_oa = TelepathSchemaCompiler.compile(openai_tools, namespace="SHOP")
        wire = comp_oa.encode_tool_call(
            "verifyOrderEligibility",
            {"zip": "00482", "vip": True},
            next_tool="issueInstantRefund",
        )
        # Every compiled wire opcode must occupy at most 3 BPE tokens
        assert count_bpe_tokens("§M00", "o200k_base")["tokens"] <= 3
        decoded = comp_oa.decode_tool_call(wire)
        assert decoded["name"] == "verifyOrderEligibility"
        assert decoded["arguments"] == {"zip": "00482", "vip": True}
        assert decoded["next_tool"] == "issueInstantRefund"

        # Fingerprint mismatch guard
        bad_wire = wire.replace(f"@LEX:{comp_oa.fingerprint}", "@LEX:deadbeef")
        with pytest.raises(ValueError, match="fingerprint mismatch"):
            comp_oa.decode_tool_call(bad_wire)

        # OpenAPI 3.x specification input
        openapi_spec = {
            "openapi": "3.1.0",
            "paths": {
                "/v1/clusters/{cluster_id}/drain": {
                    "post": {
                        "operationId": "drainClusterNode",
                        "summary": "Gracefully drain Kubernetes node workloads.",
                        "parameters": [{"name": "cluster_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {
                                        "type": "object",
                                        "properties": {"timeout_sec": {"type": "integer"}},
                                        "required": ["timeout_sec"],
                                    }
                                }
                            }
                        },
                    }
                }
            },
        }
        comp_api = TelepathSchemaCompiler.compile(openapi_spec, namespace="K8S")
        pkt = comp_api.encode_tool_call("drainClusterNode", {"cluster_id": "007", "timeout_sec": 30})
        dec_api = comp_api.decode_tool_call(pkt)
        assert dec_api["name"] == "drainClusterNode"
        assert dec_api["arguments"] == {"cluster_id": "007", "timeout_sec": 30}

    def test_03_strict_256_slot_bound_enforced(self):
        oversized = {"tools": [{"name": f"tool_{i}", "inputSchema": {"type": "object"}} for i in range(257)]}
        with pytest.raises(ValueError, match="exceeds max_slots"):
            TelepathSchemaCompiler.compile(oversized)

    def test_04_mcp_server_and_cli_compile_mcp_integration(self):
        res = mcp_server.handle_call_tool("compile_mcp_tools", {"namespace": "ENT"})
        assert "benchmark" in res
        assert res["benchmark"]["typed_roundtrip_accuracy_pct"] == 100.0
        assert "@NS:ENT" in res["routing_index_header"]

        proc = subprocess.run(
            [sys.executable, str(SRC_DIR / "cli.py"), "compile-mcp", "--demo-bench"],
            capture_output=True,
            text=True,
            check=True,
        )
        cli_out = json.loads(proc.stdout)
        assert cli_out["tool_count"] == 36
        assert cli_out["typed_roundtrip_accuracy_pct"] == 100.0

    def test_05_k256_phase_transition_and_binary_base64_paradox(self):
        rows = evaluate_k_phase_transition()
        by_k = {r["K"]: r for r in rows}
        assert by_k[256]["primitive_coverage_pct"] == 100.0
        assert by_k[256]["fits_1024_cache_chunk"] is True
        assert by_k[256]["vllm_16tok_blocks"] <= 64
        assert by_k[512]["fits_1024_cache_chunk"] is False
        assert by_k[2048]["mean_opcode_bpe_tokens"] > by_k[256]["mean_opcode_bpe_tokens"]

        opt_row = min(rows, key=lambda r: r["amortized_cost_J_cached"])
        assert opt_row["K"] == 256

        paradox = evaluate_binary_base64_paradox()
        is_est = count_bpe_tokens("probe", "o200k_base")["is_estimated"]
        min_pb_saving = 35.0 if is_est else 45.0
        assert paradox["n_tasks"] == 20
        assert paradox["telepath_saving_vs_protobuf_b64_pct"] > min_pb_saving
        assert paradox["telepath_saving_vs_zlib_b64_pct"] > 60.0

        curve = evaluate_multihop_cascade_fidelity(max_hops=10)
        assert curve[-1]["hops_T"] == 10
        assert curve[-1]["telepath_v55_typed_ast_survival_pct"] == 100.0
        assert curve[-1]["llmlingua_rho035_survival_pct"] < 1.0

    def test_06_zero_server_playground_html_integrity(self):
        pg = REPO_ROOT / "docs" / "playground" / "index.html"
        assert pg.exists()
        html = pg.read_text(encoding="utf-8")
        assert "MCP Tool-Bloat Diet Compiler" in html
        assert "GAIA_WARMTH_ARBITRAGE_FALLBACK" in html
        assert "Binary-BPE Subword Shattering Paradox" in html
